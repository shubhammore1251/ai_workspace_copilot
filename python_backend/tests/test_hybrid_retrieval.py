from langchain_core.documents import Document

from app.services.retrieval.base import RetrievalHit
from app.services.retrieval.context import assemble_context
from app.services.retrieval.hybrid import retrieve_hybrid, reciprocal_rank_fusion
from app.services.retrieval.reranking import rerank_hits


def hit(text, method, rank, file_id="f1", chunk=0, score=0.5):
    return RetrievalHit(
        document=Document(
            page_content=text,
            metadata={
                "user_id": "u1",
                "file_id": file_id,
                "chunk_index": chunk,
                "filename": "report.pdf",
                "page": 2,
            },
        ),
        score=score,
        source_method=method,
        rank=rank,
    )


def test_rrf_promotes_document_found_by_both_retrievers():
    shared = hit("PostgreSQL indexes", "vector", 1)
    vector_only = hit("General workspace", "vector", 2, chunk=1)
    bm25_shared = hit("PostgreSQL indexes", "bm25", 1)
    bm25_only = hit("Database tuning", "bm25", 2, chunk=2)

    results = retrieve_hybrid([shared, vector_only], [bm25_shared, bm25_only])

    assert results[0].document.page_content == "PostgreSQL indexes"
    assert results[0].source_method == "hybrid"
    assert set(results[0].debug["sources"]) == {"vector", "bm25"}


def test_reranker_prioritizes_query_term_coverage():
    hits = [
        hit("A general guide to applications", "hybrid", 1, chunk=1),
        hit("PostgreSQL indexes improve query performance", "hybrid", 2, chunk=2),
    ]
    results = rerank_hits("PostgreSQL indexes", hits, limit=2)
    assert results[0].document.page_content.startswith("PostgreSQL indexes")
    assert results[0].source_method == "reranked"


def test_context_assembly_includes_citations_and_respects_limit():
    results = assemble_context([hit("Revenue increased", "reranked", 1)], max_chars=500)
    assert "[report.pdf, 2]" in results["context"]
    assert results["sources"][0]["file_id"] == "f1"
    assert len(results["context"]) <= 500


def test_rrf_invalid_limit_returns_empty():
    assert reciprocal_rank_fusion([[hit("x", "vector", 1)]], limit=0) == []
