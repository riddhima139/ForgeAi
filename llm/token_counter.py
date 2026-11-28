"""
Token counting utilities using tiktoken.
Used to guard context-window limits before sending requests.
"""
from __future__ import annotations

from typing import Dict, List

try:
    import tiktoken
    _enc = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_enc.encode(text))

    def count_messages(messages: List[Dict[str, str]]) -> int:
        """Approximate token count for an OpenAI messages list."""
        total = 0
        for m in messages:
            total += 4  # role overhead
            total += count_tokens(m.get("content", ""))
        total += 2  # reply priming
        return total

except Exception:
    # Fallback: rough char/4 approximation if tiktoken fails or has no network access
    def count_tokens(text: str) -> int:  # type: ignore[misc]
        return max(1, len(text) // 4)

    def count_messages(messages: List[Dict[str, str]]) -> int:  # type: ignore[misc]
        return sum(count_tokens(m.get("content", "")) for m in messages) + len(messages) * 4
