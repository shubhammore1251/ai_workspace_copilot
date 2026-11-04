"""Workspace retrieval tools backed by the existing hybrid retrieval service."""
from langchain_core.tools import StructuredTool
from app.services.retrieval_service import retrieve


def search_workspace(db, user_id, conversation_id, query: str, attachment_file_ids=None) -> dict:
    return retrieve(
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
        query=query,
        attachment_file_ids=attachment_file_ids,
    )


def build_retrieval_tools(db, user_id):
    def _search(query: str) -> dict:
        result = search_workspace(db, user_id, query)
        return {"context": result.get("context", ""), "sources": result.get("sources", []), "result_count": len(result.get("results", []))}
    return [StructuredTool.from_function(
        func=_search,
        name="search_workspace_documents",
        description="Search only the authenticated user's indexed documents and return bounded context with citations.",
    )]