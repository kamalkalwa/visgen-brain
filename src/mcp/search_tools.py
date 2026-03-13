from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from src.mcp.client import MCPRegistry

logger = logging.getLogger(__name__)


class ToolSearch:
    """Meta-tool for dynamic tool loading to prevent context bloat.

    Combines tools from both the local ``ToolManager`` registry and remote MCP
    servers, and provides keyword-based search so that an LLM can request only
    the tools it actually needs for a given task.
    """

    def __init__(
        self,
        mcp_registry: MCPRegistry,
        local_tools: List[Dict[str, Any]],
    ) -> None:
        """
        Args:
            mcp_registry: An ``MCPRegistry`` instance with zero or more
                connected MCP servers.
            local_tools: A list of local tool definition dicts.  Each dict
                should have at least ``name`` and ``description`` keys.
        """
        self.mcp_registry = mcp_registry
        self.local_tools = local_tools

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Lowercase and split text into word tokens."""
        return re.findall(r"[a-z0-9]+", text.lower())

    @classmethod
    def _score(cls, query_tokens: List[str], tool: Dict[str, Any]) -> float:
        """Score a tool against query tokens using keyword overlap."""
        name = tool.get("name", "")
        description = tool.get("description", "")
        tool_tokens = set(cls._tokenize(f"{name} {description}"))

        if not query_tokens:
            return 0.0

        # Count how many query tokens appear in the tool's text.
        matches = sum(1 for qt in query_tokens if qt in tool_tokens)

        # Bonus for exact name substring match.
        name_lower = name.lower()
        query_joined = " ".join(query_tokens)
        name_bonus = 0.5 if query_joined in name_lower else 0.0

        return (matches / len(query_tokens)) + name_bonus

    def _all_tools(self) -> List[Dict[str, Any]]:
        """Merge local and MCP tools into a single list."""
        combined: List[Dict[str, Any]] = []

        # Local tools
        for tool in self.local_tools:
            entry = dict(tool)
            entry.setdefault("source", "local")
            combined.append(entry)

        # MCP tools
        for tool_def in self.mcp_registry.list_all_tools():
            server_name = self.mcp_registry.tool_index.get(
                tool_def.get("name", ""), "unknown"
            )
            entry = dict(tool_def)
            entry["source"] = f"mcp:{server_name}"
            combined.append(entry)

        return combined

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def search(
        self, query: str, top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """Search available tools by description similarity.

        Args:
            query: A natural-language search query.
            top_k: Maximum number of results to return.

        Returns:
            A list of tool definition dicts (with an extra ``score`` key),
            sorted by relevance descending.
        """
        query_tokens = self._tokenize(query)
        all_tools = self._all_tools()

        scored: List[Dict[str, Any]] = []
        for tool in all_tools:
            score = self._score(query_tokens, tool)
            if score > 0:
                entry = dict(tool)
                entry["score"] = round(score, 4)
                scored.append(entry)

        scored.sort(key=lambda t: t["score"], reverse=True)
        results = scored[:top_k]

        logger.debug(
            "Tool search for '%s' returned %d results.", query, len(results)
        )
        return results

    def get_tool_summary(self) -> str:
        """Get a concise summary of all available tool categories.

        Returns:
            A human-readable string listing tool categories and counts,
            suitable for inclusion in an LLM system prompt.
        """
        all_tools = self._all_tools()

        # Group by source / category.
        categories: Dict[str, List[str]] = {}
        for tool in all_tools:
            source = tool.get("source", "local")
            name = tool.get("name", "unknown")
            # Derive category from the tool name prefix (before the dot).
            category = name.split(".")[0] if "." in name else source
            categories.setdefault(category, []).append(name)

        lines: List[str] = [
            f"Available tool categories ({len(all_tools)} tools total):"
        ]
        for category, tool_names in sorted(categories.items()):
            lines.append(
                f"  - {category}: {len(tool_names)} tool(s) "
                f"({', '.join(tool_names[:3])}"
                f"{'...' if len(tool_names) > 3 else ''})"
            )

        lines.append(
            "\nUse the search() method to find specific tools by keyword."
        )
        return "\n".join(lines)
