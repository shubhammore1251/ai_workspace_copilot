from __future__ import annotations
import hashlib
import json
import logging
from typing import Any
from app.agents.graphs.support_resolution.state import ResolutionState
from app.agents.graphs.support_resolution.prompts.resolution import (
    DRAFT_SYSTEM_PROMPT,
    REFINEMENT_SYSTEM_PROMPT,
)
from app.core.config import settings
from app.llm import UsageContext, create_chat_model
from app.services.customer_response_formatter import (
    CustomerResponseValidationError,
    format_customer_response,
)
from app.services.customer_response_quality import (
    customer_response_quality_issues,
    safe_customer_response_fallback,
)

logger = logging.getLogger(__name__)


def _trace(node: str, status: str = "completed", **details: Any) -> dict[str, Any]:
    return {"node": node, "status": status, **details}


MAX_CUSTOMER_RESPONSE_CHARS = 1200


def _enforce_customer_response_limit(
    value: str, limit: int = MAX_CUSTOMER_RESPONSE_CHARS
) -> str:
    """Enforce a hard character cap while preserving greeting and sign-off when possible."""
    text = str(value or "").strip()
    if len(text) <= limit:
        return text

    # Preserve a conventional closing when the model supplies one.
    lines = text.splitlines()
    signoff_index = next(
        (
            i
            for i, line in enumerate(lines)
            if line.strip().lower()
            in {"regards,", "kind regards,", "best regards,", "sincerely,"}
        ),
        None,
    )
    if signoff_index is not None:
        closing = "\n".join(
            line.rstrip() for line in lines[signoff_index:] if line.strip()
        )
        opening = "\n".join(lines[:signoff_index]).rstrip()
        separator = "\n\n" if opening else ""
        available = limit - len(separator) - len(closing)
        if available > 0:
            shortened = opening[:available].rstrip()
            if len(opening) > available:
                boundary = shortened.rfind(" ")
                if boundary >= max(0, available - 80):
                    shortened = shortened[:boundary].rstrip()
                shortened = shortened.rstrip(" .,;:-") + "…"
            return (shortened + separator + closing).strip()[:limit]

    shortened = text[: limit - 1]
    boundary = shortened.rfind(" ")
    if boundary >= limit - 80:
        shortened = shortened[:boundary]
    return shortened.rstrip(" .,;:-") + "…"


