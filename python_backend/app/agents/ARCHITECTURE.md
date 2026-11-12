# Agent architecture

## Graph orchestration

- **Ticket-ingestion Supervisor graph:** `app/agents/graphs/supervisor/graph.py`
  receives ingested tickets and delegates their processing to the Support
  Resolution graph.
- **Support Resolution graph:** `app/agents/graphs/support_resolution/graph.py`
  coordinates ticket understanding, triage, customer context, operational
  lookups, knowledge retrieval, evidence processing, response generation,
  evaluation, and the human-review gate.

## Specialist agents

- **Triage Agent:** `app/agents/triage/` provides ticket classification used by
  the Support Resolution graph.
- **Knowledge Agent:** `app/agents/knowledge/` contains the reusable knowledge
  workflow and evidence-planning functionality. The Support Resolution graph
  currently performs ticket-scoped retrieval through its own
  `services/retrieval_service.py`; it does not invoke the Knowledge Agent graph.
- **Tools Agent:** `app/agents/tools_agent/` provides integration action
  discovery and execution. It is used by Ticket Intelligence chat when an
  integration action is explicitly selected, and by bounded read-only
  operational lookups in Support Resolution.

## Ticket Intelligence conversation

The ticket-specific chat execution is handled by the dedicated ticket chat
worker in `app/workers/tasks.py`. It is separate from ticket-ingestion graph
orchestration and does not route through the Global Chat Supervisor workflow.
