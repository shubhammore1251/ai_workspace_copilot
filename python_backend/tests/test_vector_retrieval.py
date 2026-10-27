from langchain_core.documents import Document

from app.services.retrieval.vector import retrieve_vector


class FakeStore:
    def __init__(self, results):
        self.results = results
        self.kwargs = None

    def similarity_search_with_score(self, query, **kwargs):
        self.kwargs = kwargs
        return self.results


def test_vector_retrieval_filters_results_against_user_and_eligible_files():
    good = Document(
        page_content="Revenue report",
        metadata={"user_id": "u1", "conversation_id": "c1", "file_id": "f1"},
    )
    wrong_user = Document(
        page_content="Private other user",
        metadata={"user_id": "u2", "conversation_id": "c1", "file_id": "f2"},
    )
    stale_file = Document(
        page_content="Pending file",
        metadata={"user_id": "u1", "conversation_id": "c1", "file_id": "f2"},
    )
    wrong_conversation = Document(
        page_content="Private other conversation",
        metadata={"user_id": "u1", "conversation_id": "c2", "file_id": "f1"},
    )
    store = FakeStore([
        (good, 0.9), (wrong_user, 0.8), (stale_file, 0.7),
        (wrong_conversation, 0.6),
    ])

    hits = retrieve_vector(store, "revenue", "u1", "c1", ["f1"], k=3)

    assert [hit.document.page_content for hit in hits] == ["Revenue report"]
    assert store.kwargs["filter"]["$and"][0] == {"user_id": "u1"}
    assert store.kwargs["filter"]["$and"][1] == {
        "conversation_id": {"$in": ["__workspace__", "c1"]}
    }


def test_vector_retrieval_empty_query_or_file_list_returns_empty():
    store = FakeStore([])
    assert retrieve_vector(store, " ", "u1", "c1", ["f1"]) == []
    assert retrieve_vector(store, "query", "u1", "c1", []) == []

def test_vector_retrieval_accepts_workspace_scope_for_same_owner():
    workspace_doc = Document(
        page_content="Order issue complaints require manual review after three cases.",
        metadata={
            "user_id": "u1",
            "conversation_id": "__workspace__",
            "scope": "workspace",
            "file_id": "workspace-file",
        },
    )
    store = FakeStore([(workspace_doc, 0.95)])
    hits = retrieve_vector(
        store, "manual review complaints", "u1", "c1", ["workspace-file"], k=3
    )
    assert len(hits) == 1
    assert hits[0].document.metadata["scope"] == "workspace"
