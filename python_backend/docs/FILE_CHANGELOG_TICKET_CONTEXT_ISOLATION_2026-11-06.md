# Ticket context isolation and customer history fix — 2026-11-06

## Changes

- Customer history now queries actual `SupportTicket` rows scoped by the authenticated `user_id` and exact customer email, optionally excluding the selected ticket.
- History includes bounded ticket identifiers, subjects, statuses, categories, priorities, and creation timestamps. `tickets_seen` remains for compatibility and is explicitly not claim history.
- Open-ticket counts now include the same operational statuses used by the dashboard, including `awaiting_review`.
- Ticket lookup gives an identifier in the current user message precedence over conversation history. Follow-ups without an identifier bind only to the latest referenced ticket instead of combining all historical IDs into an unordered set.
- Investigation context exposes the returned ticket list and explicitly marks claim history unavailable unless a verified claims source is connected.
- Investigation instructions prohibit importing facts from another ticket and prohibit inferring claims from ticket counts.

## Scope and limitations

- Ticket ownership is enforced by `SupportTicket.user_id`, which is the tenancy key in the current schema. `SupportTicket` does not have a `workspace_id` column, so workspace-level isolation beyond the authenticated owner's ticket scope is not representable in this schema.
- Workspace signature continues to use `Workspace.name`; the current schema has no separate brand-name setting. The selected workspace is the owner's earliest-created workspace because no active-workspace identifier is currently available to this flow.
- Refund claim history is not stored in `SupportTicket`; the system now explicitly reports it as unavailable rather than inferring it from ticket volume.
- Policy contradiction resolution still requires structured policy-source precedence/versioning; this patch does not claim to solve contradictory source documents.
