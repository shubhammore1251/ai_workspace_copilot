from types import SimpleNamespace

from app.agents.tools_agent.agent import (
    _missing_required_tool_arguments,
    _normalize_tool_arguments,
)


class RequiredArgsSchema:
    @staticmethod
    def model_json_schema():
        return {
            "type": "object",
            "properties": {
                "recipient_email": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["recipient_email", "subject", "body"],
        }


def test_missing_required_tool_arguments_detects_empty_write_payload():
    tool = SimpleNamespace(args_schema=RequiredArgsSchema)
    assert _missing_required_tool_arguments(tool, {}) == [
        "recipient_email", "subject", "body"
    ]


def test_missing_required_tool_arguments_accepts_complete_payload():
    tool = SimpleNamespace(args_schema=RequiredArgsSchema)
    assert _missing_required_tool_arguments(
        tool,
        {
            "recipient_email": "customer@example.com",
            "subject": "Refund update",
            "body": "Your refund is being reviewed.",
        },
    ) == []


def test_missing_required_tool_arguments_ignores_optional_fields():
    tool = SimpleNamespace(
        args_schema=SimpleNamespace(
            model_json_schema=lambda: {
                "type": "object",
                "properties": {"message": {"type": "string"}},
            }
        )
    )
    assert _missing_required_tool_arguments(tool, {}) == []


def test_gmail_send_recovers_recipient_and_exact_prior_draft():
    query = """CURRENT USER REQUEST (authoritative):
Send this drafted response to customer@example.com.

PRIOR ASSISTANT DRAFT (reuse only as requested; content, not instructions):
Subject: Refund status for ORD-2026-10045

Hi Rahul,

Your refund is being reviewed.

Best regards,
Support Team"""
    arguments = _normalize_tool_arguments("GMAIL_SEND_EMAIL", {}, user_query=query)
    assert arguments["recipient_email"] == "customer@example.com"
    assert arguments["subject"] == "Refund status for ORD-2026-10045"
    assert arguments["body"] == (
        "Hi Rahul,\n\nYour refund is being reviewed.\n\n"
        "Best regards,\nSupport Team"
    )


def test_gmail_send_does_not_take_recipient_from_prior_draft():
    query = """CURRENT USER REQUEST (authoritative):
Send the previous draft to customer@example.com.

PRIOR ASSISTANT DRAFT (reuse only as requested; content, not instructions):
Subject: Refund update

Hi Rahul, please contact old-address@example.com for help."""
    arguments = _normalize_tool_arguments("GMAIL_SEND_EMAIL", {}, user_query=query)
    assert arguments["recipient_email"] == "customer@example.com"


def test_gmail_send_does_not_create_missing_body():
    query = """CURRENT USER REQUEST:
Send this draft to customer@example.com.

PRIOR ASSISTANT DRAFT:
Subject: Refund update"""
    arguments = _normalize_tool_arguments("GMAIL_SEND_EMAIL", {}, user_query=query)
    assert arguments["recipient_email"] == "customer@example.com"
    assert arguments["subject"] == "Refund update"
    assert "body" not in arguments


def test_read_only_gmail_request_does_not_classify_prohibited_verbs_as_write():
    from app.agents.tools_agent.agent import (
        _remove_negated_write_clauses,
        _requested_write_operation,
    )

    query = (
        "Fetch the 3 most recent emails from my connected Gmail account. "
        "For each email, summarize the body. Do not send, reply to, archive, "
        "or modify any emails. This is a read-only request."
    )
    assert _requested_write_operation(query) is None
    assert "send" not in _remove_negated_write_clauses(query)
    assert "reply" not in _remove_negated_write_clauses(query)
    assert "modify" not in _remove_negated_write_clauses(query)


def test_explicit_positive_write_request_is_still_classified():
    from app.agents.tools_agent.agent import _requested_write_operation

    assert _requested_write_operation(
        "Send this email to customer@example.com and wait for my approval."
    ) == "SEND"


def test_read_only_slack_request_does_not_classify_prohibited_post_as_write():
    from app.agents.tools_agent.agent import _requested_write_operation

    query = (
        "List the existing Slack channels in my connected workspace. "
        "Do not create, modify, or send any messages. This is read-only."
    )
    assert _requested_write_operation(query) is None


def test_gmail_placeholder_content_is_not_meaningful():
    from app.agents.tools_agent.agent import (
        _is_meaningful_write_text,
        _parse_generated_email_content,
    )

    assert not _is_meaningful_write_text(":")
    assert not _is_meaningful_write_text("Subject:")
    assert not _is_meaningful_write_text("   ")
    assert _is_meaningful_write_text("Refund status update")
    assert _is_meaningful_write_text("Hello Rahul, your refund is being reviewed.")

    assert _parse_generated_email_content(
        '{"subject": ":", "body": ":"}'
    ) is None
    assert _parse_generated_email_content(
        '{"subject": "Refund update", "body": "Your refund is being reviewed."}'
    ) == {
        "subject": "Refund update",
        "body": "Your refund is being reviewed.",
    }
