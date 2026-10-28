"""Regression tests for evidence citation validation and review status.

Copy to python_backend/tests/test_chat_service_citations.py and run:
    pytest -q tests/test_chat_service_citations.py
"""
import json
from types import SimpleNamespace

import pytest

from app.services.chat_service import _review_answer, _review_answer_detailed


class FakeLLM:
    def __init__(self, response: str | None = None, error: Exception | None = None):
        self.response = response
        self.error = error

    def invoke(self, _messages):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(content=self.response)


@pytest.fixture
def sources():
    return [
        {
            "source_id": "doc-1",
            "citation": "[handbook.pdf, 3]",
            "filename": "handbook.pdf",
            "location": "3",
        },
        {
            "source_id": "web-1",
            "citation": "[Web: Example official source (https://example.com)]",
            "source": "Web: Example official source (https://example.com)",
            "title": "Example official source",
            "url": "https://example.com",
        },
    ]


def test_returns_only_the_selected_valid_source(sources):
    llm = FakeLLM(json.dumps({
        "answer": "The policy requires approval [handbook.pdf, 3].",
        "used_source_ids": ["doc-1"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "What is required?", "draft", "Evidence", sources)
    assert answer == "The policy requires approval [handbook.pdf, 3]."
    assert [source["source_id"] for source in cited] == ["doc-1"]


def test_recovers_known_source_marker_when_reviewer_returns_unknown_id(sources):
    llm = FakeLLM(json.dumps({
        "answer": "A claim [Web: Example official source (https://example.com)].",
        "used_source_ids": ["not-retrieved"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "Question?", "draft", "Evidence", sources)
    assert answer == "A claim [Web: Example official source (https://example.com)]."
    assert [source["source_id"] for source in cited] == ["web-1"]


def test_unknown_citation_marker_does_not_create_a_source_citation(sources):
    llm = FakeLLM(json.dumps({
        "answer": "A claim [Web: Invented Publisher].",
        "used_source_ids": ["web-1"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "Question?", "draft", "Evidence", sources)
    assert "[Web: Invented Publisher]" in answer
    assert cited == []


def test_abbreviated_publisher_citation_is_canonicalized():
    source = {
        "source_id": "ibm-web-1",
        "citation": "[Web: Digital Payment Security (https://www.ibm.com/security)]",
        "source": "IBM",
        "title": "Digital Payment Security",
        "url": "https://www.ibm.com/security",
    }
    llm = FakeLLM(json.dumps({
        "answer": "IBM documents these controls [Web: IBM].",
        "used_source_ids": [],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(
        llm, "What controls?", "draft", "Evidence", [source]
    )
    assert "[Web: Digital Payment Security (https://www.ibm.com/security)]" in answer
    assert [item["source_id"] for item in cited] == ["ibm-web-1"]


def test_reviewer_failure_uses_exact_cited_labels(sources):
    llm = FakeLLM(error=RuntimeError("review unavailable"))
    answer, cited = _review_answer(
        llm, "Question?", "Fact [handbook.pdf, 3].", "Evidence", sources
    )
    assert answer == "Fact [handbook.pdf, 3]."
    assert [source["source_id"] for source in cited] == ["doc-1"]


def test_no_citations_returns_no_sources(sources):
    llm = FakeLLM(json.dumps({
        "answer": "A general answer with no citation.",
        "used_source_ids": [],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "Question?", "draft", "Evidence", sources)
    assert answer == "A general answer with no citation."
    assert cited == []


def test_duplicate_source_ids_are_disambiguated():
    duplicate_sources = [
        {"source_id": "same", "citation": "[file.pdf, 1]"},
        {"source_id": "same", "citation": "[file.pdf, 2]"},
    ]
    llm = FakeLLM(json.dumps({
        "answer": "Claim [file.pdf, 2].",
        "used_source_ids": ["same-2"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "Question?", "draft", "Evidence", duplicate_sources)
    assert answer == "Claim [file.pdf, 2]."
    assert len(cited) == 1
    assert cited[0]["source_id"] == "same-2"


def test_duplicate_file_location_sources_keep_highest_score():
    duplicate_sources = [
        {"source_id": "chunk-low", "file_id": "file-1", "filename": "policy.pdf",
         "location": "2", "citation": "[policy.pdf, 2]", "score": 0.3},
        {"source_id": "chunk-high", "file_id": "file-1", "filename": "policy.pdf",
         "location": "2", "citation": "[policy.pdf, 2]", "score": 0.8},
        {"source_id": "different-page", "file_id": "file-1", "filename": "policy.pdf",
         "location": "3", "citation": "[policy.pdf, 3]", "score": 0.7},
    ]
    llm = FakeLLM(json.dumps({
        "answer": "The policy states this [policy.pdf, 2].",
        "used_source_ids": ["chunk-high"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "What does it say?", "draft", "Evidence", duplicate_sources)
    assert answer == "The policy states this [policy.pdf, 2]."
    assert len(cited) == 1
    assert cited[0]["source_id"] == "chunk-high"


def test_web_citation_uses_exact_shared_label(sources):
    label = "Web: Example official source (https://example.com)"
    llm = FakeLLM(json.dumps({
        "answer": f"The official page confirms the claim [{label}].",
        "used_source_ids": ["web-1"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(llm, "What does the page say?", "draft", f"[{label}]\nEvidence", sources)
    assert f"[{label}]" in answer
    assert [source["source_id"] for source in cited] == ["web-1"]


def test_detailed_review_returns_insufficient_evidence_and_follow_up_query(sources):
    llm = FakeLLM(json.dumps({
        "answer": "The available evidence does not establish the latest figure.",
        "used_source_ids": [],
        "evidence_sufficient": False,
        "follow_up_query": "official 2026 latest figure primary source",
    }))
    answer, cited, sufficient, follow_up = _review_answer_detailed(
        llm, "What is the latest figure?", "Draft", "Partial evidence", sources
    )
    assert "does not establish" in answer
    assert cited == []
    assert sufficient is False
    assert follow_up == "official 2026 latest figure primary source"


def test_detailed_review_marks_supported_answer(sources):
    llm = FakeLLM(json.dumps({
        "answer": "The policy requires approval [handbook.pdf, 3].",
        "used_source_ids": ["doc-1"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited, sufficient, follow_up = _review_answer_detailed(
        llm, "What is required?", "Draft", "Policy evidence", sources
    )
    assert sufficient is True
    assert follow_up is None
    assert [source["source_id"] for source in cited] == ["doc-1"]



def test_web_title_only_citation_is_canonicalized_to_retrieved_url(sources):
    llm = FakeLLM(json.dumps({
        "answer": "The rating audit requires compliance [Web: Example official source].",
        "used_source_ids": ["web-1"],
        "evidence_sufficient": True,
        "follow_up_query": "",
    }))
    answer, cited = _review_answer(
        llm,
        "What does the web source say?",
        "draft",
        "Evidence",
        sources,
    )
    assert "[Web: Example official source (https://example.com)]" in answer
    assert len(cited) == 1
    assert cited[0]["url"] == "https://example.com"


def test_reviewer_failure_accepts_known_web_title_alias_only(sources):
    llm = FakeLLM(error=RuntimeError("review unavailable"))
    answer, cited = _review_answer(
        llm,
        "Question?",
        "Fact [Web: Example official source].",
        "Evidence",
        sources,
    )
    assert "[Web: Example official source (https://example.com)]" in answer
    assert [source["source_id"] for source in cited] == ["web-1"]
