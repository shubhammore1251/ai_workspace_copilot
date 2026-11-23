from __future__ import annotations

import json
import time
import uuid
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

from app.llm.usage import UsageContext, extract_token_usage, record_usage


class LLMUsageCallbackHandler(BaseCallbackHandler):
    """Persist usage for each LangChain chat-model run."""

    raise_error = False

    def __init__(self, *, context: UsageContext, provider: str, model: str) -> None:
        self.context = context
        self.provider = provider
        self.model = model
        self._started: dict[str, tuple[float, int, dict[str, int | bool] | None]] = {}
        self._invocation_count = 0

    @staticmethod
    def _key(run_id: Any) -> str:
        return str(run_id or uuid.uuid4())

    def _count_tokens(self, value: str) -> tuple[int, bool]:
        try:
            import tiktoken

            try:
                encoding = tiktoken.encoding_for_model(self.model)
            except KeyError:
                encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(value)), False
        except Exception:
            return max(0, round(len(value) / 4)), True

    def _prompt_components(self, messages: Any) -> dict[str, int | bool] | None:
        if not messages:
            return None
        components: dict[str, int | bool] = {}
        flattened = (
            messages[0]
            if isinstance(messages, list) and messages and isinstance(messages[0], list)
            else messages
        )

        def add_component(name: str, value: str) -> None:
            count, was_estimated = self._count_tokens(value)
            components[name] = int(components.get(name, 0)) + count
            if was_estimated:
                components["_estimated"] = True

        for message in flattened:
            content = getattr(message, "content", None)
            if not isinstance(content, str):
                content = str(content or "")
            role = str(
                getattr(message, "type", "") or getattr(message, "role", "unknown")
            ).lower()
            if role in {"system", "developer"}:
                add_component("system_instructions", content)
                continue
            if role in {"ai", "assistant"}:
                add_component("conversation_history", content)
                continue
            if role in {"tool", "function"}:
                add_component("tool_and_retrieved_context", content)
                continue
            if "CURRENT OPERATOR REQUEST" in content:
                add_component("user_input", content)
                continue
            try:
                payload = json.loads(content)
            except (TypeError, ValueError):
                add_component("user_and_ticket_context", content)
                continue
            if not isinstance(payload, dict):
                add_component("user_and_ticket_context", content)
                continue
            for key, value in payload.items():
                normalized = str(key).casefold()
                if any(
                    marker in normalized
                    for marker in (
                        "retriev",
                        "evidence",
                        "knowledge",
                        "document",
                        "vector",
                        "attachment",
                    )
                ):
                    name = "retrieved_document_context"
                elif any(
                    marker in normalized
                    for marker in ("history", "conversation", "prior")
                ):
                    name = "conversation_history"
                elif any(
                    marker in normalized
                    for marker in ("ticket", "customer", "support_resolution")
                ):
                    name = "ticket_customer_context"
                elif any(
                    marker in normalized for marker in ("question", "request", "query")
                ):
                    name = "user_input"
                else:
                    name = "other_context"
                add_component(name, json.dumps(value, ensure_ascii=False, default=str))
        if not components:
            return None
        # Component tokenization excludes some provider-specific message framing.
        components["_approximate"] = True
        return components

    def _start(self, run_id: Any, messages: Any = None) -> None:
        key = self._key(run_id)
        if key not in self._started:
            self._invocation_count += 1
            self._started[key] = (
                time.perf_counter(),
                self._invocation_count,
                self._prompt_components(messages),
            )

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[Any]],
        *,
        run_id: Any,
        **kwargs: Any,
    ) -> None:
        self._start(run_id, messages)

    def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        *,
        run_id: Any,
        **kwargs: Any,
    ) -> None:
        self._start(
            run_id,
            [
                [
                    type("PromptMessage", (), {"content": prompt, "type": "human"})()
                    for prompt in prompts
                ]
            ],
        )

    def on_llm_end(self, response: Any, *, run_id: Any, **kwargs: Any) -> None:
        key = self._key(run_id)
        started = self._started.pop(key, None)
        latency_ms = int((time.perf_counter() - started[0]) * 1000) if started else None
        invocation_index = started[1] if started else None
        prompt_components = started[2] if started else None
        input_tokens, output_tokens, total_tokens, cached_input_tokens = (
            extract_token_usage(response)
        )
        generations = getattr(response, "generations", None) or []
        if generations:
            for generation_group in generations:
                for generation in generation_group:
                    message = getattr(generation, "message", None)
                    if message is not None:
                        usage = extract_token_usage(message)
                        input_tokens = (
                            input_tokens if input_tokens is not None else usage[0]
                        )
                        output_tokens = (
                            output_tokens if output_tokens is not None else usage[1]
                        )
                        total_tokens = (
                            total_tokens if total_tokens is not None else usage[2]
                        )
                        cached_input_tokens = (
                            cached_input_tokens
                            if cached_input_tokens is not None
                            else usage[3]
                        )
                        if any(value is not None for value in usage):
                            break
                if any(
                    value is not None
                    for value in (input_tokens, output_tokens, total_tokens)
                ):
                    break
        record_usage(
            context=self.context,
            provider=self.provider,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            cached_input_tokens=cached_input_tokens,
            latency_ms=latency_ms,
            status="succeeded",
            metadata={
                "invocation_index": invocation_index,
                **(
                    {"prompt_components": prompt_components}
                    if prompt_components
                    else {}
                ),
            },
        )

    def on_llm_error(self, error: BaseException, *, run_id: Any, **kwargs: Any) -> None:
        key = self._key(run_id)
        started = self._started.pop(key, None)
        latency_ms = int((time.perf_counter() - started[0]) * 1000) if started else None
        invocation_index = started[1] if started else None
        record_usage(
            context=self.context,
            provider=self.provider,
            model=self.model,
            latency_ms=latency_ms,
            status="failed",
            error_type=type(error).__name__,
            metadata={"invocation_index": invocation_index},
        )
