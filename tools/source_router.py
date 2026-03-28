"""SourceRouter: routes search queries to the best available source with per-source circuit breakers."""

from src.resilience.circuit_breaker import CircuitBreaker, CircuitOpenError
from utils.logger import logger

SOURCES = ("ddg_api", "browser")


class SourceRouter:
    """Wraps multiple search sources with per-source circuit breakers and routes queries."""

    def __init__(self):
        self.breakers = {
            "ddg_api": CircuitBreaker("ddg_api", failure_threshold=3, reset_timeout=30),
            "browser": CircuitBreaker("browser", failure_threshold=2, reset_timeout=120),
        }

    async def route(self, query: str, strategy: str) -> dict:
        result = {"source": None, "results": None, "fallback_used": False}

        if strategy == "api_search":
            try:
                api_results = await self.try_source("ddg_api", query)
                result["source"] = "ddg_api"
                result["results"] = api_results
            except (CircuitOpenError, Exception) as e:
                logger.warning(f"ddg_api failed ({e}), falling back to browser")
                result["fallback_used"] = True
                try:
                    browser_results = await self.try_source("browser", query)
                    result["source"] = "browser"
                    result["results"] = browser_results
                except (CircuitOpenError, Exception) as e:
                    logger.error(f"browser fallback also failed: {e}")
                    result["source"] = "browser"

        elif strategy in ("direct_nav", "browser_search"):
            try:
                browser_results = await self.try_source("browser", query)
                result["source"] = "browser"
                result["results"] = browser_results
            except (CircuitOpenError, Exception) as e:
                logger.error(f"browser source failed: {e}")
                result["source"] = "browser"

        return result

    async def try_source(self, source: str, query: str):
        if source == "ddg_api":
            from tools.web_browser import try_api_search
            return await self.breakers["ddg_api"].call(try_api_search, query)
        elif source == "browser":
            return None
        raise ValueError(f"Unknown source: {source}")

    def get_health(self) -> dict:
        return {name: breaker.get_stats() for name, breaker in self.breakers.items()}

    def reset(self, source: str = None):
        if source:
            self.breakers[source].reset()
        else:
            for breaker in self.breakers.values():
                breaker.reset()


source_router = SourceRouter()
