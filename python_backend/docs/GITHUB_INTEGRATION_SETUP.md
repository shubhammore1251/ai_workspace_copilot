# GitHub Integration: OAuth, Installation, and Repository Selection

## Scope of this milestone

This implementation connects a user's GitHub account through a **GitHub App**, persists the installation and account connection, securely stores rotating OAuth tokens, lists repositories available to that installation, and lets the user select which repositories AI Workspace Copilot may use. It stores repository metadata only; it does **not** clone or index repository contents yet.

The GitHub App should be configured with the minimum read-only permissions needed for the MVP:

- **Metadata: Read-only** (required for listing repositories).
- **Contents: Read-only** (needed in the next milestone for files and diffs).
- **Pull requests: Read-only** (needed in the next milestone for PRs and diffs).
- Add other read-only permissions only when an implemented API requires them.
- Do not grant write permissions for this workflow.
- Enable expiring user-to-server access tokens. The OAuth authorization URL requests `offline_access` and uses PKCE (`S256`).

The GitHub App installation page lets the GitHub user choose which repositories the app can access. The additional `selected` flag in this application's database is a second, product-level selection; it does not expand GitHub permissions.

## GitHub App configuration

Create a GitHub App in GitHub Developer Settings and configure:

1. **User authorization callback URL** to match `GITHUB_OAUTH_CALLBACK_URL`, for example `http://localhost:8000/api/v1/github/oauth/callback` during local development.
2. **Setup URL** to match `GITHUB_SETUP_CALLBACK_URL`, for example `http://localhost:8000/api/v1/github/setup`.
3. Set the app slug, client ID, and client secret in the backend environment.
4. Enable expiring user access tokens. The expected access-token lifetime is 8 hours; the refresh-token lifetime is 6 months. Each refresh rotates both tokens. If the refresh token expires or is revoked, the user must reconnect.
5. For local testing, use a GitHub App configuration whose callback URLs are reachable by your browser. For production, use HTTPS callback URLs.

## Environment variables

Add these values to the backend `.env` (never commit actual secrets):

```dotenv
GITHUB_APP_SLUG=your-github-app-slug
GITHUB_APP_CLIENT_ID=Iv1xxxxxxxxxxxxxxxx
GITHUB_APP_CLIENT_SECRET=your-client-secret
GITHUB_OAUTH_CALLBACK_URL=http://localhost:8000/api/v1/github/oauth/callback
GITHUB_SETUP_CALLBACK_URL=http://localhost:8000/api/v1/github/setup
GITHUB_FRONTEND_SUCCESS_URL=http://localhost:3000/settings/integrations
GITHUB_TOKEN_ENCRYPTION_KEY=replace-with-a-generated-fernet-key
```

Generate the Fernet key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the encryption key stable and back it up in your deployment secret manager. If it is lost, encrypted GitHub credentials cannot be decrypted and users must reconnect. Never log or return access/refresh tokens.

## Database migration

From the backend root, after configuring `DATABASE_URL`:

```bash
alembic upgrade head
```

The migration creates separate tables for short-lived OAuth state, the GitHub connection/token metadata, and cached repository metadata/selection. It does not modify existing chat, upload, task, or connector tables.

## API flow

All application APIs except the GitHub redirects require the existing authenticated AWC session. Mutating application requests use the existing CSRF protection.

1. `POST /api/v1/github/connect` — authenticated + CSRF; returns `installation_url`.
2. User installs/configures the GitHub App and selects repositories on GitHub.
3. GitHub redirects to `GET /api/v1/github/setup`; the backend validates the one-time state and redirects to GitHub user authorization.
4. GitHub redirects to `GET /api/v1/github/oauth/callback`; the backend exchanges the authorization code using PKCE, fetches the GitHub profile, encrypts both tokens, and persists the connection.
5. `GET /api/v1/github/connection` — reports connection status and token expiry timestamps, never token values.
6. `POST /api/v1/github/repositories/sync` — authenticated + CSRF; refreshes the access token if needed, fetches the installation's accessible repositories, and upserts metadata while preserving product-level selection.
7. `GET /api/v1/github/repositories` — returns the locally cached repository list without making an external request.
8. `PATCH /api/v1/github/repositories/{github_repo_id}/selection` with `{"selected": true}` — selects or deselects a repository for AWC.
9. `DELETE /api/v1/github/connection` — removes the local connection and cached repository metadata. Revoke the GitHub App authorization separately if needed; explicit remote token revocation can be added as a hardening task.

## Token lifecycle

- Access token approaching expiry: refresh using the stored refresh token.
- Successful refresh: persist the new access token and **new refresh token together** because GitHub invalidates the old pair after rotation.
- Expired, invalid, or revoked refresh token: mark the connection `reauthorization_required` and ask the user to reconnect.
- Token fields are encrypted with Fernet before they are stored in PostgreSQL.
- OAuth state is random, hashed at rest, short-lived (10 minutes), single-use after successful callback, and paired with PKCE.

## Verification checklist

- [ ] Start endpoint rejects unauthenticated requests and requests failing CSRF validation.
- [ ] Invalid, expired, and reused OAuth state is rejected.
- [ ] Callback does not persist tokens if code exchange or profile lookup fails.
- [ ] Tokens are encrypted at rest and never included in API response schemas or logs.
- [ ] Refresh updates both tokens and expiry timestamps in one database commit.
- [ ] Expired refresh token requires reconnection.
- [ ] Repository listing is scoped to the stored GitHub App installation.
- [ ] Repository selection endpoint only changes a repository owned by the current AWC user.
- [ ] Repository records no longer returned by the installation are removed from the selectable cache.
- [ ] Existing chat, uploads, connectors, and Tasks API tests pass after dependencies are installed.
- [ ] End-to-end OAuth is tested with a real GitHub App before deployment.

## Not included yet

Repository file/commit/PR detail APIs, code retrieval/indexing, webhook-driven refresh, advisory ingestion, background sync, report generation, and delivery through Slack/Google Chat are subsequent milestones. Do not describe the full engineering investigation workflow as complete until those paths are implemented and tested.