def generate_customer_response(state: ResolutionState) -> dict[str, Any]:
    action, context = state["recommended_action"], state["prepared_context"]
    additional_instructions = str(state.get("draft_instructions") or "").strip()
    max_response_characters = (
        1800 if additional_instructions else MAX_CUSTOMER_RESPONSE_CHARS
    )
    if additional_instructions:
        context = {
            **context,
            "additional_draft_instructions": additional_instructions[:2000],
        }
    tool_result = state.get("tool_result")
    if tool_result is not None and context.get("operational_lookup") is None:
        from app.agents.graphs.support_resolution.services.context_builder import (
            _bound_operational_payload,
        )

        context = {
            **context,
            "operational_lookup": _bound_operational_payload(tool_result),
        }
    refinement_system_prompt = REFINEMENT_SYSTEM_PROMPT.replace(
        "{max_characters}", str(max_response_characters)
    )
    draft: str | None = None
    draft_status, error = "not_generated", None
    generation_status = "skipped"
    refinement_status = "skipped"
    generation_usage: list[dict[str, Any]] = []
    prompt_fingerprints: list[dict[str, Any]] = []
    refinement_attempts = 0
    validation_issue_categories: list[str] = []
    provider_error_type: str | None = None

    def record_prompt(stage: str, value: str) -> None:
        prompt_fingerprints.append(
            {
                "stage": stage,
                "characters": len(value),
                "sha256": hashlib.sha256(value.encode("utf-8")).hexdigest(),
            }
        )

    def record_usage(stage: str, response: Any) -> None:
        usage = getattr(response, "usage_metadata", None) or {}
        if not isinstance(usage, dict) or not usage:
            return
        generation_usage.append(
            {
                "stage": stage,
                "input_tokens": usage.get("input_tokens"),
                "output_tokens": usage.get("output_tokens"),
                "total_tokens": usage.get("total_tokens"),
            }
        )

    missing = context["triage"].get("missing_information") or []
    if action == "escalate":
        draft = "Thank you for reporting this. Our support team will review the issue and follow up with the next steps."
        draft_status = "safe_fallback"
    elif action == "review_possible_duplicate":
        draft = "Thank you for contacting support. We’re reviewing this alongside your existing request and will follow up with the next steps."
        draft_status = "safe_fallback"
    elif not settings.openai_api_key.strip():
        draft = (
            "Thanks for contacting support. Could you please share "
            + str(missing[0]).replace("_", " ")
            + "?"
            if missing
            else "Thanks for contacting support. A support specialist will review the details and follow up."
        )
        draft_status, error = "safe_fallback", "openai_api_key_missing"
    else:
        try:
            generation_status = "running"
            from langchain_core.messages import HumanMessage, SystemMessage

            ticket_data = context.get("ticket") or {}
            generation_input = json.dumps(context, ensure_ascii=False, default=str)[
                :20000
            ]
            prompt_parts = {
                "system_instructions": DRAFT_SYSTEM_PROMPT,
                "ticket_and_retrieved_context": generation_input,
            }
            prompt_components = {}
            try:
                import tiktoken

                tokenizer = tiktoken.encoding_for_model(settings.open_ai_model)
                prompt_components = {
                    name: len(tokenizer.encode(value))
                    for name, value in prompt_parts.items()
                }
            except Exception:
                # Character-based estimates are explicitly marked as estimates.
                prompt_components = {
                    name: max(0, round(len(value) / 4))
                    for name, value in prompt_parts.items()
                }
                prompt_components["_estimated"] = True
            llm = create_chat_model(
                model=settings.open_ai_model,
                context=UsageContext(
                    workflow="support_resolution",
                    agent_name="support_resolution",
                    operation="customer_response_generation",
                    user_id=state.get("user_id"),
                    ticket_id=ticket_data.get("id"),
                    execution_id=state.get("execution_id"),
                    metadata={"prompt_components": prompt_components},
                ),
                api_key=settings.openai_api_key,
                timeout=settings.openai_model_timeout,
                reasoning_effort="medium",
                max_retries=1,
            )
            record_prompt(
                "initial_generation", DRAFT_SYSTEM_PROMPT + "\n" + generation_input
            )
            generation_response = llm.invoke(
                [
                    SystemMessage(content=DRAFT_SYSTEM_PROMPT),
                    HumanMessage(content=generation_input),
                ]
            )
            record_usage("initial_generation", generation_response)
            generated = generation_response.content
            if not isinstance(generated, str) or not generated.strip():
                raise ValueError("The model returned an empty initial draft.")
            generation_status = "completed"

            # A separate editorial pass checks relevance against the original customer query.
            refinement_input = {
                "customer_message": context.get("ticket", {}).get("body", ""),
                "ticket_subject": context.get("ticket", {}).get("subject", ""),
                "conversation_context": context.get("customer_history", {}),
                "verified_knowledge": context.get("knowledge_evidence", []),
                "operational_lookup": context.get("operational_lookup"),
                "initial_draft": generated.strip()[:6000],
                "maximum_characters": max_response_characters,
                "additional_instructions": additional_instructions[:2000],
            }
            refined = ""
            quality_issues: list[str] = []
            refinement_status = "running"
            for refinement_attempt in range(2):
                refinement_attempts += 1
                attempt_input = {
                    **refinement_input,
                    "previous_validation_issues": quality_issues,
                    "instruction": (
                        "Answer every part of the original customer question. Read the retrieved "
                        "policy evidence and operational lookup result. Use operational data only "
                        "when a connected read tool returned a matching record and explicit status. "
                        "A successful tool invocation alone does not prove payment/order success. "
                        "If lookup failed, returned no matching record, or status is ambiguous, say "
                        "that the live status could not be verified; never invent a result. "
                        "State relevant facts in your own words. If "
                        "the customer asks for both a policy and its timeline, include both when "
                        "supported. Reuse identifiers already present in the ticket. Do not invent "
                        "live order/payment status or ask for information already supplied. Remove "
                        "only irrelevant details and internal procedures. "
                        + (
                            "Follow the operator's additional drafting instructions below when they are "
                            "consistent with verified ticket facts, retrieved evidence, and safety rules. "
                            "Provide the requested level of detail without adding unsupported claims. "
                            + additional_instructions[:2000]
                            if additional_instructions
                            else "Keep the response concise while answering the customer's complete question."
                        )
                    ),
                }
                refinement_input_text = json.dumps(
                    attempt_input, ensure_ascii=False, default=str
                )[:16000]
                record_prompt(
                    f"refinement_attempt_{refinement_attempt + 1}",
                    refinement_system_prompt + "\n" + refinement_input_text,
                )
                refined_response = llm.invoke(
                    [
                        SystemMessage(content=refinement_system_prompt),
                        HumanMessage(content=refinement_input_text),
                    ]
                )
                record_usage(
                    f"refinement_attempt_{refinement_attempt + 1}", refined_response
                )
                refined = refined_response.content
                if not isinstance(refined, str) or not refined.strip():
                    quality_issues = ["The model returned an empty response."]
                else:
                    quality_issues = customer_response_quality_issues(
                        refined,
                        max_characters=max_response_characters,
                        customer_message=str(context.get("ticket", {}).get("body", "")),
                        knowledge_evidence=context.get("knowledge_evidence", []),
                    )
                    if not quality_issues:
                        break
                for issue in quality_issues:
                    normalized = str(issue).lower()
                    category = (
                        "incomplete_answer"
                        if any(
                            term in normalized
                            for term in ("question", "answer", "complete", "missing")
                        )
                        else "unsupported_claim"
                        if any(
                            term in normalized
                            for term in ("evidence", "unsupported", "claim")
                        )
                        else "length_or_format"
                        if any(
                            term in normalized
                            for term in ("character", "length", "format")
                        )
                        else "response_quality"
                    )
                    if category not in validation_issue_categories:
                        validation_issue_categories.append(category)

            if quality_issues:
                logger.warning(
                    "Customer response failed deterministic quality validation; using safe fallback. Issues: %s",
                    quality_issues,
                )
                draft = safe_customer_response_fallback(
                    context, company_name=str(context.get("company_name") or "Support")
                )
                draft_status = "safe_fallback"
                refinement_status = "failed"
                error = "response_quality_validation_failed"
            else:
                draft = refined.strip()
                draft_status = "generated"
                refinement_status = "completed"
        except Exception as exc:
            provider_error_type = type(exc).__name__[:80]
            if generation_status == "running":
                generation_status = "failed"
            if refinement_status == "running":
                refinement_status = "failed"
            logger.exception(
                "Support Resolution Agent response generation/refinement failed"
            )
            draft = (
                "Thanks for contacting support. Could you please share "
                + str(missing[0]).replace("_", " ")
                + "?"
                if missing
                else "Thanks for contacting support. A support specialist will review the details and follow up."
            )
            draft_status, error = "safe_fallback", type(exc).__name__

    try:
        # Normalize every path (generated, escalated, duplicate, and fallback) consistently.
        draft = format_customer_response(
            draft or "",
            company_name=str(context.get("company_name") or "Support"),
            max_length=3000,
        )
    except CustomerResponseValidationError:
        draft = safe_customer_response_fallback(
            context, company_name=str(context.get("company_name") or "Support")
        )
        draft_status = "safe_fallback"
        error = error or "response_formatter_validation_failed"

    # The hard cap applies after greeting and signature have been added.
    draft = _enforce_customer_response_limit(draft, max_response_characters)
    return {
        "draft_response": draft,
        "draft_status": draft_status,
        "draft_error": error,
        "draft_max_characters": max_response_characters,
        "execution_trace": [
            _trace(
                "resolution_agent",
                status="completed" if draft_status == "generated" else draft_status,
                generation_status=generation_status,
                refinement_status=refinement_status,
                max_characters=max_response_characters,
                character_count=len(draft),
                validation=(
                    "passed" if draft_status == "generated" else "failed_or_unavailable"
                ),
                generation_usage=generation_usage,
                prompt_fingerprints=prompt_fingerprints,
                model=settings.open_ai_model
                if generation_status != "skipped"
                else None,
                knowledge_evidence_count=len(context.get("knowledge_evidence") or []),
                generation_context_characters=len(
                    json.dumps(context, ensure_ascii=False, default=str)
                ),
                refinement_attempts=refinement_attempts,
                validation_issue_categories=validation_issue_categories,
                provider_error_type=provider_error_type,
            )
        ],
    }


def run(state: ResolutionState) -> dict[str, Any]:
    """Generate and format a customer-facing draft; never deliver it."""
    return generate_customer_response(state)
