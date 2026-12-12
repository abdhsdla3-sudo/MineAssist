from __future__ import annotations

import ipaddress
import json
import math
import os
from dataclasses import dataclass
from http.client import HTTPException
from typing import Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from . import cancellation
from .transport import DeadlineHTTPHandler

MAX_RESPONSE_BYTES = 262_144
MAX_PROMPT_CHARACTERS = 32_000
MAX_ANSWER_CHARACTERS = 4_000


class LLMUnavailableError(RuntimeError):
    pass


class LLMTimeoutError(LLMUnavailableError):
    pass


def clean_answer(value: object) -> str:
    # Match Minecraft/Java's UTF-16 string limit, including supplementary characters.
    if not isinstance(value, str) or sum(2 if ord(character) > 0xFFFF else 1 for character in value) > MAX_ANSWER_CHARACTERS:
        raise LLMUnavailableError("LLM returned an invalid answer")
    # Minecraft chat shows Markdown code marks literally (e.g. `enabled`), so drop backticks too.
    cleaned = "".join(character for character in value if character not in "§`" and (character.isprintable() or character == "\n")).strip()
    if not cleaned:
        raise LLMUnavailableError("LLM returned an empty answer after text validation")
    return cleaned


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "disabled"
    model: str = ""
    base_url: str = "http://127.0.0.1:11434"
    timeout_seconds: float = 20.0
    # Product default 0. Evaluations raise it to see how much answers vary (tools/eval_rounds.py).
    temperature: float = 0.0

    @classmethod
    def from_environment(cls, environment: Mapping[str, str] | None = None) -> LLMConfig:
        values = os.environ if environment is None else environment
        return cls(
            values.get("MINEASSIST_LLM_PROVIDER", "disabled").strip().lower(),
            values.get("MINEASSIST_LLM_MODEL", "").strip(),
            values.get("MINEASSIST_LLM_URL", "http://127.0.0.1:11434").strip(),
            float(values.get("MINEASSIST_LLM_TIMEOUT", "20")),
            float(values.get("MINEASSIST_LLM_TEMPERATURE", "0")),
        )

    def validate(self) -> None:
        if self.provider not in {"disabled", "ollama"}:
            raise ValueError("LLM provider must be disabled or ollama")
        if not math.isfinite(self.timeout_seconds) or not 1 <= self.timeout_seconds <= 60:
            raise ValueError("LLM timeout must be between 1 and 60 seconds")
        if not math.isfinite(self.temperature) or not 0 <= self.temperature <= 1.5:
            raise ValueError("LLM temperature must be between 0 and 1.5")
        if self.provider == "disabled":
            return
        if not self.model or len(self.model) > 200:
            raise ValueError("Ollama requires a model name")
        parsed = urlsplit(self.base_url)
        try:
            local = parsed.hostname == "localhost" or ipaddress.ip_address(parsed.hostname or "").is_loopback
            port = parsed.port
        except ValueError:
            local = False
            port = None
        if not local or parsed.scheme != "http" or parsed.username is not None or parsed.password is not None or parsed.path not in {"", "/"} or parsed.query or parsed.fragment or port == 0:
            raise ValueError("Ollama URL must be a local HTTP origin without credentials or path")


class LLMProvider(Protocol):
    def generate(self, system_prompt: str, user_prompt: str) -> str: ...

    def status(self) -> dict[str, object]: ...


class DisabledProvider:
    def status(self) -> dict[str, object]:
        return {"provider": "disabled", "configured": False, "model": None, "availability": "disabled", "loaded": False}

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        raise LLMUnavailableError("LLM is disabled")


class _RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        # A local endpoint must not redirect game context to another host.
        return None


