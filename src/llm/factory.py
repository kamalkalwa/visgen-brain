"""LLM factory — single entry point for getting the right model for the job."""
import os
from enum import Enum
from typing import Optional
from pathlib import Path

from src.llm.base import BaseLLM


class LLMPurpose(Enum):
    """What the LLM will be used for. Enables cost-optimized routing."""
    PLANNING = "planning"
    TOOL_SELECTION = "tool_select"
    CODE_GENERATION = "code_gen"
    SUMMARIZATION = "summarize"
    EVALUATION = "evaluate"
    EXTRACTION = "extract"
    REASONING = "reasoning"
    DEFAULT = "default"


# Default routing — overridden by config/llm_routing.yaml
_DEFAULT_ROUTING = {
    LLMPurpose.PLANNING: "gemini-2.0-flash",
    LLMPurpose.TOOL_SELECTION: "gemini-2.0-flash",
    LLMPurpose.CODE_GENERATION: "gemini-2.0-flash",
    LLMPurpose.SUMMARIZATION: "gemini-2.0-flash",
    LLMPurpose.EVALUATION: "gemini-2.0-flash",
    LLMPurpose.EXTRACTION: "gemini-2.0-flash",
    LLMPurpose.REASONING: "gemini-2.0-flash",
    LLMPurpose.DEFAULT: "gemini-2.0-flash",
}

_DEFAULT_TEMPERATURES = {
    LLMPurpose.PLANNING: 0.3,
    LLMPurpose.TOOL_SELECTION: 0.0,
    LLMPurpose.CODE_GENERATION: 0.2,
    LLMPurpose.SUMMARIZATION: 0.3,
    LLMPurpose.EVALUATION: 0.1,
    LLMPurpose.EXTRACTION: 0.0,
    LLMPurpose.REASONING: 0.5,
    LLMPurpose.DEFAULT: 0.7,
}

_config_cache: Optional[dict] = None


def _load_config() -> dict:
    """Load routing config from YAML file, with fallback to defaults."""
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    config_path = Path(__file__).parent.parent.parent / "config" / "llm_routing.yaml"
    if config_path.exists():
        try:
            import yaml
            with open(config_path) as f:
                raw = yaml.safe_load(f)
            routing = {}
            for key, model in raw.get("routing", {}).items():
                try:
                    purpose = LLMPurpose(key)
                    routing[purpose] = model
                except ValueError:
                    pass
            _config_cache = {
                "routing": {**_DEFAULT_ROUTING, **routing},
                "fallback": raw.get("fallback", "gemini-2.0-flash"),
                "temperatures": _DEFAULT_TEMPERATURES,
            }
        except Exception:
            _config_cache = {
                "routing": _DEFAULT_ROUTING,
                "fallback": "gemini-2.0-flash",
                "temperatures": _DEFAULT_TEMPERATURES,
            }
    else:
        _config_cache = {
            "routing": _DEFAULT_ROUTING,
            "fallback": "gemini-2.0-flash",
            "temperatures": _DEFAULT_TEMPERATURES,
        }

    return _config_cache


def _detect_provider(model_id: str) -> str:
    """Detect which provider a model belongs to based on its ID."""
    model_lower = model_id.lower()
    if "gemini" in model_lower or "palm" in model_lower:
        return "gemini"
    elif "gpt" in model_lower or "o1" in model_lower or "o3" in model_lower:
        return "openai"
    elif "claude" in model_lower:
        return "anthropic"
    else:
        return "gemini"  # Default fallback


def get_llm(purpose: LLMPurpose = LLMPurpose.DEFAULT, **kwargs) -> BaseLLM:
    """Get the right LLM for the job based on purpose and config.

    Usage:
        llm = get_llm(LLMPurpose.PLANNING)
        response = await llm.generate("Create a plan for...")

        llm = get_llm(LLMPurpose.EXTRACTION)
        data = await llm.generate_json("Extract entities from...")
    """
    config = _load_config()
    model_id = config["routing"].get(purpose, config["fallback"])
    temperature = kwargs.pop("temperature", config["temperatures"].get(purpose, 0.7))
    max_tokens = kwargs.pop("max_tokens", 4096)
    provider = _detect_provider(model_id)

    if provider == "gemini":
        from src.llm.providers.gemini import GeminiLLM
        return GeminiLLM(model=model_id, temperature=temperature,
                         max_tokens=max_tokens, **kwargs)
    elif provider == "openai":
        from src.llm.providers.openai_provider import OpenAILLM
        return OpenAILLM(model=model_id, temperature=temperature,
                         max_tokens=max_tokens, **kwargs)
    elif provider == "anthropic":
        from src.llm.providers.anthropic_provider import AnthropicLLM
        return AnthropicLLM(model=model_id, temperature=temperature,
                            max_tokens=max_tokens, **kwargs)
    else:
        raise ValueError(f"Unknown provider for model: {model_id}")


def reset_config():
    """Clear cached config. Useful for testing."""
    global _config_cache
    _config_cache = None
