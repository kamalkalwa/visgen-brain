from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, Optional

from pydantic import BaseModel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Network allowlist per tool
# ---------------------------------------------------------------------------
TOOL_NETWORK_POLICY: Dict[str, bool] = {
    "browser_navigate": True,
    "web_search": True,
    "file_read": False,
    "file_write": False,
    "code_execute": False,
}


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
class SandboxConfig(BaseModel):
    """Resource-limit and isolation settings for a sandbox container."""

    mem_limit: str = "512m"
    cpu_quota: int = 50000
    cpu_period: int = 100000
    network_enabled: bool = False
    read_only: bool = True
    timeout: int = 120
    image: str = "visgen-tool-sandbox:latest"


# ---------------------------------------------------------------------------
# Executor
# ---------------------------------------------------------------------------
class SandboxedToolExecutor:
    """Execute tools inside Docker containers for isolation."""

    def __init__(self, config: Optional[SandboxConfig] = None) -> None:
        self.config = config or SandboxConfig()
        self._docker_client: Any = None

    # -- Docker client (lazy) -----------------------------------------------

    async def _get_client(self) -> Any:
        """Lazy Docker client initialisation using *aiodocker*."""
        if self._docker_client is None:
            try:
                import aiodocker
            except ImportError as exc:
                raise RuntimeError(
                    "aiodocker is required for sandboxed execution. "
                    "Install it with: pip install aiodocker"
                ) from exc
            self._docker_client = aiodocker.Docker()
        return self._docker_client

    # -- Container configuration helpers ------------------------------------

    def _build_container_config(
        self,
        tool_name: str,
        params: dict,
        network_override: Optional[bool] = None,
        workspace_dir: Optional[str] = None,
    ) -> dict:
        """Build the *aiodocker*-compatible container creation payload."""

        network_enabled = (
            network_override
            if network_override is not None
            else TOOL_NETWORK_POLICY.get(tool_name, self.config.network_enabled)
        )

        # Serialise the invocation as JSON so the entrypoint can consume it.
        payload = json.dumps({"tool": tool_name, "params": params})

        host_config: Dict[str, Any] = {
            "Memory": self._parse_mem_limit(self.config.mem_limit),
            "CpuQuota": self.config.cpu_quota,
            "CpuPeriod": self.config.cpu_period,
            "ReadonlyRootfs": self.config.read_only,
            "NetworkMode": "bridge" if network_enabled else "none",
        }

        binds: list[str] = []
        if workspace_dir:
            binds.append(f"{workspace_dir}:/workspace:ro")
        if binds:
            host_config["Binds"] = binds

        container_config: Dict[str, Any] = {
            "Image": self.config.image,
            "Cmd": ["tools.executor", "--payload", payload],
            "HostConfig": host_config,
            "User": "sandboxuser",
            "WorkingDir": "/app",
            "AttachStdout": True,
            "AttachStderr": True,
        }

        return container_config

    @staticmethod
    def _parse_mem_limit(mem_limit: str) -> int:
        """Convert a human-readable memory string (e.g. ``512m``) to bytes."""
        mem_limit = mem_limit.strip().lower()
        multipliers = {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3}
        if mem_limit[-1] in multipliers:
            return int(mem_limit[:-1]) * multipliers[mem_limit[-1]]
        return int(mem_limit)

    # -- Execution ----------------------------------------------------------

    async def execute(
        self,
        tool_name: str,
        params: dict,
        network_override: Optional[bool] = None,
        workspace_dir: Optional[str] = None,
    ) -> dict:
        """Execute a tool in a sandboxed container.

        Args:
            tool_name: Name of the tool to execute.
            params: Tool parameters forwarded to the container.
            network_override: Override network setting (e.g. browser needs network).
            workspace_dir: Optional workspace directory to mount read-only.

        Returns:
            dict with ``output``, ``exit_code``, and ``error`` keys.
        """
        client = await self._get_client()
        container = None

        try:
            config = self._build_container_config(
                tool_name, params, network_override, workspace_dir
            )
            container = await client.containers.create_or_replace(
                name=None, config=config
            )
            await container.start()

            # Wait for the container to finish, respecting the timeout.
            try:
                exit_info = await asyncio.wait_for(
                    container.wait(), timeout=self.config.timeout
                )
            except asyncio.TimeoutError:
                logger.warning(
                    "Container for tool '%s' timed out after %ds – killing.",
                    tool_name,
                    self.config.timeout,
                )
                await container.kill()
                return {
                    "output": "",
                    "exit_code": -1,
                    "error": f"Execution timed out after {self.config.timeout}s",
                }

            exit_code: int = exit_info.get("StatusCode", -1)

            # Collect logs (stdout + stderr).
            stdout_log = await container.log(stdout=True)
            stderr_log = await container.log(stderr=True)
            stdout_text = "".join(stdout_log)
            stderr_text = "".join(stderr_log)

            return {
                "output": stdout_text,
                "exit_code": exit_code,
                "error": stderr_text if exit_code != 0 else "",
            }

        except Exception as exc:
            logger.error("Sandbox execution failed for tool '%s': %s", tool_name, exc)
            return {
                "output": "",
                "exit_code": -1,
                "error": str(exc),
            }

        finally:
            if container is not None:
                try:
                    await container.delete(force=True)
                except Exception as cleanup_exc:
                    logger.debug(
                        "Failed to clean up container: %s", cleanup_exc
                    )

    # -- Lifecycle ----------------------------------------------------------

    async def cleanup(self) -> None:
        """Close the Docker client connection."""
        if self._docker_client is not None:
            await self._docker_client.close()
            self._docker_client = None

    async def __aenter__(self) -> SandboxedToolExecutor:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.cleanup()
