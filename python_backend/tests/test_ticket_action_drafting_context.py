from app.services.ticket_action_drafting_service import (
    build_action_context_retrieval_query,
    build_ticket_action_draft,
    build_ticket_action_draft_user_prompt,
    extract_requested_document_terms,
)


def test_action_draft_retrieval_query_uses_explicit_instructions_and_ticket_context():
    request = {
        "action": "gmail_send_email",
        "additional_instructions": (
            "Explain SYNC-409 using the Nimbusdesk knowledge document and include "
            "the documented escalation procedure."
        ),
    }

    query = build_action_context_retrieval_query(
        request,
        ticket_subject="URGENT: Slack connection fails",
        ticket_body="Customer cannot reconnect Slack after the previous admin left.",
    )

    assert "SYNC-409" in query
    assert "Nimbusdesk knowledge document" in query
    assert "Slack connection fails" in query
    assert "previous admin left" in query
    assert "customer-facing support email" in query


def test_action_draft_retrieval_query_uses_ticket_when_no_extra_instructions():
    query = build_action_context_retrieval_query(
        {
            "action": "slack_post_message",
            "additional_instructions": "",
        },
        ticket_subject="Unable to access account",
        ticket_body="Customer receives an authentication error after password reset.",
    )

    assert "Unable to access account" in query
    assert "authentication error" in query
    assert "internal Slack support update" in query


def test_existing_draft_action_contract_is_preserved():
    question, instructions = build_ticket_action_draft(
        {"action": "gmail_send_email", "additional_instructions": "Keep it concise."}
    )

    assert question.startswith("Draft customer email")
    assert "Keep it concise." in instructions


def test_final_draft_prompt_contains_exact_operator_instructions_and_ticket():
    prompt = build_ticket_action_draft_user_prompt(
        {
            "action": "gmail_send_email",
            "additional_instructions": (
                "Draft an email explaining the SYNC-409 error using the "
                "Nimbusdesk knowledge document. Include the recommended "
                "resolution and escalation procedure."
            ),
        },
        ticket_subject="URGENT: Unable to access customer account",
        ticket_body="Customer cannot access the account after the previous admin left.",
    )

    assert "SYNC-409" in prompt
    assert "Nimbusdesk knowledge document" in prompt
    assert "recommended resolution and escalation procedure" in prompt
    assert "previous admin left" in prompt
    assert "Do not replace requested source-based content with a generic" in prompt


def test_final_draft_prompt_without_extra_instructions_uses_ticket_and_rag():
    prompt = build_ticket_action_draft_user_prompt(
        {"action": "slack_post_message", "additional_instructions": ""},
        ticket_subject="Slack connection failure",
        ticket_body="The customer receives SYNC-409 when reconnecting.",
    )

    assert "Slack connection failure" in prompt
    assert "SYNC-409" in prompt
    assert "No additional drafting instructions" in prompt


def test_explicit_named_knowledge_document_is_extracted():
    terms = extract_requested_document_terms(
        "Draft an email explaining SYNC-409 using the Nimbusdesk knowledge document."
    )
    assert terms == ["Nimbusdesk"]


def test_generic_document_instruction_does_not_invent_a_filename():
    assert (
        extract_requested_document_terms(
            "Use the uploaded knowledge document to explain the error."
        )
        == []
    )
