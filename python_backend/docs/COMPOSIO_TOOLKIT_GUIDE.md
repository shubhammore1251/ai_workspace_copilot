# Adding a Composio Toolkit

This guide documents the twelve supported integrations: Gmail, Google Sheets, Google Drive, Trello, Microsoft Teams, Jira, Google Calendar, Slack, Outlook, Notion, HubSpot, and Zendesk. Exact toolkit slugs and action names must be confirmed in the Composio dashboard/catalog; do not guess them.

## How the current integration works

1. **Composio dashboard:** create/configure the provider's Auth Config and OAuth credentials/redirect settings.
2. **Environment:** store the Composio API key and the Auth Config ID in `python_backend/.env` (never commit `.env`). Add the corresponding blank variable to `.env.example`.
3. **Connector catalog:** `app/api/connectors.py` maps public provider keys to a display name, Composio toolkit slug, and settings attribute.
4. **Connection API:** `POST /api/v1/connectors/{provider}/connect` creates a Composio OAuth link using the authenticated application's user ID as the Composio user ID. It stores a `ConnectorConnection` row with pending status and the connection-request ID, then returns a redirect URL.
5. **OAuth completion:** the client sends the user to the redirect URL, then polls `GET /api/v1/connectors/connections/{connection_id}/status`. The backend checks Composio, persists connected/failed status and the connected-account ID, and exposes only the current user's connections through `GET /api/v1/connectors/connections`.
6. **Tool discovery:** `app/services/composio_tool_service.py` discovers tools only for providers that have a connected record for the authenticated user. It filters discovered actions through `app/tools/registry.py`.
7. **Agent access:** `app/agents/tools_agent/agent.py` dynamically discovers eligible actions for the authenticated user and binds them to the LLM. Configuring OAuth alone does not make actions available; the account must be connected and the action must pass the registry policy.
8. **Read/write policy:** read actions may be invoked by the agent. A permitted write is converted into a persisted approval task and must not run before explicit approval. The approval endpoint re-discovers and revalidates the tool before attempting execution.
9. **Tests:** mock the Composio SDK for unit tests; also verify OAuth completion, actual read calls, approval/rejection, and a safe write against a test account.

## Example: adding Google Docs

Use the real toolkit slug and action names from the Composio dashboard. The examples below use `googledocs` as a placeholder; verify it before implementation.

### 1. Configure the Auth Config

- Create or select the Google Docs Auth Config in Composio.
- Configure OAuth consent, scopes, redirect/callback details, and test users as required by Google/Composio.
- Copy the Auth Config ID.
- Add the value locally to `python_backend/.env`, e.g. `COMPOSIO_GOOGLE_DOCS_AUTH_CONFIG_ID=...`.
- Add an empty variable to `.env.example`; never put the actual ID or secret in source control.

### 2. Add typed settings

In `app/core/config.py`, add a setting whose name maps to the environment variable, e.g. `composio_google_docs_auth_config_id: str = ""`.

### 3. Add it to the public connector API

In `app/schemas/connectors.py`:

- Add the provider key to the `Provider` `Literal`.

In `app/api/connectors.py`, add an entry to `CONNECTORS` with:

- the stable internal provider key;
- display name;
- exact Composio toolkit slug;
- settings attribute name for the Auth Config ID.

The existing connect, status, list, and disconnect endpoints use this mapping. Check any database constraints/migrations for `ConnectorConnection.provider` before adding a new provider; do not assume arbitrary provider names are accepted.

### 4. Add the toolkit to the policy registry

In `app/tools/registry.py`:

- Add the exact provider key to `PROVIDERS` and `PROVIDER_ACTION_PREFIXES`.
- Add explicit `ToolCapability` entries when natural-language capability classification is needed.
- Confirm action names in the live toolkit catalog. The runtime classifier recognizes supported read/write verb prefixes; all writes remain approval-gated.
- Extend `classify_action_request()` only if natural-language request classification is still used for that action.

**Fail closed.** Delete/trash/removal/archive and access-control actions are denied. Never execute a write from the initial model tool call; it must be persisted as an approval task and revalidated on approval.

### 5. Add a toolkit adapter

Create `tools/google_docs_tools.py` (or another consistent module name) with a small adapter that calls `discover_composio_tools(..., providers=["<verified-provider-key>"])`. Support `include_writes=False` by default; only request write tools in the action path where the approval interception is implemented.

Follow the existing patterns in `tools/gmail_tools.py` and `tools/drive_tools.py`. Keep provider discovery in `app/services/composio_tool_service.py`; avoid duplicating OAuth or SDK logic in the adapter.

### 6. Give the agent access

In `app/agents/tools_agent/agent.py`:

- Import the new adapter.
- Include its discovered tools in the `tools` list passed to `ChatOpenAI.bind_tools(...)`.
- Update the system prompt only as needed to explain the available capability and its restrictions.
- Verify that tool-call names are matched exactly and provider classification is correct.
- Ensure a write call is saved as an approval plan with its exact tool name and arguments, and that approval revalidates the action before execution.

If the toolkit needs a different specialist, register it there instead of exposing every tool to every agent. Keep the supervisor's routing policy aligned with that choice.

### 7. Add tests and verify the full OAuth path

At minimum, add tests for:

- connector appears in `GET /api/v1/connectors` as configured/unconfigured;
- missing Auth Config ID returns a configuration error;
- connect creates a pending local record and returns the Composio redirect URL;
- status polling records connected-account ID only for the authenticated user;
- discovery returns only the connected user's allowed toolkit actions;
- unrelated, unknown, and delete actions are rejected;
- read action invokes successfully with a mocked provider result;
- write action creates `waiting_for_approval` and does not execute immediately;
- rejection never invokes the write;
- approval revalidates and invokes only the persisted allowlisted tool;
- provider failures are persisted and surfaced without falsely reporting success.

Then run `python -m compileall -q app tools` and `pytest -q`. Finally test the real OAuth flow and provider actions with a dedicated test account. Unit tests with mocks do not prove that OAuth scopes or live provider execution work.

## Files typically changed when adding a toolkit

| File | Why |
|---|---|
| `.env.example` | Document the new Auth Config ID variable (blank only). |
| `app/core/config.py` | Add the typed setting. |
| `app/schemas/connectors.py` | Add the provider key to the `Provider` type. |
| `app/api/connectors.py` | Register display name, toolkit slug and setting; powers OAuth connect/list/status/disconnect. |
| `app/tools/registry.py` | Add provider and narrow action capabilities/policy. |
| `tools/<provider>_tools.py` | Add a thin adapter to user-scoped discovery. |
| `app/agents/tools_agent/agent.py` | Bind the adapter's tools to the LLM; keep writes approval-gated. |
| `tests/` | Add unit, API, authorization and approval tests. |
| `docs/PROJECT_SPEC.md`, `docs/IMPLEMENTATION_STATUS.md` | Update architecture and accurately report what has and has not been verified. |
| Alembic migration (only if needed) | Update provider constraints or schema if the existing database model restricts new values. |

## Important operational notes

- Keep `.env`, OAuth client secrets, access tokens, and account credentials out of Git and ZIPs shared externally.
- The connected-account record is user-scoped; never select an account solely by a client-supplied account ID.
- Do not execute writes directly from the initial LLM tool call. Persist the exact action plan, require explicit approval, and revalidate it on approval.
- Provider actions and PostgreSQL commits are not one atomic transaction. Record attempts and provider errors, and avoid blind retries for non-idempotent actions.
- Composio action names/schemas can change. Inspect the current catalog and add tests rather than relying on assumed names.