class OllamaProvider:
    def __init__(self, config: LLMConfig) -> None:
        config.validate()
        self.config = config
        self.opener = build_opener(ProxyHandler({}), _RejectRedirect(), DeadlineHTTPHandler())

    def status(self) -> dict[str, object]:
        result: dict[str, object] = {"provider": "ollama", "configured": True, "model": self.config.model, "availability": "unavailable", "loaded": None}
        try:
            installed = self._model_names("/api/tags")
        except LLMUnavailableError:
            return result
        if _canonical_model_name(self.config.model) not in installed:
            result["availability"] = "model_missing"
            result["loaded"] = False
            return result
        result["availability"] = "model_available"
        try:
            result["loaded"] = _canonical_model_name(self.config.model) in self._model_names("/api/ps")
        except LLMUnavailableError:
            return result
        if result["loaded"]:
            result["availability"] = "model_loaded"
        return result

    def _model_names(self, endpoint: str) -> set[str]:
        # Read-only probes never load, generate, pull, or unload a model.
        request = Request(self.config.base_url.rstrip("/") + endpoint, headers={"Accept": "application/json"}, method="GET")
        try:
            with self.opener.open(request, timeout=0.75) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise LLMUnavailableError("LLM status response is too large")
            result = json.loads(body.decode("utf-8"))
        except (HTTPError, URLError, HTTPException, TimeoutError, OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
            raise LLMUnavailableError("Local LLM status check failed") from error
        models = result.get("models") if isinstance(result, dict) else None
        if not isinstance(models, list):
            raise LLMUnavailableError("LLM returned an invalid model list")
        names = set()
        for model in models:
            name = model.get("model", model.get("name")) if isinstance(model, dict) else None
            if not isinstance(name, str) or not name.strip() or len(name) > 200:
                raise LLMUnavailableError("LLM returned an invalid model name")
            names.add(_canonical_model_name(name))
        return names

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return self._generate(system_prompt, user_prompt)

    def generate_structured(self, system_prompt: str, user_prompt: str, schema: dict, *, timeout_seconds: float | None = None) -> str:
        return self._generate(system_prompt, user_prompt, schema, timeout_seconds)

    def _generate(self, system_prompt: str, user_prompt: str, schema: dict | None = None, timeout_seconds: float | None = None) -> str:
        cancellation.check()
        if len(system_prompt) + len(user_prompt) > MAX_PROMPT_CHARACTERS:
            raise LLMUnavailableError("LLM prompt is too large")
        payload = {
            "model": self.config.model,
            "stream": False,
            "keep_alive": "2m",
            # Ollama silently drops the start of a prompt longer than num_ctx; fail instead (400) so a cut-off
            # context never reaches an answer.
            "truncate": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            # Measured 2026-12-06 over 216 questions: prompts up to 2,042 tokens, outputs up to 224, so 8,192 leaves 4x room.
            # A longer context only costs VRAM (4B: 3.9GB at 8k, 5.0GB at 16k, 7.6GB at 32k). The output cap costs nothing,
            # so it is the same 1,024 for text and JSON (1,024 tokens is about 2,500 Korean characters, under MAX_ANSWER_CHARACTERS).
            "options": {"temperature": self.config.temperature, "num_predict": 1024, "num_ctx": 8192},
        }
        if schema is not None:
            payload["format"] = schema
        model = self.config.model.lower()
        # Hybrid-thinking Qwen3 8B under any tag (qwen3:8b-q4_K_M, hf.co/unsloth/Qwen3-8B-GGUF:Q3_K_M)
        # and Qwen3.5; the 2507 instruct models have no thinking switch.
        if model.startswith(("qwen3:8b", "qwen3.5:")) or "qwen3-8b" in model:
            # Qwen3.5 thinks by default too; thinking would consume the answer budget.
            # Keep the output budget for the user-visible plan and JSON fields.
            payload["think"] = False
        request = Request(
            self.config.base_url.rstrip("/") + "/api/chat",
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            {"Content-Type": "application/json; charset=utf-8", "Accept": "application/json"},
            method="POST",
        )
        try:
            timeout = self.config.timeout_seconds if timeout_seconds is None else min(self.config.timeout_seconds, timeout_seconds)
            if not math.isfinite(timeout) or timeout <= 0:
                raise LLMUnavailableError("LLM deadline exhausted")
            with self.opener.open(request, timeout=timeout) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise LLMUnavailableError("LLM response is too large")
            result = json.loads(body.decode("utf-8"))
        except (HTTPError, URLError, HTTPException, TimeoutError, OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
            # The game abandoned the question: stop here instead of falling back or retrying.
            cancellation.check()
            # Do not expose upstream bodies, model prompts, or context in errors.
            if isinstance(error, TimeoutError) or isinstance(error, URLError) and isinstance(error.reason, TimeoutError):
                raise LLMTimeoutError("Local LLM deadline exceeded") from error
            raise LLMUnavailableError("Local LLM request failed") from error
        if not isinstance(result, dict) or result.get("error") or result.get("done") is not True:
            raise LLMUnavailableError("LLM returned an incomplete response")
        model = result.get("model")
        if not isinstance(model, str) or _canonical_model_name(model) != _canonical_model_name(self.config.model):
            raise LLMUnavailableError("LLM model does not match configuration")
        # Token counts of the last call, for measuring how much of the context window prompts use.
        self.last_usage = {"promptTokens": result.get("prompt_eval_count"), "outputTokens": result.get("eval_count")}
        if result.get("done_reason") == "length":
            raise LLMUnavailableError("LLM explanation was truncated")
        message = result.get("message")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise LLMUnavailableError("LLM returned an invalid message role")
        answer = message.get("content") if isinstance(message, dict) else None
        return clean_answer(answer)


def create_provider(config: LLMConfig) -> LLMProvider:
    config.validate()
    return DisabledProvider() if config.provider == "disabled" else OllamaProvider(config)


def _canonical_model_name(name: str) -> str:
    return name if ":" in name.rsplit("/", 1)[-1] else name + ":latest"
