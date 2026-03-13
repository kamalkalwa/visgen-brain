"""Anthropic LLM provider."""
import json
import os
from typing import Any, AsyncIterator, Optional

from src.llm.base import BaseLLM, LLMResponse


class AnthropicLLM(BaseLLM):
    """Anthropic provider using the anthropic SDK (AsyncAnthropic)."""

    def __init__(self, model: str, temperature: float = 0.7,
                 max_tokens: int = 4096, **kwargs):
        super().__init__(model=model, temperature=temperature,
                         max_tokens=max_tokens, **kwargs)
        self._client = None

    def _get_client(self):
        """Lazily initialize the Anthropic async client. Raises on missing API key."""
        if self._client is not None:
            return self._client

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY environment variable is required for the "
                "Anthropic provider. Set it before calling any generate method."
            )

        from anthropic import AsyncAnthropic
        self._client = AsyncAnthropic(api_key=api_key)
        return self._client

    async def generate(self, prompt: str, **kwargs) -> LLMResponse:
        """Generate a text response from Anthropic."""
        client = self._get_client()

        system = kwargs.pop("system", None)
        messages = kwargs.pop("messages", None)
        if messages is None:
            messages = [{"role": "user", "content": prompt}]

        create_kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            **kwargs,
        }
        if system:
            create_kwargs["system"] = system

        response = await client.messages.create(**create_kwargs)

        # Extract text from content blocks
        text = ""
        for block in response.content:
            if hasattr(block, "text"):
                text += block.text

        return LLMResponse(
            text=text,
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            finish_reason=response.stop_reason or "end_turn",
            raw_response=response,
        )

    async def generate_json(self, prompt: str, schema: Optional[dict] = None,
                            **kwargs) -> dict:
        """Generate a JSON-structured response from Anthropic."""
        json_prompt = prompt
        if schema:
            json_prompt += (
                f"\n\nRespond with valid JSON matching this schema:\n"
                f"{json.dumps(schema, indent=2)}"
            )
        else:
            json_prompt += "\n\nRespond with valid JSON only. No markdown, no extra text."

        response = await self.generate(json_prompt, **kwargs)
        text = response.text.strip()

        # Strip markdown code fences if present
        if text.startswith("```"):
            lines = text.split("\n")
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        return json.loads(text)

    async def generate_stream(self, prompt: str,
                              **kwargs) -> AsyncIterator[str]:
        """Generate a streaming text response from Anthropic."""
        client = self._get_client()

        system = kwargs.pop("system", None)
        messages = kwargs.pop("messages", None)
        if messages is None:
            messages = [{"role": "user", "content": prompt}]

        create_kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            **kwargs,
        }
        if system:
            create_kwargs["system"] = system

        async with client.messages.stream(**create_kwargs) as stream:
            async for text in stream.text_stream:
                yield text
