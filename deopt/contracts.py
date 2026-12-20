"""Shared trace contract for the Kotlin Tact core: the JSON Schema of Trace and one real trace."""
from __future__ import annotations

import json
from pathlib import Path

from deopt.harness import Harness
from deopt.policy import MockPolicy
from deopt.schema import Drift, Mode, Outcome, Trace
from deopt.store import TraceStore

SAMPLE_TASK_ID = "T02"


def export_contracts(root: Path, *, headless: bool = True) -> dict[str, Path]:
    """Write `<root>/contracts/trace.schema.json` and `<root>/contracts/sample_trace.json`.

    The sample is the recorded SAMPLE_TASK_ID trace from `<root>/traces`. When that trace is
    missing it is produced by a real cold run with MockPolicy first."""
    root = Path(root)
    contracts_dir = root / "contracts"
    contracts_dir.mkdir(parents=True, exist_ok=True)
    store = TraceStore(root)
    trace = store.load(SAMPLE_TASK_ID)
    if trace is None:
        with Harness(root, headless=headless) as harness:
            result, _ = harness.execute(SAMPLE_TASK_ID, Mode.COLD, Drift.NONE, 0, MockPolicy(), record=True)
        if result.outcome is not Outcome.CORRECT:
            raise RuntimeError(f"cold {SAMPLE_TASK_ID} run was {result.outcome.value}; no sample trace written")
        trace = store.load(SAMPLE_TASK_ID)
        if trace is None:
            raise RuntimeError(f"cold {SAMPLE_TASK_ID} run did not record a trace")

    schema_path = contracts_dir / "trace.schema.json"
    schema_path.write_text(json.dumps(Trace.model_json_schema(), indent=2) + "\n", encoding="utf-8", newline="\n")
    sample_path = contracts_dir / "sample_trace.json"
    sample_path.write_text(trace.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    return {"schema": schema_path, "sample": sample_path}
