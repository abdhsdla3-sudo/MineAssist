from __future__ import annotations

import json
import math
from http.client import HTTPException
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from .llm import LLMConfig, _RejectRedirect, _canonical_model_name
from . import cancellation
from .transport import DeadlineHTTPHandler

MAX_EMBEDDING_BYTES = 1_048_576
MAX_DIMENSIONS = 4_096


class EmbeddingUnavailableError(RuntimeError):
    pass


class EmbeddingProvider(Protocol):
    def embed(self, texts: tuple[str, ...], *, timeout_seconds: float = 2.0) -> tuple[tuple[float, ...], ...]: ...


def normalize_vector(values: object) -> tuple[float, ...]:
    if not isinstance(values, (list, tuple)) or not 1 <= len(values) <= MAX_DIMENSIONS:
        raise EmbeddingUnavailableError("Invalid embedding dimensions")
    converted = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise EmbeddingUnavailableError("Invalid embedding value")
        try:
            number = float(value)
        except (OverflowError, ValueError) as error:
            raise EmbeddingUnavailableError("Invalid embedding value") from error
        if not math.isfinite(number):
            raise EmbeddingUnavailableError("Non-finite embedding value")
        converted.append(number)
    # Scale first so even unusually large finite values cannot overflow the norm.
    scale = max(abs(value) for value in converted)
    if scale == 0:
        raise EmbeddingUnavailableError("Zero embedding vector")
    scaled = tuple(value / scale for value in converted)
    norm = math.sqrt(math.fsum(value * value for value in scaled))
    return tuple(value / norm for value in scaled)


class OllamaEmbeddingProvider:
    def __init__(self, config: LLMConfig) -> None:
        config.validate()
        if config.provider != "ollama":
            raise ValueError("Embedding provider requires an explicitly selected local model")
        self.config = config
        self.opener = build_opener(ProxyHandler({}), _RejectRedirect(), DeadlineHTTPHandler())

    def embed(self, texts: tuple[str, ...], *, timeout_seconds: float = 2.0) -> tuple[tuple[float, ...], ...]:
        if not 1 <= len(texts) <= 32 or any(not isinstance(text, str) or not text.strip() for text in texts) or sum(len(text) for text in texts) > 32_000:
            raise EmbeddingUnavailableError("Invalid embedding input size")
        if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 10:
            raise EmbeddingUnavailableError("Invalid embedding timeout")
        payload = {"model": self.config.model, "input": list(texts), "truncate": False}
        request = Request(self.config.base_url.rstrip("/") + "/api/embed", json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                          {"Content-Type": "application/json; charset=utf-8", "Accept": "application/json"}, method="POST")
        try:
            with self.opener.open(request, timeout=timeout_seconds) as response:
                body = response.read(MAX_EMBEDDING_BYTES + 1)
            if len(body) > MAX_EMBEDDING_BYTES:
                raise EmbeddingUnavailableError("Embedding response is too large")
            result = json.loads(body.decode("utf-8"))
        except (HTTPError, URLError, HTTPException, TimeoutError, OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
            cancellation.check()
            raise EmbeddingUnavailableError("Local embedding request failed") from error
        vectors = result.get("embeddings") if isinstance(result, dict) else None
        model = result.get("model") if isinstance(result, dict) else None
        if not isinstance(model, str) or _canonical_model_name(model) != _canonical_model_name(self.config.model):
            raise EmbeddingUnavailableError("Embedding model does not match configuration")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingUnavailableError("Embedding count does not match input")
        normalized = tuple(normalize_vector(vector) for vector in vectors)
        if len({len(vector) for vector in normalized}) != 1:
            raise EmbeddingUnavailableError("Embedding dimensions are inconsistent")
        return normalized
