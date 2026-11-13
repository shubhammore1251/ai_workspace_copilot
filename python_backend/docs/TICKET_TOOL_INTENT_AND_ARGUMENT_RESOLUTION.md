# Ticket Assistant Tool Intent and Argument Resolution

## Execution contract

1. The UI-selected connection and action are authoritative. The Tools Agent is only given the selected action for an explicit selection.
2. The user can describe the requested operation in ordinary conversational language; API argument names are not required.
3. The action catalog supplies the selected integration name, purpose, action label, description, access level, and approval requirement. The discovered tool schema supplies argument names, types, and required fields.
4. The current user message is authoritative for the current operation and any newly supplied values.
5. Prior conversation is supplied only when the current message contains a conversational reference that needs resolution. A previous assistant draft is attached only when the current message explicitly asks to reuse it.
6. A generic request such as `Send an email to Alice` must never be interpreted as a request to reuse an earlier email, draft, or assistant response.
7. Explicitly quoted Gmail subject and body values in the current request override model-generated arguments.
8. Write actions are persisted for approval. The approved pending-action arguments are the values that are executed; the Tools Agent does not directly execute writes.

## Regression scenarios

- A generic `send an email` request does not load a previous assistant draft.
- `Send that draft` and `Use your previous response as the email body` explicitly resolve the prior assistant draft.
- Explicit subject/body values in the current message override incorrect model-proposed values.
- A subject-only prior draft does not become an email body.
- Conversational references such as `send her the same update we discussed` receive bounded prior conversation context.
- A normal message containing `This is a test...` does not, by itself, trigger prior-conversation injection.
- The UI displays action descriptions and approval/read-only expectations for the selected action.
