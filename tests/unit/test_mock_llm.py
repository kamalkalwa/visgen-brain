"""Tests for the MockLLM test utility."""

import json
import pytest
from src.llm.base import BaseLLM, LLMResponse, LLMPurpose, get_llm, register_llm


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

    def test_has_model_name(self, mock_llm):
        assert mock_llm.model_name == "mock"

    def test_accepts_purpose(self):
        from tests.conftest import MockLLM
        llm = MockLLM(purpose=LLMPurpose.PLANNING)
        assert llm.purpose == LLMPurpose.PLANNING


class TestLLMResponseDataclass:
    """Test LLMResponse dataclass."""

    def test_total_tokens(self):
        resp = LLMResponse(text="test", model="m", input_tokens=100, output_tokens=50)
        assert resp.total_tokens == 150

    def test_default_metadata(self):
        resp = LLMResponse(text="test", model="m")
        assert resp.metadata == {}

    def test_default_token_counts(self):
        resp = LLMResponse(text="test", model="m")
        assert resp.input_tokens == 0
        assert resp.output_tokens == 0
        assert resp.total_tokens == 0


class TestLLMPurpose:
    """Test LLMPurpose enum."""

    def test_has_expected_values(self):
        assert LLMPurpose.PLANNING.value == "planning"
        assert LLMPurpose.REASONING.value == "reasoning"
        assert LLMPurpose.EXECUTION.value == "execution"
        assert LLMPurpose.EVALUATION.value == "evaluation"
        assert LLMPurpose.SUMMARIZATION.value == "summarization"


class TestGetLLMFactory:
    """Test get_llm factory function."""

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            get_llm("nonexistent_provider")

    def test_register_and_get(self):
        from tests.conftest import MockLLM
        register_llm("test_mock", MockLLM)
        llm = get_llm("test_mock")
        assert isinstance(llm, MockLLM)
