from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace

import pytest

from app.services import email_classification_service as service


class FakeStructuredModel:
    def __init__(self, result):
        self.result = result
        self.messages = None

    def invoke(self, messages):
        self.messages = messages
        return self.result


def install_fake_chat_openai(monkeypatch, result):
    fake_model = FakeStructuredModel(result)

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def with_structured_output(self, schema):
            assert schema is service.EmailClassification
            return fake_model

    module = ModuleType("langchain_openai")
    module.ChatOpenAI = FakeChatOpenAI
    monkeypatch.setitem(sys.modules, "langchain_openai", module)

    messages_module = ModuleType("langchain_core.messages")

    class FakeMessage:
        def __init__(self, content):
            self.content = content

    messages_module.HumanMessage = FakeMessage
    messages_module.SystemMessage = FakeMessage
    core_module = ModuleType("langchain_core")
    core_module.messages = messages_module
    monkeypatch.setitem(sys.modules, "langchain_core", core_module)
    monkeypatch.setitem(sys.modules, "langchain_core.messages", messages_module)
    monkeypatch.setattr(service.settings, "openai_api_key", "test-key")
    return fake_model


def test_support_request_is_accepted_and_mailbox_keywords_are_context(monkeypatch):
    fake_model = install_fake_chat_openai(
        monkeypatch,
        {
            "classification": "support_request",
            "is_support_request": True,
            "confidence": 0.96,
            "reason": "The sender cannot access their account and requests assistance.",
        },
    )

    result = service.classify_support_email(
        subject="Unable to access my account",
        body="I cannot log in. Please investigate this error.",
        sender="customer@example.com",
        subject_keywords=["help", "issue", "unable"],
        gmail_labels=["INBOX", "UNREAD", "CATEGORY_PERSONAL"],
    )

    assert result.is_support_request is True
    assert result.classification == "support_request"
    assert "configured_subject_keywords" in fake_model.messages[1].content


def test_marketing_email_is_rejected_even_when_subject_keyword_matches(monkeypatch):
    install_fake_chat_openai(
        monkeypatch,
        {
            "classification": "marketing",
            "is_support_request": True,
            "confidence": 0.99,
            "reason": "A promotional survey invitation.",
        },
    )

    result = service.classify_support_email(
        subject="Got 30 seconds? Help us improve",
        body="Please complete our product feedback survey.",
        subject_keywords=["help"],
        gmail_labels=["CATEGORY_PROMOTIONS"],
    )

    assert result.is_support_request is False
    assert result.classification == "marketing"


def test_low_confidence_support_prediction_becomes_uncertain(monkeypatch):
    install_fake_chat_openai(
        monkeypatch,
        {
            "classification": "support_request",
            "is_support_request": True,
            "confidence": 0.52,
            "reason": "The intent is unclear.",
        },
    )

    result = service.classify_support_email(
        subject="Question",
        body="Can someone explain this?",
    )

    assert result.is_support_request is False
    assert result.classification == "uncertain"
    assert "Low confidence" in result.reason


def test_missing_api_key_fails_without_classifying(monkeypatch):
    monkeypatch.setattr(service.settings, "openai_api_key", "")

    with pytest.raises(service.EmailClassificationError):
        service.classify_support_email(
            subject="Unable to log in",
            body="Please help me access my account.",
        )
