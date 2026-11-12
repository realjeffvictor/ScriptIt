import json
from typing import Any
from urllib.request import Request

from fastapi import HTTPException

from app.core.config import settings


_SUPPORTED_PROVIDERS = {"anthropic", "gemini", "openai", "openai-compatible", "openrouter"}
_OPENAI_BASE_URL = "https://api.openai.com/v1"
_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
_ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"


def missing_configuration_variable() -> str | None:
    if not settings.AI_API_KEY:
        return "AI_API_KEY"
    if settings.AI_PROVIDER.strip().lower() not in _SUPPORTED_PROVIDERS:
        return "AI_PROVIDER"
    return None


def create_chat_request(
    messages: list[dict[str, str]],
    *,
    stream: bool = False,
    temperature: float = 0.6,
) -> Request:
    missing_variable = missing_configuration_variable()
    if missing_variable:
        raise HTTPException(
            status_code=503,
            detail=f"AI is not configured. Set {missing_variable} in scriptforge/backend/.env and restart the API.",
        )

    provider = settings.AI_PROVIDER.strip().lower()
    if provider == "anthropic":
        system_message = next((message["content"] for message in messages if message["role"] == "system"), "")
        conversation = [message for message in messages if message["role"] != "system"]
        url = _ANTHROPIC_MESSAGES_URL
        headers = {
            "x-api-key": settings.AI_API_KEY or "",
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
            "Accept": "text/event-stream" if stream else "application/json",
        }
        payload: dict[str, Any] = {
            "model": settings.AI_MODEL,
            "max_tokens": 4096,
            "temperature": temperature,
            "stream": stream,
            "system": system_message,
            "messages": conversation,
        }
    else:
        if provider == "gemini":
            base_url = _GEMINI_BASE_URL
        elif provider == "openrouter":
            base_url = settings.AI_BASE_URL or _OPENROUTER_BASE_URL
        else:
            base_url = settings.AI_BASE_URL or _OPENAI_BASE_URL
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.AI_API_KEY}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream" if stream else "application/json",
        }
        payload = {
            "model": settings.AI_MODEL,
            "temperature": temperature,
            "stream": stream,
            "messages": messages,
        }

    return Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )


def response_text(response: dict[str, Any]) -> str:
    provider = settings.AI_PROVIDER.strip().lower()
    if provider == "anthropic":
        blocks = response["content"]
        return "".join(
            block["text"]
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
        )
    content = response["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise TypeError("The provider response content was not text.")
    return content


def streamed_text(line: bytes) -> str:
    if not line.startswith(b"data:"):
        return ""
    data = line[5:].strip()
    if not data or data == b"[DONE]":
        return ""
    try:
        event = json.loads(data)
    except json.JSONDecodeError:
        return ""
    if not isinstance(event, dict):
        return ""

    if settings.AI_PROVIDER.strip().lower() == "anthropic":
        delta = event.get("delta", {})
        if not isinstance(delta, dict):
            return ""
        chunk = delta.get("text", "") if event.get("type") == "content_block_delta" else ""
    else:
        try:
            chunk = event["choices"][0]["delta"].get("content", "")
        except (KeyError, IndexError, TypeError):
            return ""
    return chunk if isinstance(chunk, str) else ""
