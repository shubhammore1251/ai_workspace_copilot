from langchain_core.documents import Document

from app.agents.graphs.support_resolution.services.context_builder import (
    build_generation_context,
    build_knowledge_context,
    estimate_tokens,
)
from app.agents.graphs.support_resolution.services.evidence_processor import process_evidence
from app.agents.graphs.support_resolution.services.query_rewriter import build_ticket_queries
from app.agents.graphs.support_resolution.services.reranking_service import merge_query_rankings
from app.agents.graphs.support_resolution.services.response_evaluator import evaluate_customer_response
from app.services.retrieval.base import RetrievalHit


def test_query_rewriter_keeps_original_and_adds_bounded_ticket_variants():
    ticket = {
        "subject": "Refund not received for order ORD-1234",
        "body": "I cancelled the order last week and the refund has not arrived. Please explain the refund timeline.",
    }
    queries = build_ticket_queries(ticket)
    assert queries[0].startswith(ticket["subject"])
    assert ticket["subject"] in queries
    assert 1 <= len(queries) <= 3
    assert len({" ".join(query.lower().split()) for query in queries}) == len(queries)


def test_evidence_processor_removes_empty_and_duplicate_passages():
    evidence = [
        {"content": "Refunds take 5 business days.", "file_id": "f1", "location": "p1", "rank": 1},
        {"content": "Refunds take 5 business days.", "file_id": "f1", "location": "p1", "rank": 2},
        {"content": "   ", "file_id": "f2", "location": "p2"},
    ]
    selected, diagnostics = process_evidence(evidence)
    assert len(selected) == 1
    assert selected[0]["citation"] == "[Workspace document]"
    assert diagnostics["duplicate_count"] == 1
    assert diagnostics["rejected_empty_count"] == 1


def test_context_builder_obeys_conservative_token_budget():
    evidence = [{"citation": "[Policy, page 1]", "content": "refund timeline " * 200}]
    context, diagnostics = build_knowledge_context(evidence, max_tokens=100)
    assert estimate_tokens(context) <= 100
    assert diagnostics["truncated"] is True
    base = {"ticket": {"subject": "Refund"}, "knowledge_evidence": evidence}
    bounded, generation_diagnostics = build_generation_context(base, max_tokens=100)
    assert bounded["ticket"]["subject"] == "Refund"
    assert generation_diagnostics["estimated_tokens"] <= 100


def test_query_rrf_promotes_passages_retrieved_by_multiple_ticket_queries():
    def hit(text, query_index, rank):
        return RetrievalHit(
            document=Document(page_content=text, metadata={"file_id": text, "chunk_index": 0}),
            score=0.5,
            source_method="reranked",
            rank=rank,
            debug={"query_index": query_index},
        )
    results, diagnostics = merge_query_rankings(
        [hit("shared", 1, 1), hit("single", 1, 2), hit("shared", 2, 1)], limit=2
    )
    assert results[0].document.page_content == "shared"
    assert results[0].source_method == "query_rrf"
    assert diagnostics["method"] == "reciprocal_rank_fusion_across_ticket_queries"


def test_response_evaluator_flags_incomplete_policy_timeline_answer():
    result = evaluate_customer_response(
        "Hi, please share your order ID.\n\nRegards,\nSupport Team",
        customer_message="Could you explain the refund policy and timeline?",
        evidence=[{"content": "Eligible refunds are processed within 5 to 7 business days."}],
    )
    assert result["passed"] is False
    assert any("answer both" in issue for issue in result["issues"])


def test_response_evaluator_flags_internal_policy_leakage():
    result = evaluate_customer_response(
        "Supervisor approval is required.\n\nRegards,\nSupport Team",
        customer_message="What is the status?",
        evidence=[],
    )
    assert result["passed"] is False


def test_retrieval_metrics_report_recall_precision_mrr_and_ndcg():
    from app.agents.graphs.support_resolution.evaluators.retrieval_metrics import evaluate_retrieval

    metrics = evaluate_retrieval(
        ["irrelevant", "relevant-a", "relevant-b"],
        {"relevant-a", "relevant-b"},
        k=3,
    )
    assert metrics["recall_at_k"] == 1.0
    assert metrics["precision_at_k"] == 2 / 3
    assert metrics["mrr"] == 0.5
    assert 0 < metrics["ndcg_at_k"] < 1


def test_retrieval_metrics_handle_unlabeled_queries_and_invalid_k():
    import pytest
    from app.agents.graphs.support_resolution.evaluators.retrieval_metrics import evaluate_retrieval

    assert evaluate_retrieval(["a"], set())["recall_at_k"] is None
    with pytest.raises(ValueError, match="k must be positive"):
        evaluate_retrieval(["a"], {"a"}, k=0)
