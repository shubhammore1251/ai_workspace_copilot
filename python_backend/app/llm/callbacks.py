from __future__ import annotations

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
        self._started: dict[str, tuple[float, int]] = {}
        self._invocation_count = 0

    @staticmethod
    def _key(run_id: Any) -> str:
        return str(run_id or uuid.uuid4())

    def _start(self, run_id: Any) -> None:
        key = self._key(run_id)
        if key not in self._started:
            self._invocation_count += 1
            self._started[key] = (time.perf_counter(), self._invocation_count)

    def on_chat_model_start(
        self, serialized: dict[str, Any], messages: list[list[Any]],
        *, run_id: Any, **kwargs: Any
    ) -> None:
        self._start(run_id)

    def on_llm_start(
        self, serialized: dict[str, Any], prompts: list[str],
        *, run_id: Any, **kwargs: Any
    ) -> None:
        self._start(run_id)

    def on_llm_end(self, response: Any, *, run_id: Any, **kwargs: Any) -> None:
        key = self._key(run_id)
        started = self._started.pop(key, None)
        latency_ms = int((time.perf_counter() - started[0]) * 1000) if started else None
        invocation_index = started[1] if started else None
        input_tokens, output_tokens, total_tokens, cached_input_tokens = extract_token_usage(response)
        generations = getattr(response, "generations", None) or []
        if generations:
            for generation_group in generations:
                for generation in generation_group:
                    message = getattr(generation, "message", None)
                    if message is not None:
                        usage = extract_token_usage(message)
                        input_tokens = input_tokens if input_tokens is not None else usage[0]
                        output_tokens = output_tokens if output_tokens is not None else usage[1]
                        total_tokens = total_tokens if total_tokens is not None else usage[2]
                        cached_input_tokens = cached_input_tokens if cached_input_tokens is not None else usage[3]
                        if any(value is not None for value in usage):
                            break
                if any(value is not None for value in (input_tokens, output_tokens, total_tokens)):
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
            metadata={"invocation_index": invocation_index},
        )

    def on_llm_error(
        self, error: BaseException, *, run_id: Any, **kwargs: Any
    ) -> None:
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
