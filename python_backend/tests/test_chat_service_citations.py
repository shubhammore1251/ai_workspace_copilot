
"""Focused tests for chat-service evidence citation selection.

Run from the Python backend root:
    pytest -q tests/test_chat_service_citations.py
"""

import json
from types import SimpleNamespace

import pytest

from app.services.chat_service import _review_answer


class FakeLLM:
    def __init__(
        self,
        response: str | None = None,
        error: Exception | None = None,
    ):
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
            "source": "Example official source",
            "title": "Example official source",
            "url": "https://example.com",
        },
    ]


def test_returns_only_the_selected_valid_source(sources):
    llm = FakeLLM(
        json.dumps(
            {
                "answer": "The policy requires approval [handbook.pdf, 3].",
                "used_source_ids": ["doc-1"],
            }
        )
    )

    answer, cited = _review_answer(
        llm,
        "What is required?",
        "draft",
        "Evidence",
        sources,
    )

    assert answer == "The policy requires approval [handbook.pdf, 3]."
    assert [source["source_id"] for source in cited] == ["doc-1"]


def test_rejects_unknown_source_ids(sources):
    llm = FakeLLM(
        json.dumps(
            {
                "answer": "A claim [Example official source].",
                "used_source_ids": ["not-retrieved"],
            }
        )
    )

    answer, cited = _review_answer(
        llm,
        "Question?",
        "draft",
        "Evidence",
        sources,
    )

    assert answer == "A claim [Example official source]."
    assert cited == []


def test_reviewer_failure_uses_exact_cited_labels(sources):
    llm = FakeLLM(error=RuntimeError("review unavailable"))

    answer, cited = _review_answer(
        llm,
        "Question?",
        "Fact [handbook.pdf, 3].",
        "Evidence",
        sources,
    )

    assert answer == "Fact [handbook.pdf, 3]."
    assert [source["source_id"] for source in cited] == ["doc-1"]


def test_no_citations_returns_no_sources(sources):
    llm = FakeLLM(
        json.dumps(
            {
                "answer": "A general answer with no citation.",
                "used_source_ids": [],
            }
        )
    )

    answer, cited = _review_answer(
        llm,
        "Question?",
        "draft",
        "Evidence",
        sources,
    )

    assert answer == "A general answer with no citation."
    assert cited == []


def test_duplicate_source_ids_are_disambiguated():
    duplicate_sources = [
        {"source_id": "same", "citation": "[file.pdf, 1]"},
        {"source_id": "same", "citation": "[file.pdf, 2]"},
    ]

    llm = FakeLLM(
        json.dumps(
            {
                "answer": "Claim [file.pdf, 2].",
                "used_source_ids": ["same-2"],
            }
        )
    )

    answer, cited = _review_answer(
        llm,
        "Question?",
        "draft",
        "Evidence",
        duplicate_sources,
    )

    assert answer == "Claim [file.pdf, 2]."
    assert len(cited) == 1
    assert cited[0]["source_id"] == "same-2"
