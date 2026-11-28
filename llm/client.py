"""
ForgeAI LLM client – thin wrapper around the OpenAI Chat Completions API.
Supports OpenAI and Google Gemini (via its OpenAI-compatible endpoint).
Controlled by env vars:
  LLM_PROVIDER=openai  (default) or gemini
  OPENAI_API_KEY       (for openai provider)
  GEMINI_API_KEY       (for gemini provider)
"""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import openai
from openai import OpenAI

import config
from llm.token_counter import count_messages

# Gemini OpenAI-compatible base URL
_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        provider = config.LLM_PROVIDER
        if provider == "gemini":
            if not config.GEMINI_API_KEY:
                raise ValueError(
                    "GEMINI_API_KEY is not set. Add it to your .env file."
                )
            _client = OpenAI(
                api_key=config.GEMINI_API_KEY,
                base_url=_GEMINI_BASE_URL,
                timeout=config.LLM_TIMEOUT,
                max_retries=config.LLM_MAX_RETRIES,
            )
        else:
            if not config.OPENAI_API_KEY:
                raise ValueError(
                    "OPENAI_API_KEY is not set. Add it to your .env file."
                )
            _client = OpenAI(
                api_key=config.OPENAI_API_KEY,
                timeout=config.LLM_TIMEOUT,
                max_retries=config.LLM_MAX_RETRIES,
            )
    return _client


def chat(
    messages: List[Dict[str, str]],
    *,
    model: Optional[str] = None,
    temperature: float = config.LLM_TEMPERATURE,
    max_tokens: int = 2048,
    json_mode: bool = False,
    tools: Optional[List[Dict[str, Any]]] = None,
    tool_choice: str = "auto",
) -> Dict[str, Any]:
    """
    Send a chat-completion request and return a normalised result dict:
        {
          "content": str,          # text reply (or "" if tool call)
          "tool_calls": list,      # list of tool call dicts (may be empty)
          "usage": {"prompt_tokens": int, "completion_tokens": int, "total_tokens": int},
          "latency_ms": float,
        }
    """
    model = model or config.LLM_MODEL
    is_gemini = config.LLM_PROVIDER == "gemini"

    # For Gemini: inject JSON instruction into the last user message instead of
    # using response_format (which Gemini's OpenAI-compat endpoint doesn't support).
    effective_messages = list(messages)
    if json_mode and is_gemini:
        # Append JSON instruction to the last user message
        last = effective_messages[-1]
        if last.get("role") == "user":
            effective_messages[-1] = {
                **last,
                "content": last["content"] + "\n\nRespond with valid JSON only. No markdown fences.",
            }

    kwargs: Dict[str, Any] = dict(
        model=model,
        messages=effective_messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    if json_mode and not is_gemini:
        kwargs["response_format"] = {"type": "json_object"}
    if tools and not is_gemini:
        # Gemini tool calling via OpenAI endpoint has reliability issues;
        # skip tool_choice param for Gemini (tools themselves are still passed)
        kwargs["tools"] = tools
        kwargs["tool_choice"] = tool_choice
    elif tools and is_gemini:
        kwargs["tools"] = tools

    t0 = time.monotonic()
    client = _get_client()
    fallback_models = (
        [model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
        if is_gemini
        else [model]
    )
    # Deduplicate while preserving order
    seen_models = []
    for m in fallback_models:
        if m not in seen_models:
            seen_models.append(m)

    last_exc: Optional[Exception] = None
    response = None
    for candidate_model in seen_models:
        kwargs["model"] = candidate_model
        try:
            response = client.chat.completions.create(**kwargs)
            break
        except (openai.InternalServerError, openai.RateLimitError) as exc:
            last_exc = exc
            continue
    if response is None:
        raise last_exc  # type: ignore[misc]
    latency_ms = (time.monotonic() - t0) * 1000

    choice = response.choices[0]
    content = choice.message.content or ""
    tool_calls_raw = choice.message.tool_calls or []

    # Strip markdown code fences if Gemini wrapped JSON in them
    if json_mode and is_gemini and content:
        stripped = content.strip()
        if stripped.startswith("```"):
            lines = stripped.split("\n")
            # Remove first line (```json or ```) and last line (```)
            inner = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            content = inner.strip()

    tool_calls = []
    for tc in tool_calls_raw:
        tool_calls.append(
            {
                "id": tc.id,
                "name": tc.function.name,
                "arguments": json.loads(tc.function.arguments or "{}"),
            }
        )

    usage = response.usage
    raw_msg = choice.message.model_dump(exclude_none=True) if hasattr(choice.message, "model_dump") else None
    return {
        "content": content,
        "tool_calls": tool_calls,
        "raw_message": raw_msg,
        "usage": {
            "prompt_tokens": usage.prompt_tokens if usage else 0,
            "completion_tokens": usage.completion_tokens if usage else 0,
            "total_tokens": usage.total_tokens if usage else 0,
        },
        "latency_ms": latency_ms,
    }


def chat_json(
    messages: List[Dict[str, str]],
    *,
    model: Optional[str] = None,
    temperature: float = 0.0,
    max_tokens: int = 2048,
) -> Any:
    """
    Like `chat()` but parses the response as JSON and returns the Python object.
    Raises `json.JSONDecodeError` if the model returns invalid JSON.
    """
    result = chat(
        messages,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=True,
    )
    return json.loads(result["content"])


def mini_chat(
    messages: List[Dict[str, str]],
    *,
    temperature: float = 0.0,
    max_tokens: int = 1024,
    json_mode: bool = False,
) -> Dict[str, Any]:
    """Use the cheaper mini model – for Judge / Eval calls."""
    return chat(
        messages,
        model=config.LLM_MINI_MODEL,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=json_mode,
    )


def mini_chat_json(
    messages: List[Dict[str, str]],
    *,
    temperature: float = 0.0,
    max_tokens: int = 1024,
) -> Any:
    result = mini_chat(
        messages, temperature=temperature, max_tokens=max_tokens, json_mode=True
    )
    return json.loads(result["content"])


def build_messages(
    system: str,
    user: str,
    history: Optional[List[Dict[str, str]]] = None,
) -> List[Dict[str, str]]:
    """Utility: assemble OpenAI messages list from components."""
    msgs: List[Dict[str, str]] = [{"role": "system", "content": system}]
    if history:
        msgs.extend(history)
    msgs.append({"role": "user", "content": user})
    return msgs
