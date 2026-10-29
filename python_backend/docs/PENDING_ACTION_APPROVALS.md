# Pending external-action approvals

## Policy

- Read tools can execute immediately when the connected account is authorized.
- Create, send, update, upload, and other mutation tools are staged as `pending_approval`.
- Delete/trash/archive and sharing/permission actions are separately classified as `destructive` or `permission`; they are never invoked before an explicit approval.
- Unknown tools remain unavailable.
- A pending action is bound to the requesting user, one connected account, exact tool name, exact JSON arguments, and a SHA-256 payload digest.
- Approval expires after 15 minutes. Denied, expired, executing, executed, and failed actions cannot be approved again.

## API

All routes are under `/api/v1` and require the existing session-cookie authentication. Mutating endpoints additionally require the existing allowed `Origin` and `X-CSRF-Token` checks.

- `GET /pending-actions?status=pending_approval&limit=50` — list the signed-in user's pending actions. Use `status=all` to list all states.
- `POST /pending-actions/{action_id}/approve` — records approval and executes that exact action against its original connected account.
- `POST /pending-actions/{action_id}/deny` — denies the action without executing it.

Approval returns the persisted action and final status. A successful response uses `status=executed`; provider errors use `status=failed`. An approval click does not imply provider success.

## Migration

From `python_backend`, first preview the development schema synchronizer as required by the project workflow:

```bash
python -m scripts.sync_dev_schema
```

Review the proposed `pending_actions` table and constraints. Apply ordinary reviewed changes with:

```bash
python -m scripts.sync_dev_schema --apply
```

For Alembic-managed deployments, the migration is `8d7f2a1c5e90_add_pending_actions.py`; run the project's normal migration process after reviewing it. Do not use destructive schema-sync flags for this addition.

## UI integration

Render a pending-action card from `GET /pending-actions` or from the `pending_action` object in the specialist result. Show the provider, operation, exact arguments, expiry, and Approve/Deny controls. After either decision, refresh the list and display the server-returned status. Never optimistically show a successful external change before the API returns `executed`.


## In-chat approval integration

When a chat turn stages an external mutation, the chat response includes `execution.pending_action` with the persisted action ID and its display details. The frontend should render the approval card inside that conversation. The card's Approve and Deny controls call the corresponding `/api/v1/pending-actions/{action_id}/approve` and `/deny` endpoints with the existing session cookie and CSRF token.

Both decision endpoints persist an assistant message in the original conversation and return it as `assistant_message` alongside the action status. The frontend should append that returned message to the current transcript; it should not submit the original user request again. On page refresh, the result remains in the conversation message history.
