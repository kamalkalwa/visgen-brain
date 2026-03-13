"""OpenAI LLM provider."""
import json
import os
from typing import Any, AsyncIterator, Optional

from src.llm.base import BaseLLM, LLMResponse


class OpenAILLM(BaseLLM):
    """OpenAI provider using the openai SDK (AsyncOpenAI)."""

    def __init__(self, model: str, temperature: float = 0.7,
                 max_tokens: int = 4096, **kwargs):
        super().__init__(model=model, temperature=temperature,
                         max_tokens=max_tokens, **kwargs)
        self._client = None

    def _get_client(self):
        """Lazily initialize the OpenAI async client. Raises on missing API key."""
        if self._client is not None:
            return self._client

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "OPENAI_API_KEY environment variable is required for the "
                "OpenAI provider. Set it before calling any generate method."
            )

        from openai import AsyncOpenAI
        self._client = AsyncOpenAI(api_key=api_key)
        return self._client

    async def generate(self, prompt: str, **kwargs) -> LLMResponse:
        """Generate a text response from OpenAI."""
        client = self._get_client()

        messages = kwargs.pop("messages", None)
        if messages is None:
            messages = [{"role": "user", "content": prompt}]

        response = await client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            **kwargs,
        )

        choice = response.choices[0]
        usage = response.usage

        return LLMResponse(
            text=choice.message.content or "",
            model=response.model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            finish_reason=choice.finish_reason or "stop",
            raw_response=response,
        )

    async def generate_json(self, prompt: str, schema: Optional[dict] = None,
                            **kwargs) -> dict:
        """Generate a JSON-structured response from OpenAI."""
        json_prompt = prompt
        if schema:
            json_prompt += (
                f"\n\nRespond with valid JSON matching this schema:\n"
                f"{json.dumps(schema, indent=2)}"
            )
        else:
            json_prompt += "\n\nRespond with valid JSON only. No markdown, no extra text."

        # Use JSON response format if supported
        kwargs.setdefault("response_format", {"type": "json_object"})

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
        """Generate a streaming text response from OpenAI."""
        client = self._get_client()

        messages = kwargs.pop("messages", None)
        if messages is None:
            messages = [{"role": "user", "content": prompt}]

        stream = await client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stream=True,
            **kwargs,
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and delta.content:
                yield delta.content
