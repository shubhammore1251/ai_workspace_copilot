from __future__ import annotations


def classify_usage_feature(
    *,
    workflow: str | None,
    agent_name: str | None,
    operation: str | None,
    modality: str | None,
) -> str:
    """Map persisted invocation metadata to a stable admin-facing feature."""
    workflow = (workflow or "").casefold()
    agent_name = (agent_name or "").casefold()
    operation = (operation or "").casefold()
    modality = (modality or "").casefold()

    if ("email" in operation and "summary" in operation) or (
        "email" in agent_name and "summary" in agent_name
    ):
        return "Email Summarization"
    if "embedding" in modality or "embedding" in operation or "embedding" in agent_name:
        return "Embeddings"
    if "automation" in workflow or "automation" in agent_name:
        return "Automation"
    if (
        "ticket_chat" in workflow
        or "tool_selection" in operation
        or "tools_agent" in agent_name
    ):
        return "Ticket Chat"
    if "support_resolution" in workflow or "support_resolution" in agent_name:
        return "Support Resolution"
    if "ticket_intelligence" in workflow or "ticket_intelligence" in agent_name:
        return "Ticket Intelligence"
    return "Other"


def classify_usage_operation(*, operation: str | None, modality: str | None) -> str:
    """Return a stable, human-readable label for the actual recorded operation."""
    raw = (operation or "").strip().casefold().replace("-", "_").replace(" ", "_")
    modality_value = (modality or "").strip().casefold()
    known = {
        "response_generation": "AI Response Generation",
        "customer_response_generation": "Customer Response Generation",
        "tool_selection": "Tool Selection",
        "email_fetch_summary": "Email Summarization",
        "email_classification": "Email Classification",
        "ticket_embeddings": "Ticket Embedding Generation",
        "ticket_context_embeddings": "Ticket Context Embedding Generation",
        "document_embeddings": "Document Embedding Generation",
        "evidence_planning": "Evidence Planning",
        "image_understanding": "Image Understanding",
        "insights_generation": "Insights Generation",
    }
    if raw in known:
        return known[raw]
    if "embedding" in modality_value and not raw:
        return "Embedding Generation (operation not specified)"
    if not raw:
        return "Unspecified Operation"
    return " ".join(part.capitalize() for part in raw.split("_") if part)
