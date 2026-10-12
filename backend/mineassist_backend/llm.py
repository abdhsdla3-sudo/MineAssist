from __future__ import annotations

import ipaddress
import json
import math
import os
from dataclasses import dataclass
from typing import Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_RESPONSE_BYTES = 262_144
MAX_PROMPT_CHARACTERS = 32_000
MAX_ANSWER_CHARACTERS = 4_000


class LLMUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "disabled"
    model: str = ""
    base_url: str = "http://127.0.0.1:11434"
    timeout_seconds: float = 20.0

    @classmethod
    def from_environment(cls, environment: Mapping[str, str] | None = None) -> LLMConfig:
        values = os.environ if environment is None else environment
        return cls(
            values.get("MINEASSIST_LLM_PROVIDER", "disabled").strip().lower(),
            values.get("MINEASSIST_LLM_MODEL", "").strip(),
            values.get("MINEASSIST_LLM_URL", "http://127.0.0.1:11434").strip(),
            float(values.get("MINEASSIST_LLM_TIMEOUT", "20")),
        )

    def validate(self) -> None:
        if self.provider not in {"disabled", "ollama"}:
            raise ValueError("LLM provider must be disabled or ollama")
        if not math.isfinite(self.timeout_seconds) or not 1 <= self.timeout_seconds <= 60:
            raise ValueError("LLM timeout must be between 1 and 60 seconds")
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


class DisabledProvider:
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
        self.opener = build_opener(ProxyHandler({}), _RejectRedirect())

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if len(system_prompt) + len(user_prompt) > MAX_PROMPT_CHARACTERS:
            raise LLMUnavailableError("LLM prompt is too large")
        payload = {
            "model": self.config.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {"temperature": 0, "num_predict": 512},
        }
        request = Request(
            self.config.base_url.rstrip("/") + "/api/chat",
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            {"Content-Type": "application/json; charset=utf-8", "Accept": "application/json"},
            method="POST",
        )
        try:
            with self.opener.open(request, timeout=self.config.timeout_seconds) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise LLMUnavailableError("LLM response is too large")
            result = json.loads(body.decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
            # Do not expose upstream bodies, model prompts, or context in errors.
            raise LLMUnavailableError("Local LLM request failed") from error
        if not isinstance(result, dict) or result.get("error") or result.get("done") is not True:
            raise LLMUnavailableError("LLM returned an incomplete response")
        message = result.get("message")
        answer = message.get("content") if isinstance(message, dict) else None
        if not isinstance(answer, str) or not answer.strip() or len(answer) > MAX_ANSWER_CHARACTERS:
            raise LLMUnavailableError("LLM returned an invalid answer")
        return answer.strip()


def create_provider(config: LLMConfig) -> LLMProvider:
    config.validate()
    return DisabledProvider() if config.provider == "disabled" else OllamaProvider(config)
