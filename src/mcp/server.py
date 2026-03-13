from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class VisGenMCPServer:
    """MCP server exposing VisGen tools to external clients.

    Implements the *Model Context Protocol* (MCP) so that external agents and
    IDE integrations can discover and invoke the tools managed by
    ``ToolManager``.

    The server supports the ``stdio`` transport by default and can optionally
    be started over SSE for HTTP-based clients.
    """

    def __init__(self, tool_manager: Any) -> None:
        """
        Args:
            tool_manager: A ``ToolManager`` instance (from
                ``tools.tool_manager``) whose registered tools will be exposed
                via MCP.
        """
        self.tool_manager = tool_manager
        self._handlers: Dict[str, Any] = {}
        self._running = False
        self._register_handlers()

    # ------------------------------------------------------------------
    # Handler registration
    # ------------------------------------------------------------------

    def _register_handlers(self) -> None:
        """Register MCP request handlers for tool listing and invocation."""
        self._handlers["tools/list"] = self._handle_tools_list
        self._handlers["tools/call"] = self._handle_tools_call
        self._handlers["initialize"] = self._handle_initialize
        self._handlers["ping"] = self._handle_ping

    # ------------------------------------------------------------------
    # Tool introspection helpers
    # ------------------------------------------------------------------

    def _get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Convert internal ToolRegistry tools to MCP Tool format.

        Returns:
            A list of MCP-compatible tool definition dicts, each with
            ``name``, ``description``, and ``inputSchema`` keys.
        """
        definitions: List[Dict[str, Any]] = []
        registry = self.tool_manager.tool_registry

        for tool_name, tool_info in registry.tools.items():
            methods = tool_info.get("methods", [])
            for method in methods:
                definitions.append(
                    {
                        "name": f"{tool_name}.{method}",
                        "description": (
                            f"Execute the '{method}' action of the "
                            f"'{tool_name}' tool."
                        ),
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "parameters": {
                                    "type": "object",
                                    "description": (
                                        "Key-value parameters for the tool action."
                                    ),
                                }
                            },
                        },
                    }
                )

        return definitions

    # ------------------------------------------------------------------
    # MCP request handlers
    # ------------------------------------------------------------------

    async def _handle_initialize(self, params: Optional[dict] = None) -> dict:
        """Respond to the MCP ``initialize`` handshake."""
        return {
            "protocolVersion": "2024-11-05",
            "serverInfo": {
                "name": "visgen-tools",
                "version": "1.0.0",
            },
            "capabilities": {
                "tools": {"listChanged": False},
            },
        }

    async def _handle_ping(self, params: Optional[dict] = None) -> dict:
        return {}

    async def _handle_tools_list(self, params: Optional[dict] = None) -> dict:
        """Return all available tools in MCP format."""
        tools = self._get_tool_definitions()
        return {"tools": tools}

    async def _handle_tools_call(self, params: dict) -> dict:
        """Execute a tool and return the result.

        Expected *params* keys:
            - ``name``: ``"<tool>.<method>"``
            - ``arguments``: dict forwarded as action parameters
        """
        name: str = params.get("name", "")
        arguments: dict = params.get("arguments", {})

        if "." not in name:
            return {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"Invalid tool name '{name}'. "
                            "Expected format: '<tool>.<method>'."
                        ),
                    }
                ],
            }

        tool_name, method_name = name.split(".", 1)

        action_data = {
            "tool": tool_name,
            "action": method_name,
            "description": f"MCP call to {name}",
            "parameters": arguments.get("parameters", {}),
        }

        try:
            result = await self.tool_manager.execute_action(action_data)
            result_text = json.dumps(result, default=str)
            return {
                "content": [{"type": "text", "text": result_text}],
            }
        except Exception as exc:
            logger.error("MCP tool call failed for '%s': %s", name, exc)
            return {
                "isError": True,
                "content": [{"type": "text", "text": str(exc)}],
            }

    # ------------------------------------------------------------------
    # Message dispatch (JSON-RPC style)
    # ------------------------------------------------------------------

    async def _dispatch(self, message: dict) -> dict:
        """Route an incoming MCP JSON-RPC message to the correct handler."""
        method = message.get("method", "")
        params = message.get("params", {})
        msg_id = message.get("id")

        handler = self._handlers.get(method)
        if handler is None:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {
                    "code": -32601,
                    "message": f"Method not found: {method}",
                },
            }

        try:
            result = await handler(params)
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except Exception as exc:
            logger.error("Error handling MCP method '%s': %s", method, exc)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32603, "message": str(exc)},
            }

    # ------------------------------------------------------------------
    # Transport: stdio
    # ------------------------------------------------------------------

    async def _run_stdio(self) -> None:
        """Run the MCP server over *stdin* / *stdout* (newline-delimited JSON)."""
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_running_loop().connect_read_pipe(
            lambda: protocol, __import__("sys").stdin
        )

        w_transport, w_protocol = await asyncio.get_running_loop().connect_write_pipe(
            asyncio.streams.FlowControlMixin, __import__("sys").stdout
        )
        writer = asyncio.StreamWriter(
            w_transport, w_protocol, reader, asyncio.get_running_loop()
        )

        logger.info("VisGen MCP server started (stdio transport).")
        self._running = True

        while self._running:
            line = await reader.readline()
            if not line:
                break
            try:
                message = json.loads(line.decode())
            except json.JSONDecodeError:
                logger.warning("Received invalid JSON on stdin – ignoring.")
                continue

            response = await self._dispatch(message)
            writer.write((json.dumps(response) + "\n").encode())
            await writer.drain()

        logger.info("VisGen MCP server stopped.")

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    async def start(self, transport: str = "stdio") -> None:
        """Start the MCP server.

        Args:
            transport: Transport mechanism.  Currently only ``"stdio"`` is
                supported.
        """
        if transport == "stdio":
            await self._run_stdio()
        else:
            raise ValueError(
                f"Unsupported transport '{transport}'. Use 'stdio'."
            )

    def stop(self) -> None:
        """Signal the server to shut down gracefully."""
        self._running = False
