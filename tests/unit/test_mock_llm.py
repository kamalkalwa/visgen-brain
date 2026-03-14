"""Tests for the MockLLM test utility."""

import json
import pytest
from src.llm.base import BaseLLM, LLMResponse
from src.llm.factory import LLMPurpose, get_llm


class TestMockLLMGenerate:
    """Test MockLLM generate method."""

    @pytest.mark.asyncio
    async def test_returns_configured_responses(self, mock_llm):
        resp1 = await mock_llm.generate("first prompt")
        assert resp1.text == "response 1"

        resp2 = await mock_llm.generate("second prompt")
        assert resp2.text == "response 2"

    @pytest.mark.asyncio
    async def test_response_is_llm_response_instance(self, mock_llm):
        response = await mock_llm.generate("test")
        assert isinstance(response, LLMResponse)
        assert response.model == "mock"

    @pytest.mark.asyncio
    async def test_tracks_token_counts(self, mock_llm):
        response = await mock_llm.generate("test")
        assert response.input_tokens == 10
        assert response.output_tokens == 20
        assert response.total_tokens == 30

    @pytest.mark.asyncio
    async def test_includes_finish_reason(self, mock_llm):
        response = await mock_llm.generate("test")
        assert response.finish_reason == "stop"

    @pytest.mark.asyncio
    async def test_records_calls(self, mock_llm):
        await mock_llm.generate("prompt 1", temperature=0.5)
        await mock_llm.generate("prompt 2", max_tokens=100)

        assert len(mock_llm.calls) == 2
        assert mock_llm.calls[0]["prompt"] == "prompt 1"
        assert mock_llm.calls[0]["temperature"] == 0.5
        assert mock_llm.calls[1]["prompt"] == "prompt 2"
        assert mock_llm.calls[1]["max_tokens"] == 100

    @pytest.mark.asyncio
    async def test_default_response_when_exhausted(self, mock_llm):
        # Exhaust configured responses
        await mock_llm.generate("1")
        await mock_llm.generate("2")
        await mock_llm.generate("3")

        # Should return default
        resp = await mock_llm.generate("4")
        assert resp.text == "default mock response"


class TestMockLLMGenerateJSON:
    """Test MockLLM generate_json method."""

    @pytest.mark.asyncio
    async def test_returns_parsed_json(self, mock_llm_json):
        result = await mock_llm_json.generate_json("give me json")
        assert isinstance(result, dict)
        assert result["result"] == "success"
        assert result["data"] == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_tracks_calls_for_json(self, mock_llm_json):
        await mock_llm_json.generate_json("json please")
        assert len(mock_llm_json.calls) == 1

    @pytest.mark.asyncio
    async def test_invalid_json_raises(self):
        from tests.conftest import MockLLM
        llm = MockLLM(responses=["not valid json"])
        with pytest.raises(json.JSONDecodeError):
            await llm.generate_json("give me json")


class TestMockLLMIsBaseLLM:
    """Test that MockLLM is a proper BaseLLM subclass."""

    def test_is_subclass_of_base_llm(self, mock_llm):
        assert isinstance(mock_llm, BaseLLM)

    def test_has_model(self, mock_llm):
        assert mock_llm.model == "mock"


class TestLLMResponseDataclass:
    """Test LLMResponse dataclass."""

    def test_total_tokens(self):
        resp = LLMResponse(text="test", model="m", input_tokens=100, output_tokens=50, finish_reason="stop")
        assert resp.total_tokens == 150

    def test_finish_reason(self):
        resp = LLMResponse(text="test", model="m", input_tokens=0, output_tokens=0, finish_reason="stop")
        assert resp.finish_reason == "stop"

    def test_raw_response_default_none(self):
        resp = LLMResponse(text="test", model="m", input_tokens=0, output_tokens=0, finish_reason="stop")
        assert resp.raw_response is None


class TestLLMPurpose:
    """Test LLMPurpose enum."""

    def test_has_expected_values(self):
        assert LLMPurpose.PLANNING.value == "planning"
        assert LLMPurpose.REASONING.value == "reasoning"
        assert LLMPurpose.EVALUATION.value == "evaluate"
        assert LLMPurpose.SUMMARIZATION.value == "summarize"
        assert LLMPurpose.DEFAULT.value == "default"
