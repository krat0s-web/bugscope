"""Accès au modèle. Une interface minimale, pour pouvoir injecter un faux modèle dans les tests."""
from __future__ import annotations

import os
from typing import Protocol


class LLM(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class AnthropicLLM:
    def __init__(self, model: str | None = None, max_tokens: int = 4096) -> None:
        import anthropic  # import tardif : les tests n'en ont pas besoin

        self.client = anthropic.Anthropic()  # lit ANTHROPIC_API_KEY
        self.model = model or os.environ.get("BUGSCOPE_MODEL", "claude-sonnet-5-5")
        self.max_tokens = max_tokens

    def complete(self, system: str, user: str) -> str:
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")
