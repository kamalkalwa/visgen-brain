from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class MCPToolDiscovery:
    """Discover and load tools from external MCP servers.

    Communicates with a remote MCP server using newline-delimited JSON-RPC
    over a subprocess ``stdio`` transport.
    """

    def __init__(self) -> None:
        self._process: Optional[asyncio.subprocess.Process] = None
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._msg_id: int = 0
        self._connected: bool = False

    # ------------------------------------------------------------------
    # Low-level JSON-RPC helpers
    # ------------------------------------------------------------------

    def _next_id(self) -> int:
        self._msg_id += 1
        return self._msg_id

    async def _send(self, method: str, params: Optional[dict] = None) -> dict:
        """Send a JSON-RPC request and wait for the response."""
        if self._process is None or self._process.stdin is None:
            raise RuntimeError("Not connected to an MCP server.")

        msg_id = self._next_id()
        request = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "method": method,
        }
        if params is not None:
            request["params"] = params

        payload = (json.dumps(request) + "\n").encode()
        self._process.stdin.write(payload)
        await self._process.stdin.drain()

        # Read the response line.
        if self._process.stdout is None:
            raise RuntimeError("stdout is not available on the MCP process.")
        line = await self._process.stdout.readline()
        if not line:
            raise RuntimeError("MCP server closed the connection.")

        response = json.loads(line.decode())
        if "error" in response:
            err = response["error"]
            raise RuntimeError(
                f"MCP error {err.get('code', '?')}: {err.get('message', 'unknown')}"
            )
        return response.get("result", {})

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    async def connect(self, server_uri: str) -> None:
        """Establish a persistent connection to an MCP server.

        Args:
            server_uri: A command string to launch the MCP server process
                (e.g. ``"python -m my_mcp_server"``).  The subprocess is
                expected to speak newline-delimited JSON-RPC over stdio.
        """
        if self._connected:
            logger.warning("Already connected – disconnecting first.")
            await self.disconnect()

        parts = server_uri.split()
        self._process = await asyncio.create_subprocess_exec(
            *parts,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        # Perform the MCP initialize handshake.
        init_result = await self._send("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo": {"name": "visgen-mcp-client", "version": "1.0.0"},
            "capabilities": {},
        })
        logger.info(
            "Connected to MCP server '%s': %s",
            server_uri,
            init_result.get("serverInfo", {}),
        )
        self._connected = True

    async def disconnect(self, server_uri: str = "") -> None:
        """Close connection to the MCP server.

        Args:
            server_uri: Accepted for API compatibility but ignored (there is
                at most one connection per ``MCPToolDiscovery`` instance).
        """
        if self._process is not None:
            try:
                self._process.stdin.close()  # type: ignore[union-attr]
            except Exception:
                pass
            try:
                self._process.terminate()
                await asyncio.wait_for(self._process.wait(), timeout=5)
            except Exception:
                self._process.kill()
            self._process = None
        self._connected = False
        logger.info("Disconnected from MCP server.")

    # ------------------------------------------------------------------
    # Tool discovery & invocation
    # ------------------------------------------------------------------

    async def discover(self, server_uri: str = "") -> List[Dict[str, Any]]:
        """List available tools from the connected MCP server.

        If not yet connected *and* *server_uri* is provided, a connection will
        be established automatically.

        Returns:
            A list of MCP tool definition dicts.
        """
        if not self._connected and server_uri:
            await self.connect(server_uri)

        result = await self._send("tools/list")
        tools: List[Dict[str, Any]] = result.get("tools", [])
        logger.info("Discovered %d tools from MCP server.", len(tools))
        return tools

    async def call(
        self, server_uri: str, tool_name: str, args: dict
    ) -> Dict[str, Any]:
        """Execute a tool on the connected MCP server.

        Args:
            server_uri: Accepted for API compatibility; the already-connected
                server is used.
            tool_name: Name of the tool to invoke.
            args: Arguments forwarded to the tool.

        Returns:
            The ``result`` portion of the MCP response.
        """
        if not self._connected:
            if server_uri:
                await self.connect(server_uri)
            else:
                raise RuntimeError(
                    "Not connected to any MCP server.  Call connect() first."
                )

        result = await self._send(
            "tools/call",
            {"name": tool_name, "arguments": args},
        )
        return result


# --------------------------------------------------------------------------
# Registry
# --------------------------------------------------------------------------

class MCPRegistry:
    """Registry of connected MCP servers and their tools.

    Maintains a mapping from tool names to the server that provides them so
    that callers can invoke tools without knowing where they live.
    """

    def __init__(self) -> None:
        self.servers: Dict[str, MCPToolDiscovery] = {}
        self.tool_index: Dict[str, str] = {}  # tool_name -> server_name
        self._tool_defs: Dict[str, Dict[str, Any]] = {}  # tool_name -> definition

    async def register_server(self, name: str, uri: str) -> None:
        """Register and discover tools from an MCP server.

        Args:
            name: A human-friendly name for the server.
            uri: The command / URI used to launch the server process.
        """
        client = MCPToolDiscovery()
        await client.connect(uri)
        tools = await client.discover()

        self.servers[name] = client
        for tool_def in tools:
            tool_name = tool_def.get("name", "")
            if tool_name:
                self.tool_index[tool_name] = name
                self._tool_defs[tool_name] = tool_def

        logger.info(
            "Registered MCP server '%s' with %d tools.", name, len(tools)
        )

    async def unregister_server(self, name: str) -> None:
        """Disconnect and remove a server from the registry."""
        client = self.servers.pop(name, None)
        if client is None:
            return
        await client.disconnect()

        # Remove tools belonging to this server.
        to_remove = [t for t, s in self.tool_index.items() if s == name]
        for t in to_remove:
            del self.tool_index[t]
            self._tool_defs.pop(t, None)
        logger.info("Unregistered MCP server '%s'.", name)

    async def find_tool(self, tool_name: str) -> Tuple[str, str]:
        """Find which server provides a given tool.

        Args:
            tool_name: The MCP tool name to look up.

        Returns:
            A ``(server_name, server_uri)`` tuple.

        Raises:
            KeyError: If the tool is not known.
        """
        server_name = self.tool_index.get(tool_name)
        if server_name is None:
            raise KeyError(f"Tool '{tool_name}' not found in any registered server.")
        return server_name, server_name  # URI stored as name for simplicity

    async def call_tool(self, tool_name: str, args: dict) -> Any:
        """Route a tool call to the correct MCP server.

        Args:
            tool_name: The MCP tool name.
            args: Arguments to pass to the tool.

        Returns:
            The result from the MCP server.
        """
        server_name = self.tool_index.get(tool_name)
        if server_name is None:
            raise KeyError(f"Tool '{tool_name}' not found in any registered server.")

        client = self.servers[server_name]
        return await client.call(server_name, tool_name, args)

    def list_all_tools(self) -> List[Dict[str, Any]]:
        """Return all known tool definitions across every server."""
        return list(self._tool_defs.values())

    async def close_all(self) -> None:
        """Disconnect from every registered server."""
        for name in list(self.servers):
            await self.unregister_server(name)
