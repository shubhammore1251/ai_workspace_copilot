from __future__ import annotations

import asyncio
import time
from typing import Sequence

from langchain_core.embeddings import Embeddings
from openai import OpenAI

from app.core.config import settings
from app.llm.usage import UsageContext, record_usage


class TrackedOpenAIEmbeddings(Embeddings):
    """OpenAI embeddings implementation that records each embedding API request."""

    def __init__(
        self,
        *,
        model: str | None = None,
        context: UsageContext,
        api_key: str | None = None,
    ) -> None:
        self.model = model or settings.openai_embedding_model
        self.context = context
        key = api_key or settings.openai_api_key
        if not key.strip():
            raise RuntimeError("OpenAI API key is not configured")
        self.client = OpenAI(
            api_key=key,
            timeout=settings.openai_model_timeout,
            max_retries=1,
        )

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        started = time.perf_counter()
        try:
            response = self.client.embeddings.create(model=self.model, input=list(texts))
            vectors = [
                item.embedding
                for item in sorted(response.data, key=lambda item: item.index)
            ]
            usage = getattr(response, "usage", None)
            input_tokens = getattr(usage, "prompt_tokens", None)
            total_tokens = getattr(usage, "total_tokens", None)
            record_usage(
                context=self.context,
                provider="openai",
                model=self.model,
                input_tokens=input_tokens,
                output_tokens=0 if input_tokens is not None else None,
                total_tokens=total_tokens or input_tokens,
                latency_ms=int((time.perf_counter() - started) * 1000),
                status="succeeded",
                metadata={"input_count": len(texts), "modality": "embedding"},
            )
            return vectors
        except Exception as exc:
            record_usage(
                context=self.context,
                provider="openai",
                model=self.model,
                latency_ms=int((time.perf_counter() - started) * 1000),
                status="failed",
                error_type=type(exc).__name__,
                metadata={"input_count": len(texts), "modality": "embedding"},
            )
            raise

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> list[float]:
        vectors = self._embed([text])
        return vectors[0]

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return await asyncio.to_thread(self.embed_documents, texts)

    async def aembed_query(self, text: str) -> list[float]:
        return await asyncio.to_thread(self.embed_query, text)
