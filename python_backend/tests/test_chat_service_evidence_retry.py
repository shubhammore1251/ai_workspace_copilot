
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import chat_service


class FakeLLM:
    def __init__(self, *responses: str):
        self.responses = list(responses)
        self.invoke = Mock(side_effect=self._invoke)

    def _invoke(self, _messages):
        if not self.responses:
            raise AssertionError("Unexpected additional LLM invocation")
        return SimpleNamespace(content=self.responses.pop(0))


class FakeDB:
    def __init__(self):
        self.added = []
        self.committed = False
        self.rolled_back = False

    def scalar(self, _statement):
        return None

    def scalars(self, _statement):
        return SimpleNamespace(all=lambda: [])

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        self.committed = True

    def refresh(self, _obj):
        pass

    def rollback(self):
        self.rolled_back = True


@pytest.fixture
def setup_chat(monkeypatch):
    db = FakeDB()
    user_id = chat_service.uuid.uuid4()
    conversation_id = chat_service.uuid.uuid4()

    initial_sources = [
        {
            "source_id": "web-existing",
            "title": "Existing source",
            "url": "https://existing.example",
            "citation": "[Web: Existing source (https://existing.example)]",
        }
    ]

    retrieval = {
        "context": "[Existing evidence]\nPartial information.",
        "results": [{"content": "Partial information."}],
        "sources": list(initial_sources),
        "evidence_plan": {"action": "web_search"},
    }

    monkeypatch.setattr(
        chat_service,
        "get_conversation",
        Mock(return_value=SimpleNamespace(id=conversation_id)),
    )
    monkeypatch.setattr(
        chat_service,
        "add_user_message",
        Mock(return_value=SimpleNamespace(role="user", content="What is the latest figure?")),
    )
    monkeypatch.setattr(
        chat_service,
        "_associate_pending_uploads",
        Mock(),
    )
    monkeypatch.setattr(
        chat_service,
        "_associate_artifacts_with_message",
        Mock(),
    )
    monkeypatch.setattr(
        chat_service,
        "run_agent_workflow",
        Mock(
            return_value={
                "retrieval": retrieval,
                "agent_result": {},
                "execution": {
                    "status": "completed",
                    "agents": [],
                    "final_agent": "knowledge",
                    "events": [],
                    "model_calls": None,
                    "artifacts": [],
                },
            }
        ),
    )

    monkeypatch.setattr(chat_service.settings, "openai_api_key", "test-key")
    monkeypatch.setattr(chat_service.settings, "tavily_api_key", "test-tavily-key")
    monkeypatch.setattr(chat_service.settings, "open_ai_model", "test-model")
    monkeypatch.setattr(chat_service.settings, "openai_model_timeout", 10)

    llm = FakeLLM("Initial draft", "Retry draft")
    monkeypatch.setattr(
        chat_service,
        "ChatOpenAI",
        Mock(return_value=llm),
    )

    return SimpleNamespace(
        db=db,
        user_id=user_id,
        conversation_id=conversation_id,
        retrieval=retrieval,
        initial_sources=initial_sources,
        llm=llm,
    )


def run_chat(setup):
    return chat_service.process_chat_message(
        db=setup.db,
        user_id=setup.user_id,
        conversation_id=setup.conversation_id,
        content="What is the latest figure?",
    )


def test_insufficient_web_evidence_triggers_only_one_retry(
    setup_chat, monkeypatch
):
    setup = setup_chat
    review = Mock(
        side_effect=[
            (
                "Initial reviewed answer",
                list(setup.initial_sources),
                False,
                "official latest figure primary source",
            ),
            (
                "Retry reviewed answer",
                [],
                False,
                "another search query",
            ),
        ]
    )
    search = Mock(
        return_value=[
            {
                "title": "Additional source",
                "url": "https://additional.example",
                "content": "Additional evidence.",
            }
        ]
    )

    monkeypatch.setattr(chat_service, "_review_answer_detailed", review)
    monkeypatch.setattr(
        chat_service, "search_additional_web_evidence", search
    )

    _user_message, assistant_message, sources, execution = run_chat(setup)

    assert assistant_message.content == "Retry reviewed answer"
    assert sources == []
    assert setup.retrieval["answer_evidence_sufficient"] is False
    assert setup.retrieval["evidence_retry_performed"] is True

    assert search.call_count == 1
    assert search.call_args.kwargs["query"] == (
        "official latest figure primary source"
    )
    assert search.call_args.kwargs["original_query"] == (
        "What is the latest figure?"
    )
    assert search.call_args.kwargs["existing_urls"] == {
        "https://existing.example"
    }
    assert search.call_args.kwargs["limit"] == 5

    assert review.call_count == 2
    assert setup.llm.invoke.call_count == 2
    assert setup.db.committed is True


def test_sufficient_initial_evidence_skips_retry(setup_chat, monkeypatch):
    setup = setup_chat
    review = Mock(
        return_value=(
            "Supported answer",
            list(setup.initial_sources),
            True,
            None,
        )
    )
    search = Mock()

    monkeypatch.setattr(chat_service, "_review_answer_detailed", review)
    monkeypatch.setattr(
        chat_service, "search_additional_web_evidence", search
    )

    _user_message, assistant_message, sources, _execution = run_chat(setup)

    assert assistant_message.content == "Supported answer"
    assert sources == setup.initial_sources
    assert setup.retrieval["answer_evidence_sufficient"] is True
    assert setup.retrieval["evidence_retry_performed"] is False
    search.assert_not_called()
    assert review.call_count == 1
    assert setup.llm.invoke.call_count == 1


@pytest.mark.parametrize("search_failure", ["empty", "exception"])
def test_failed_or_empty_retry_preserves_initial_reviewed_answer(
    setup_chat, monkeypatch, search_failure
):
    setup = setup_chat
    review = Mock(
        return_value=(
            "Initial reviewed answer",
            list(setup.initial_sources),
            False,
            "official source for latest figure",
        )
    )

    if search_failure == "empty":
        search = Mock(return_value=[])
    else:
        search = Mock(side_effect=RuntimeError("Search unavailable"))

    monkeypatch.setattr(chat_service, "_review_answer_detailed", review)
    monkeypatch.setattr(
        chat_service, "search_additional_web_evidence", search
    )

    _user_message, assistant_message, sources, _execution = run_chat(setup)

    assert assistant_message.content == "Initial reviewed answer"
    assert sources == setup.initial_sources
    assert setup.retrieval["answer_evidence_sufficient"] is False

    # The retry was attempted, even though it produced no usable evidence.
    assert setup.retrieval["evidence_retry_performed"] is True
    search.assert_called_once()
    assert review.call_count == 1
    assert setup.llm.invoke.call_count == 1


def test_workspace_only_evidence_plan_never_triggers_web_retry(
    setup_chat, monkeypatch
):
    setup = setup_chat
    setup.retrieval["evidence_plan"] = {"action": "workspace_only"}

    review = Mock(
        return_value=(
            "Workspace evidence is insufficient.",
            [],
            False,
            "search the public web for this",
        )
    )
    search = Mock()

    monkeypatch.setattr(chat_service, "_review_answer_detailed", review)
    monkeypatch.setattr(
        chat_service, "search_additional_web_evidence", search
    )

    _user_message, assistant_message, sources, _execution = run_chat(setup)

    assert assistant_message.content == "Workspace evidence is insufficient."
    assert sources == []
    assert setup.retrieval["answer_evidence_sufficient"] is False
    assert setup.retrieval["evidence_retry_performed"] is False
    search.assert_not_called()
    assert review.call_count == 1
    assert setup.llm.invoke.call_count == 1
