from tools.retrieval import search_workspace


def retrieve_documents(state: dict) -> dict:
    """Use the shared owner-scoped hybrid retrieval tool."""
    result = search_workspace(
        db=state["db"],
        user_id=state["user_id"],
        conversation_id=state["conversation_id"],
        query=state["query"],
        attachment_file_ids=state.get("attachment_file_ids"),
    )
    return {"retrieval": result}