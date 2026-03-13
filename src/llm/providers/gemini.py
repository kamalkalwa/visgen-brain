"""Google Gemini LLM provider."""
import json
import os
from typing import Any, AsyncIterator, Optional

from src.llm.base import BaseLLM, LLMResponse


class GeminiLLM(BaseLLM):
    """Google Gemini provider using the google.generativeai SDK."""

    def __init__(self, model: str, temperature: float = 0.7,
                 max_tokens: int = 4096, **kwargs):
        super().__init__(model=model, temperature=temperature,
                         max_tokens=max_tokens, **kwargs)
        self._client = None

    def _get_client(self):
        """Lazily initialize the Gemini client. Raises on missing API key."""
        if self._client is not None:
            return self._client

        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GOOGLE_API_KEY environment variable is required for the "
                "Gemini provider. Set it before calling any generate method."
            )

        import google.generativeai as genai
        genai.configure(api_key=api_key)
        self._client = genai.GenerativeModel(
            model_name=self.model,
            generation_config=genai.types.GenerationConfig(
                temperature=self.temperature,
                max_output_tokens=self.max_tokens,
            ),
        )
        return self._client

    async def generate(self, prompt: str, **kwargs) -> LLMResponse:
        """Generate a text response from Gemini."""
        client = self._get_client()
        response = await client.generate_content_async(prompt, **kwargs)

        # Extract token counts from usage metadata
        usage = response.usage_metadata
        input_tokens = getattr(usage, "prompt_token_count", 0) or 0
        output_tokens = getattr(usage, "candidates_token_count", 0) or 0

        # Determine finish reason
        candidate = response.candidates[0] if response.candidates else None
        finish_reason = "stop"
        if candidate and hasattr(candidate, "finish_reason"):
            finish_reason = str(candidate.finish_reason.name).lower()

        return LLMResponse(
            text=response.text,
            model=self.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            finish_reason=finish_reason,
            raw_response=response,
        )

    async def generate_json(self, prompt: str, schema: Optional[dict] = None,
                            **kwargs) -> dict:
        """Generate a JSON-structured response from Gemini."""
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
            # Remove first line (```json or ```) and last line (```)
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        return json.loads(text)

    async def generate_stream(self, prompt: str,
                              **kwargs) -> AsyncIterator[str]:
        """Generate a streaming text response from Gemini."""
        client = self._get_client()
        response = await client.generate_content_async(
            prompt, stream=True, **kwargs
        )

        async for chunk in response:
            if chunk.text:
                yield chunk.text
