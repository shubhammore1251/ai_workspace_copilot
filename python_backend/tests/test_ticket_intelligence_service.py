import uuid
from types import SimpleNamespace

from app.services.ticket_intelligence_service import (
    _identifier_values,
    build_ticket_facts,
    extract_ticket_references,
)


def test_external_ticket_ids_are_found_in_triage_and_nested_metadata():
    assert _identifier_values(
        {"triage": {"external_ticket_id": "E2E-REGRESSION-REFUND-001"}}
    ) == {"e2e-regression-refund-001"}
    assert "case-12345" in _identifier_values(
        {"provider": {"case_number": "CASE-12345"}}
    )


def test_ticket_facts_include_current_status_and_resolution_state():
    ticket = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        customer_email="customer@example.com",
        subject="Refund not received",
        body="Customer says refund has not arrived.",
        status="awaiting_review",
        category="billing",
        priority="normal",
        source="email",
        created_at=None,
        updated_at=None,
        duplicate_of=None,
        source_metadata={},
        triage={
            "external_ticket_id": "E2E-REGRESSION-REFUND-001",
            "customer_history": {"tickets_seen": 2},
        },
        resolution={
            "draft_status": "generated",
            "review_status": "pending_human_review",
            "draft_response": "We are checking.",
        },
    )
    facts = build_ticket_facts(ticket)
    assert "e2e-regression-refund-001" in facts["external_ids"]
    assert facts["status"] == "awaiting_review"
    assert facts["resolution"]["draft_status"] == "generated"
    assert facts["customer_history"]["tickets_seen"] == 2


def test_ticket_reference_extraction_does_not_require_the_word_ticket():
    assert extract_ticket_references("Investigate E2E-REGRESSION-REFUND-001") == [
        "e2e-regression-refund-001"
    ]
    assert extract_ticket_references(
        "Investigate ticket E2E-REGRESSION-DELIVERY-002"
    ) == ["e2e-regression-delivery-002"]
    assert extract_ticket_references("Open ticket #123456") == ["123456"]
    assert extract_ticket_references("Investigate INC-12345") == ["inc-12345"]


def test_escalation_prompt_respects_explicit_technical_team():
    from app.services.ticket_intelligence_service import (
        build_ticket_chat_system_prompt,
        classify_ticket_chat_intent,
    )

    intent = classify_ticket_chat_intent(
        "Draft an internal escalation message for the technical team."
    )
    prompt = build_ticket_chat_system_prompt(
        "Draft an internal escalation message for the technical team."
    )
    assert intent == {"kind": "internal_escalation", "team": "technical"}
    assert "requested destination team is technical" in prompt
    assert "Do not redirect the escalation to Billing" in prompt


def test_missing_information_separates_customer_questions_from_internal_checks():
    from app.services.ticket_intelligence_service import build_ticket_chat_system_prompt

    prompt = build_ticket_chat_system_prompt(
        "What information is missing to investigate this refund?"
    )
    assert "must be requested from the customer" in prompt
    assert "verify internally" in prompt
    assert (
        "Do not ask the customer for information staff can retrieve internally"
        in prompt
    )


def test_new_question_must_not_repeat_previous_answer():
    from app.services.ticket_intelligence_service import build_ticket_chat_system_prompt

    prompt = build_ticket_chat_system_prompt(
        "What should the technical team investigate?"
    )
    assert "do not repeat a previous answer" in prompt
    assert "fresh answer focused on that question" in prompt


def test_ticket_chat_prompt_enforces_readable_structured_responses():
    from app.services.ticket_intelligence_service import build_ticket_chat_system_prompt

    prompt = build_ticket_chat_system_prompt("Summarize this ticket.")
    assert "clear, natural, everyday professional English" in prompt
    assert "Keep paragraphs short" in prompt
    assert "bullet points" in prompt
    assert "Markdown table" in prompt
    assert "Avoid dense walls of text" in prompt


def test_attachment_analysis_prompt_enforces_readable_structured_responses():
    from app.services.ticket_intelligence_service import build_ticket_chat_system_prompt

    prompt = build_ticket_chat_system_prompt(
        "Analyze the attached file and explain its relevance to this ticket.",
        attachment_analysis=True,
    )
    assert "clear, natural, everyday professional English" in prompt
    assert "Keep paragraphs short" in prompt
    assert "Markdown table" in prompt
    assert "Avoid dense walls of text" in prompt


def test_document_follow_up_queries_keep_attachment_grounding_without_new_upload_ids():
    from app.services.ticket_intelligence_service import is_document_focused_query

    assert is_document_focused_query(
        "Extract the complete weekly ticket analysis table from the attached PDF."
    )
    assert is_document_focused_query(
        "Explain the key findings from this document in simple English."
    )
    assert is_document_focused_query(
        "Analyze the attached file and explain its relevance to this ticket."
    )


def test_company_policy_question_is_not_misclassified_as_document_follow_up():
    from app.services.ticket_intelligence_service import is_document_focused_query

    assert not is_document_focused_query(
        "What is our cancellation and compensation policy?"
    )



def test_internal_note_draft_prompt_excludes_application_diagnostics():
    from app.services.ticket_intelligence_service import build_ticket_chat_system_prompt

    prompt = build_ticket_chat_system_prompt(
        "Draft internal note for the currently open support ticket. "
        "Use only facts from the ticket context."
    )
    assert "Return ONLY the note text" in prompt
    assert "normally 60-140 words" in prompt
    assert "integration failures, API errors, missing scopes/fields" in prompt
    assert "prior failed HubSpot note attempts" in prompt
    assert "Do not invent checks, outcomes, owners, timelines, or commitments" in prompt
    assert "operator will review and explicitly submit this note" in prompt
