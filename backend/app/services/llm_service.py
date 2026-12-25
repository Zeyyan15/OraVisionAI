"""
OraVisionAI — Language Model Client With Fallback

Tries each configured model in order until one returns a complete answer:
1. Groq primary model
2. Mistral model
3. Groq backup model

Both providers expose the same chat-completions request shape. API keys come from
the environment only and are never logged or returned.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
MAX_OUTPUT_TOKENS = 3000

_HTTP_REASONS = {
    401: "the API key was rejected",
    402: "the account has no API credit",
    403: "access was refused",
    404: "the model was not found",
    429: "the rate limit was reached",
}


@dataclass(frozen=True)
class LLMModel:
    provider: str
    model: str
    url: str
    api_key: str = field(repr=False)
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.provider} {self.model}"


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    failures: List[str]


class LLMUnavailableError(RuntimeError):
    """No model produced an answer. The message is safe to show to the user."""


def configured_models() -> List[LLMModel]:
    """The fallback chain, in order. Models whose provider has no key are left out."""
    settings = get_settings()
    groq_key = settings.groq_api_key.get_secret_value().strip()
    mistral_key = settings.mistral_api_key.get_secret_value().strip()

    def groq(model: str) -> LLMModel:
        extra: Dict[str, Any] = {"max_completion_tokens": MAX_OUTPUT_TOKENS}
        if "gpt-oss" in model:
            extra["reasoning_effort"] = "low"
        return LLMModel("Groq", model, GROQ_URL, groq_key, extra)

    chain: List[LLMModel] = []
    if groq_key and settings.llm_groq_model:
        chain.append(groq(settings.llm_groq_model))
    if mistral_key and settings.llm_mistral_model:
        chain.append(
            LLMModel("Mistral", settings.llm_mistral_model, MISTRAL_URL, mistral_key, {"max_tokens": MAX_OUTPUT_TOKENS})
        )
    if groq_key and settings.llm_groq_backup_model:
        chain.append(groq(settings.llm_groq_backup_model))
    return chain


def _answer_text(payload: Any) -> Optional[str]:
    """Returns the answer, or None when it is empty or was cut off."""
    choice = payload["choices"][0]
    content = choice["message"].get("content")
    if isinstance(content, list):  # some models return the answer in typed parts
        content = "".join(part.get("text", "") for part in content if part.get("type") == "text")
    # A cut-off answer could drop doses or warnings, so it counts as a failure.
    if choice.get("finish_reason") in ("length", "model_length") or not (content or "").strip():
        return None
    return content.strip()


async def generate(
    system_prompt: str,
    user_prompt: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> LLMResult:
    chain = configured_models()
    if not chain:
        raise LLMUnavailableError(
            "AI summaries are not set up. Add GROQ_API_KEY or MISTRAL_API_KEY to backend/.env and restart the backend."
        )

    failures: List[str] = []
    timeout = httpx.Timeout(get_settings().llm_timeout_seconds, connect=10.0)

    async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
        for config in chain:
            try:
                response = await client.post(
                    config.url,
                    headers={"Authorization": f"Bearer {config.api_key}"},
                    json={
                        "model": config.model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.2,
                        **config.extra,
                    },
                )
                if response.is_success:
                    text = _answer_text(response.json())
                    if text:
                        return LLMResult(text, config.provider, config.model, failures)
                    reason = "the answer was empty or cut off"
                else:
                    reason = _HTTP_REASONS.get(response.status_code, f"HTTP {response.status_code}")
            except httpx.TimeoutException:
                reason = "it took too long"
            except httpx.HTTPError:
                reason = "it could not be reached"
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                reason = "it sent an unreadable answer"

            logger.warning("Language model %s failed: %s", config.label, reason)
            failures.append(f"{config.label}: {reason}")

    raise LLMUnavailableError("No AI model could answer. " + "; ".join(failures) + ".")
