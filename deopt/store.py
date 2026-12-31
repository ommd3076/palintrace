"""File-backed stores: traces at root/traces/<task_id>.json and run audit logs at
root/runs/<run_id>.json. Directories are created lazily on first write."""
from __future__ import annotations

import json
from pathlib import Path

from deopt.schema import RunEvent, RunResult, Trace

_RUN_KEY_RESULT = "result"
_RUN_KEY_EVENTS = "events"


class TraceStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    @property
    def traces_dir(self) -> Path:
        return self.root / "traces"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    def _safe_json_path(self, directory: Path, identifier: str, label: str) -> Path:
        if not identifier or "/" in identifier or "\\" in identifier or ".." in identifier or "\x00" in identifier:
            raise ValueError(f"invalid {label}: {identifier!r}")
        base = directory.resolve()
        candidate = (base / f"{identifier}.json").resolve()
        if candidate.parent != base:
            raise ValueError(f"invalid {label}: {identifier!r}")
        return candidate

    def _trace_path(self, task_id: str) -> Path:
        return self._safe_json_path(self.traces_dir, task_id, "task_id")

    def _run_path(self, run_id: str) -> Path:
        return self._safe_json_path(self.runs_dir, run_id, "run_id")

    def save(self, trace: Trace) -> Path:
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        path = self._trace_path(trace.task_id)
        payload = trace.model_dump(mode="json")
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return path

    def load(self, task_id: str) -> Trace | None:
        path = self._trace_path(task_id)
        if not path.is_file():
            return None
        return Trace.model_validate_json(path.read_text(encoding="utf-8"))

    def list(self) -> list[Trace]:
        if not self.traces_dir.is_dir():
            return []
        traces: list[Trace] = []
        for path in sorted(self.traces_dir.glob("*.json")):
            traces.append(Trace.model_validate_json(path.read_text(encoding="utf-8")))
        return traces

    def delete(self, task_id: str) -> bool:
        path = self._trace_path(task_id)
        if not path.is_file():
            return False
        path.unlink()
        return True

    def save_run(self, result: RunResult, events: list[RunEvent]) -> Path:
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        path = self._run_path(result.run_id)
        payload = {
            _RUN_KEY_RESULT: result.model_dump(mode="json"),
            _RUN_KEY_EVENTS: [event.model_dump(mode="json") for event in events],
        }
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return path

    def load_run(self, run_id: str) -> tuple[RunResult, list[RunEvent]] | None:
        path = self._run_path(run_id)
        if not path.is_file():
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
        result = RunResult.model_validate(raw[_RUN_KEY_RESULT])
        events = [RunEvent.model_validate(item) for item in raw[_RUN_KEY_EVENTS]]
        return result, events

    def list_runs(self) -> list[RunResult]:
        if not self.runs_dir.is_dir():
            return []
        results: list[RunResult] = []
        for path in sorted(self.runs_dir.glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            results.append(RunResult.model_validate(raw[_RUN_KEY_RESULT]))
        return results
