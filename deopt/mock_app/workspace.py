"""Per-run workspaces: each one is an independent SQLite database plus a drift setting."""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

from deopt.mock_app.db import seed_db
from deopt.schema import Drift


@dataclass(frozen=True)
class Workspace:
    ws_id: str
    db_path: Path
    drift: Drift
    seed: int


class WorkspaceRegistry:
    """Thread-safe registry of workspaces stored under `base_dir`."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self._lock = threading.Lock()
        self._workspaces: dict[str, Workspace] = {}

    def create(self, drift: Drift = Drift.NONE, seed: int = 0) -> Workspace:
        ws_id = uuid.uuid4().hex[:12]
        db_path = self.base_dir / f"{ws_id}.db"
        seed_db(db_path)
        workspace = Workspace(ws_id=ws_id, db_path=db_path, drift=drift, seed=seed)
        with self._lock:
            self._workspaces[ws_id] = workspace
        return workspace

    def get(self, ws_id: str) -> Workspace | None:
        with self._lock:
            return self._workspaces.get(ws_id)

    def set_drift(self, ws_id: str, drift: Drift) -> Workspace:
        with self._lock:
            current = self._workspaces.get(ws_id)
            if current is None:
                raise KeyError(ws_id)
            updated = replace(current, drift=drift)
            self._workspaces[ws_id] = updated
            return updated

    def remove(self, ws_id: str) -> None:
        with self._lock:
            workspace = self._workspaces.pop(ws_id, None)
        if workspace is not None and workspace.db_path.exists():
            workspace.db_path.unlink()
