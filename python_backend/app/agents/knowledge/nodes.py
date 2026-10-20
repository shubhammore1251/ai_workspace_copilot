from app.services.retrieval_service import retrieve


def retrieve_documents(state: dict) -> dict:
    """Use the existing user-scoped hybrid retrieval service."""
    result = retrieve(
        db=state["db"],
        user_id=state["user_id"],
        query=state["query"],
    )
    return {"retrieval": result}