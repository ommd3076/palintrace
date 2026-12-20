"""Benchmark harness: starts the mock app, creates an isolated workspace per run, drives the
runner, labels the result with the ground-truth verifier and persists traces and run logs."""
from __future__ import annotations

import uuid
import threading
from pathlib import Path
from types import TracebackType
from typing import Callable

from deopt.driver import BrowserSession
from deopt.interfaces import Policy
from deopt.mock_app.server import start_in_thread
from deopt.mock_app.workspace import WorkspaceRegistry
from deopt.runner import ApprovalHandler, RunOutcome, Runner
from deopt.schema import Drift, Mode, Outcome, RunEvent, RunResult, Trace, utc_now_iso
from deopt.store import TraceStore
from deopt.tasks import get_task
from deopt.verifier import SqliteVerifier

WORKSPACE_COOKIE = "deopt_ws"


class Harness:
    def __init__(self, root: Path, *, headless: bool = True) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.headless = headless
        self.registry = WorkspaceRegistry(self.root / "workspaces")
        self.store = TraceStore(self.root)
        self.base_url, self._stop_server = start_in_thread(self.registry)

    def execute(
        self,
        task_id: str,
        mode: Mode,
        drift: Drift,
        seed: int,
        policy: Policy,
        *,
        record: bool = True,
        trace_store: TraceStore | None = None,
        session: BrowserSession | None = None,
        approval_handler: ApprovalHandler | None = None,
        on_event: Callable[[RunEvent], None] | None = None,
        cancel: threading.Event | None = None,
        run_id: str | None = None,
        keep_db: bool = False,
    ) -> tuple[RunResult, RunOutcome]:
        task = get_task(task_id)
        store = trace_store if trace_store is not None else self.store
        run_id = run_id or uuid.uuid4().hex[:12]
        started_at = utc_now_iso()
        workspace = self.registry.create(drift=drift, seed=seed)

        trace: Trace | None = None
        if mode is not Mode.COLD:
            trace = store.load(task_id)

        owned_session = session is None
        active = session if session is not None else BrowserSession(headless=self.headless)
        active.start()
        driver = active.new_driver(self.base_url, cookies={WORKSPACE_COOKIE: workspace.ws_id})
        try:
            runner = Runner(
                driver,
                policy,
                approval_handler=approval_handler,
                on_event=on_event,
                cancel=cancel,
                run_id=run_id,
            )
            outcome = runner.run(task, mode, trace, app=self.base_url)
        finally:
            driver.close()
            if owned_session:
                active.close()

        verdict = SqliteVerifier().label(task_id, str(workspace.db_path), outcome.final_state)
        if record and mode is Mode.COLD and verdict is Outcome.CORRECT and outcome.recorded is not None:
            store.save(Trace(task_id=task_id, app=self.base_url, steps=outcome.recorded.steps))

        result = RunResult(
            run_id=run_id,
            task_id=task_id,
            mode=mode,
            drift=drift,
            seed=seed,
            policy=policy.name,
            outcome=verdict,
            final_state=outcome.final_state,
            steps=outcome.steps,
            replayed_steps=outcome.replayed_steps,
            model_calls=outcome.model_calls,
            tokens=outcome.tokens,
            seconds=round(outcome.seconds, 3),
            deopt_at=outcome.deopt_at,
            error=outcome.error,
            started_at=started_at,
            ended_at=utc_now_iso(),
        )
        if record:
            store.save_run(result, outcome.events)
        if not keep_db:
            self.registry.remove(workspace.ws_id)
        return result, outcome

    def close(self) -> None:
        self._stop_server()

    def __enter__(self) -> Harness:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
