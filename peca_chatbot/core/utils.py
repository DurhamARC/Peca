"""Utilities for running the agent pipeline and interacting with LLMs."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Dict

from .models import Agent, AgentStep


class LLMClient(ABC):
    """Abstract interface for language model providers."""

    @abstractmethod
    def generate(self, prompt: str) -> str:
        """Return the model output for the given prompt."""


class OpenAIClient(LLMClient):
    """LLM client using the OpenAI API."""

    def __init__(self) -> None:
        try:
            import openai  # type: ignore
        except ImportError as exc:
            raise RuntimeError("openai package is required for OpenAIClient") from exc

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable not set")

        # Instantiate the new OpenAI client rather than relying on the
        # globally configured `openai` module to ensure compatibility with
        # openai>=1.0.0.
        self._client = openai.OpenAI(api_key=api_key)

    def generate(self, prompt: str) -> str:
        response = self._client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content.strip()




_CLIENTS: Dict[str, LLMClient] = {}


def get_llm_client(api_name: str) -> LLMClient:
    """Retrieve (or create) the LLM client for the given provider name."""
    name = api_name.lower()
    if name not in _CLIENTS:
        if name == "openai":
            _CLIENTS[name] = OpenAIClient()
        else:
            # Fallback stub client used for unknown APIs
            _CLIENTS[name] = _EchoClient(name)
    return _CLIENTS[name]


class _EchoClient(LLMClient):
    """Fallback client that simply echoes the prompt."""

    def __init__(self, name: str) -> None:
        self.name = name

    def generate(self, prompt: str) -> str:
        return f"{self.name} response to: {prompt}"


def _chat_history(chat, limit: int = 6) -> str:
    """Return the last few messages as a formatted conversation string."""
    messages = chat.messages.order_by("-timestamp")[:limit]
    lines = []
    for m in reversed(messages):
        prefix = "User:" if m.sender == "user" else "Bot:"
        lines.append(f"{prefix} {m.content}")
    return "\n".join(lines)


def run_pipeline(chat, user_message: str) -> str:
    """Run all active agents sequentially and return final output."""
    # Fetch active agents in the configured order. Ordering by the primary key
    # as a tiebreaker prevents inconsistent pipelines if two agents share the
    # same order value.
    agents = list(Agent.objects.filter(is_active=True).order_by("order", "id"))

    history = _chat_history(chat)
    current_input = history if history else f"User: {user_message}"

    first = True
    final_output = ""
    for idx, agent in enumerate(agents):
        agent_input = current_input
        if first and chat.personality and chat.personality.prompt:
            agent_input = f"{chat.personality.prompt}\n\n{agent_input}"
        prompt = f"{agent.prompt}\n\n{agent_input}"
        client = get_llm_client(agent.llm_api)
        output = client.generate(prompt)
        cleaned = output.strip()
        if cleaned.lower().startswith("reply:"):
            cleaned = cleaned[len("reply:"):].lstrip()
        output = cleaned
        AgentStep.objects.create(
            chat=chat,
            agent=agent,
            input_text=current_input,
            prompt_used=prompt,
            output_text=output,
        )

        is_last = idx == len(agents) - 1
        prefix = "Bot:" if is_last else f"{agent.name}:"
        current_input = f"{current_input}\n{prefix} {output}"
        final_output = output
        first = False

    chat.summary = final_output
    chat.save(update_fields=["summary"])
    return final_output
