# HubSpot internal ticket notes

HubSpot public replies are not enabled for imported tickets unless a customer
conversation exists. A CRM ticket without a conversation cannot be treated as
a sendable email destination.

For now, the supported write operation is `HUBSPOT_CREATE_NOTE`. It is exposed
through the existing Ticket Assistant connected-tool selector and uses the
existing persisted pending-action approval workflow. The operator selects the
HubSpot connection and **Add internal ticket note**, asks the assistant to
prepare the note, then approves the pending action.

For HubSpot-origin tickets, the ticket worker appends the external ticket ID
from the server-owned `source_metadata` to the tool request as trusted context.
The action must create an internal note associated with that ticket; it must
not send a customer-facing message.

After changing the action catalog, run:

```bash
python -m scripts.seed_integration_catalog
```

The Composio connected account must have the HubSpot CRM notes write scope.
If the action schema is not returned by Composio, verify the connected account
scopes and that `HUBSPOT_CREATE_NOTE` is enabled in the central integration
action catalog.
