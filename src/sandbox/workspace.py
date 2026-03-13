from __future__ import annotations

import asyncio
import logging
import os
import shutil
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_DEFAULT_BASE_DIR = "/tmp/visgen-workspaces"


class WorkspaceManager:
    """Manage isolated workspaces for sandboxed execution.

    Each task gets its own directory under *base_dir*.  A small JSON metadata
    file (``_meta.json``) is written into each workspace so that
    ``list_workspaces`` can report creation time and originating task id.
    """

    def __init__(self, base_dir: str = _DEFAULT_BASE_DIR) -> None:
        self.base_dir = base_dir

    # -- helpers ------------------------------------------------------------

    @staticmethod
    def _run_sync(func: Any, *args: Any) -> Any:
        """Run a blocking IO function in the default executor."""
        loop = asyncio.get_running_loop()
        return loop.run_in_executor(None, func, *args)

    def _workspace_path(self, task_id: str) -> str:
        return os.path.join(self.base_dir, task_id)

    def _meta_path(self, task_id: str) -> str:
        return os.path.join(self._workspace_path(task_id), "_meta.json")

    # -- public API ---------------------------------------------------------

    async def create_workspace(self, task_id: str) -> str:
        """Create an isolated workspace directory for a task.

        Args:
            task_id: Unique identifier for the task.

        Returns:
            The absolute path of the newly-created workspace directory.

        Raises:
            FileExistsError: If the workspace already exists.
        """
        ws_path = self._workspace_path(task_id)

        if os.path.exists(ws_path):
            raise FileExistsError(
                f"Workspace for task '{task_id}' already exists at {ws_path}"
            )

        await self._run_sync(os.makedirs, ws_path)

        # Write lightweight metadata.
        import json

        meta = {
            "task_id": task_id,
            "created_at": time.time(),
        }
        meta_file = self._meta_path(task_id)

        def _write_meta() -> None:
            with open(meta_file, "w") as f:
                json.dump(meta, f)

        await self._run_sync(_write_meta)

        logger.info("Created workspace for task '%s' at %s", task_id, ws_path)
        return ws_path

    async def cleanup_workspace(self, task_id: str) -> None:
        """Remove workspace directory after task completion.

        Args:
            task_id: Unique identifier for the task whose workspace should be
                removed.
        """
        ws_path = self._workspace_path(task_id)

        if not os.path.exists(ws_path):
            logger.warning(
                "Workspace for task '%s' does not exist; nothing to clean up.",
                task_id,
            )
            return

        def _rmtree() -> None:
            shutil.rmtree(ws_path, ignore_errors=True)

        await self._run_sync(_rmtree)
        logger.info("Cleaned up workspace for task '%s'.", task_id)

    async def list_workspaces(self) -> List[Dict[str, Any]]:
        """List active workspaces with metadata.

        Returns:
            A list of dicts, each containing ``task_id``, ``path``, and
            ``created_at`` (epoch timestamp).
        """
        import json

        if not os.path.isdir(self.base_dir):
            return []

        workspaces: List[Dict[str, Any]] = []

        def _scan() -> List[Dict[str, Any]]:
            results: List[Dict[str, Any]] = []
            for entry in os.listdir(self.base_dir):
                ws_path = os.path.join(self.base_dir, entry)
                if not os.path.isdir(ws_path):
                    continue
                meta_file = os.path.join(ws_path, "_meta.json")
                meta: Dict[str, Any] = {"task_id": entry, "path": ws_path}
                if os.path.isfile(meta_file):
                    try:
                        with open(meta_file) as f:
                            stored = json.load(f)
                        meta.update(stored)
                    except (json.JSONDecodeError, OSError):
                        pass
                meta.setdefault("created_at", os.path.getctime(ws_path))
                results.append(meta)
            return results

        workspaces = await self._run_sync(_scan)
        return workspaces
