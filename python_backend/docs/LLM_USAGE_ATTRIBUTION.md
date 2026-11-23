# LLM usage attribution

Admin ticket usage is attributed from the metadata persisted on each `LLMUsage` row:
`workflow`, `agent_name`, `operation`, and `modality`.

Feature categories are assigned in this precedence order:

1. Email Summarization
2. Embeddings
3. Automation
4. Ticket Chat
5. Support Resolution
6. Ticket Intelligence
7. Other

The precedence matters because some email summarization calls use the `ticket_chat`
workflow, and ticket intelligence can issue embedding requests. Modality/operation
metadata therefore takes precedence over the broader workflow label.

`llm_calls` counts persisted provider invocation records, including failed attempts.
Token and cost totals use the values recorded for each invocation. A cost remains
unknown when pricing was unavailable; the UI must not treat unknown cost as zero.

Historical records are classified using the metadata they already contain. Records
with insufficient metadata remain in `Other`; classifications are not inferred from
ticket subjects or conversation text. Automation appears only when an invocation
was recorded with automation-related workflow or agent metadata and the ticket ID.
