"""Control API for the Studio: runs with human approval, audit trail, traces, benchmark,
BYOK settings, drift injection, access manifest and a Server-Sent Events stream.

Threading: every run executes in its own thread with its own BrowserSession (Playwright is
thread-bound) and shares the one mock-app Harness. Events from the runner thread are fanned
out to SSE subscribers through EventBus, which hands each payload to the asyncio loop with
`call_soon_threadsafe`.
"""
from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

from deopt import __version__
from deopt.bench import BenchState, completed_state, planned_runs, read_csv, rows_to_csv, run_bench, write_outputs
from deopt.config import PROVIDER_PRESETS, ByokConfig, ConfigError, load_config, public_view, save_user_config
from deopt.driver import BrowserSession
from deopt.guards import resolve
from deopt.harness import Harness
from deopt.interfaces import Policy
from deopt.policy import OpenAICompatPolicy, make_policy
from deopt.recorder import IRREVERSIBLE_RE, is_irreversible
from deopt.runner import RunOutcome
from deopt.schema import (
    ApprovalRequest,
    Drift,
    Mode,
    Outcome,
    RunEvent,
    RunnerState,
    RunResult,
    Snapshot,
    Trace,
    utc_now_iso,
)
from deopt.store import TraceStore
from deopt.tasks import TASK_LIST, get_task

CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
AUDIT_LIMIT = 500
SSE_PING_SECONDS = 15.0
IRREVERSIBLE_VERBS = ["save", "submit", "delete", "discontinue", "confirm", "update record", "send", "remove", "pay"]
STUDIO_DIST = Path(__file__).resolve().parents[1] / "studio" / "dist"

AuditKind = Literal["navigate", "read", "write", "approval", "abort", "guard_fail"]


# --------------------------------------------------------------------------- response models


class RunSummary(BaseModel):
    run_id: str
    task_id: str
    task_title: str
    mode: Mode
    drift: Drift
    policy: str
    state: RunnerState
    outcome: Outcome | None = None
    started_at: str
    ended_at: str | None = None
    elapsed_ms: int = 0
    steps_done: int = 0
    steps_total: int | None = None
    replayed_steps: int = 0
    model_calls: int = 0
    tokens: int = 0
    deopt_at: int | None = None
    needs_approval: ApprovalRequest | None = None
    error: str | None = None


class RunDetail(RunSummary):
    events: list[RunEvent] = Field(default_factory=list)
    trace: Trace | None = None


class AuditEntry(BaseModel):
    ts: str
    run_id: str
    kind: AuditKind
    detail: str
    target: str | None = None


class Inbox(BaseModel):
    needs_you: list[RunSummary]
    running: list[RunSummary]
    done: list[RunSummary]


class TaskInfo(BaseModel):
    task_id: str
    slug: str
    title: str
    goal: str
    has_trace: bool


class TraceInfo(BaseModel):
    task_id: str
    app: str
    created_at: str
    steps: int
    irreversible_steps: int


class ToolAccess(BaseModel):
    id: str
    name: str
    scope: str
    status: Literal["active", "idle", "blocked"]


class Permissions(BaseModel):
    allow_domains: list[str]
    deny_domains: list[str]
    irreversible_verbs: list[str]
    tools: list[ToolAccess]
    audit: list[AuditEntry]


class ByokTestResult(BaseModel):
    ok: bool
    latency_ms: float
    model: str
    error: str | None = None


class DriftState(BaseModel):
    drift: Drift


# --------------------------------------------------------------------------- request models


class StartRunBody(BaseModel):
    task_id: str
    mode: Mode
    drift: Drift | None = None
    policy: str = "mock"


class ApproveBody(BaseModel):
    decision: Literal["approve", "reject", "takeover"]


class ByokBody(BaseModel):
    provider: str
    base_url: str = ""
    model: str = ""
    api_key: str | None = None


class BenchBody(BaseModel):
    tasks: list[str]
    drifts: list[Drift]
    seeds: list[int]
    policy: str = "mock"


# --------------------------------------------------------------------------- event bus and audit


class EventBus:
    """Fans published events out to every connected SSE subscriber."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[asyncio.Queue[tuple[str, str]], asyncio.AbstractEventLoop] = {}

    def subscribe(self, loop: asyncio.AbstractEventLoop) -> asyncio.Queue[tuple[str, str]]:
        queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue()
        with self._lock:
            self._subscribers[queue] = loop
        return queue

    def unsubscribe(self, queue: asyncio.Queue[tuple[str, str]]) -> None:
        with self._lock:
            self._subscribers.pop(queue, None)

    def publish(self, name: str, payload: BaseModel | dict[str, Any]) -> None:
        if isinstance(payload, BaseModel):
            data = payload.model_dump_json()
        else:
            data = json.dumps(payload, default=str)
        with self._lock:
            targets = list(self._subscribers.items())
        for queue, loop in targets:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, (name, data))
            except RuntimeError:
                # The subscriber's loop has closed; its unsubscribe runs in the generator's finally.
                continue


class AuditLog:
    def __init__(self, bus: EventBus, limit: int = AUDIT_LIMIT) -> None:
        self._bus = bus
        self._lock = threading.Lock()
        self._entries: deque[AuditEntry] = deque(maxlen=limit)

    def record(self, entry: AuditEntry) -> None:
        with self._lock:
            self._entries.append(entry)
        self._bus.publish("audit", entry)

    def entries(self) -> list[AuditEntry]:
        with self._lock:
            return list(self._entries)


def _now() -> str:
    return utc_now_iso()


def _is_write(event: RunEvent, snapshot: Snapshot | None) -> bool:
    action = event.action
    if action is None or action.type != "click":
        return False
    if event.message.startswith("Approved"):
        return True
    if snapshot is not None and event.state is not RunnerState.REPLAY and is_irreversible(action, snapshot):
        return True
    for result in event.guard_results:
        guard = result.guard
        if guard.kind == "text_equals" and guard.target == action.target and IRREVERSIBLE_RE.search(guard.expected):
            return True
    return False


def _label(event: RunEvent, snapshot: Snapshot | None) -> str:
    action = event.action
    assert action is not None
    for result in event.guard_results:
        guard = result.guard
        if guard.kind == "text_equals" and guard.target == action.target:
            return f'"{guard.expected}"'
    if snapshot is not None:
        element = resolve(snapshot, action.target)
        if element is not None and element.name:
            return f'"{element.name}"'
    return action.target


def audit_entries_for(run_id: str, event: RunEvent, snapshot: Snapshot | None) -> list[AuditEntry]:
    """Derive audit entries from one runner event: executed actions and failed guards."""
    entries: list[AuditEntry] = []
    ts = _now()
    action = event.action
    if event.message.startswith("Opening ") and action is None:
        # The runner opens the start page directly, without an action event.
        path = event.message[len("Opening ") :]
        entries.append(AuditEntry(ts=ts, run_id=run_id, kind="navigate", detail=f"opened {path}", target=path))
    if action is not None and not event.model_call:
        if action.type == "navigate":
            entries.append(AuditEntry(ts=ts, run_id=run_id, kind="navigate", detail=f"opened {action.target}", target=action.target))
        elif _is_write(event, snapshot):
            entries.append(AuditEntry(ts=ts, run_id=run_id, kind="write", detail=f"submitted {_label(event, snapshot)}", target=action.target))
        elif action.type == "click":
            entries.append(AuditEntry(ts=ts, run_id=run_id, kind="read", detail=f"clicked {_label(event, snapshot)}", target=action.target))
        elif action.type == "type":
            entries.append(AuditEntry(ts=ts, run_id=run_id, kind="read", detail=f"typed into {_label(event, snapshot)}", target=action.target))
        elif action.type == "select":
            entries.append(AuditEntry(ts=ts, run_id=run_id, kind="read", detail=f"selected an option in {_label(event, snapshot)}", target=action.target))
        else:
            entries.append(AuditEntry(ts=ts, run_id=run_id, kind="read", detail=f"{action.type} {action.target}", target=action.target))
    for result in event.guard_results:
        if result.result is not True:
            guard = result.guard
            entries.append(
                AuditEntry(
                    ts=ts,
                    run_id=run_id,
                    kind="guard_fail",
                    detail=f"{result.phase} guard {guard.kind} on {guard.target or 'url'} did not hold",
                    target=guard.target or None,
                )
            )
    return entries


# --------------------------------------------------------------------------- runs


class _TrackingPolicy:
    """Wraps the policy to remember the snapshot the model last decided on."""

    def __init__(self, inner: Policy) -> None:
        self._inner = inner
        self.name = inner.name
        self.last_snapshot: Snapshot | None = None

    def next_action(self, goal: str, snap: Snapshot, hint: list[Any]) -> Any:
        self.last_snapshot = snap
        return self._inner.next_action(goal, snap, hint)


@dataclass
class RunRecord:
    summary: RunSummary
    policy_name: str
    drift: Drift
    mode: Mode
    task_id: str
    t0: float = field(default_factory=time.monotonic)
    events: list[RunEvent] = field(default_factory=list)
    cancel: threading.Event = field(default_factory=threading.Event)
    approval: threading.Event = field(default_factory=threading.Event)
    decision: str | None = None
    waiting: bool = False
    lock: threading.RLock = field(default_factory=threading.RLock)
    thread: threading.Thread | None = None

    @property
    def run_id(self) -> str:
        return self.summary.run_id


def _close_quietly(session: BrowserSession) -> None:
    try:
        session.close()
    except Exception:  # noqa: BLE001 - the browser may already be gone
        pass


class RunManager:
    def __init__(self, harness: Harness, bus: EventBus, audit: AuditLog, root: Path) -> None:
        self._harness = harness
        self._bus = bus
        self._audit = audit
        self._store = TraceStore(root)
        self._lock = threading.Lock()
        self._runs: dict[str, RunRecord] = {}
        self._order: list[str] = []

    # -- views

    def _view(self, rec: RunRecord) -> RunSummary:
        with rec.lock:
            return rec.summary.model_copy(deep=True)

    def _require(self, run_id: str) -> RunRecord:
        with self._lock:
            rec = self._runs.get(run_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"unknown run {run_id}")
        return rec

    def list(self) -> list[RunSummary]:
        with self._lock:
            records = [self._runs[run_id] for run_id in reversed(self._order)]
        return [self._view(rec) for rec in records]

    def detail(self, run_id: str) -> RunDetail:
        rec = self._require(run_id)
        with rec.lock:
            base = rec.summary.model_copy(deep=True)
            events = list(rec.events)
        return RunDetail(**base.model_dump(), events=events, trace=self._store.load(rec.task_id))

    def inbox(self) -> Inbox:
        needs_you: list[RunSummary] = []
        running: list[RunSummary] = []
        done: list[RunSummary] = []
        for view in self.list():
            if view.needs_approval is not None:
                needs_you.append(view)
            elif view.ended_at is None:
                running.append(view)
            else:
                done.append(view)
        return Inbox(needs_you=needs_you, running=running, done=done)

    def any_running(self) -> bool:
        with self._lock:
            records = list(self._runs.values())
        return any(rec.summary.ended_at is None for rec in records)

    # -- lifecycle

    def start(self, body: StartRunBody, drift: Drift) -> RunSummary:
        try:
            task = get_task(body.task_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"unknown task {body.task_id}") from exc
        try:
            make_policy(body.policy, seed=0)
        except (ConfigError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        trace = self._store.load(task.task_id) if body.mode is not Mode.COLD else None
        if body.mode is not Mode.COLD and trace is None:
            raise HTTPException(
                status_code=409,
                detail=f"no recorded trace for {task.task_id}; run a cold run first",
            )
        run_id = uuid.uuid4().hex[:12]
        summary = RunSummary(
            run_id=run_id,
            task_id=task.task_id,
            task_title=task.title,
            mode=body.mode,
            drift=drift,
            policy=body.policy,
            state=RunnerState.COLD if body.mode is Mode.COLD else RunnerState.REPLAY,
            started_at=_now(),
            steps_total=len(trace.steps) if trace is not None else None,
        )
        rec = RunRecord(summary=summary, policy_name=body.policy, drift=drift, mode=body.mode, task_id=task.task_id)
        with self._lock:
            self._runs[run_id] = rec
            self._order.append(run_id)
        self._bus.publish("run", self._view(rec))
        rec.thread = threading.Thread(target=self._execute, args=(rec,), name=f"deopt-run-{run_id}", daemon=True)
        rec.thread.start()
        return self._view(rec)

    def _execute(self, rec: RunRecord) -> None:
        session = BrowserSession(headless=self._harness.headless)
        try:
            try:
                policy = _TrackingPolicy(make_policy(rec.policy_name, seed=0))
                result, outcome = self._harness.execute(
                    rec.task_id,
                    rec.mode,
                    rec.drift,
                    0,
                    policy,
                    record=rec.drift is Drift.NONE,
                    session=session,
                    approval_handler=self._approval_handler(rec),
                    on_event=lambda event: self._on_event(rec, event, policy),
                    cancel=rec.cancel,
                    run_id=rec.run_id,
                )
            except Exception as exc:  # noqa: BLE001 - a failed run must end cleanly in the UI
                self._finish_failed(rec, f"{type(exc).__name__}: {exc}")
                return
            self._finish(rec, result, outcome)
        finally:
            _close_quietly(session)

    def _approval_handler(self, rec: RunRecord) -> Callable[[ApprovalRequest], str]:
        def handle(request: ApprovalRequest) -> str:
            while not rec.approval.wait(timeout=0.25):
                if rec.cancel.is_set():
                    with rec.lock:
                        if rec.decision is None:
                            rec.decision = "reject"
                    break
            with rec.lock:
                verdict = rec.decision or "reject"
                rec.decision = None
                rec.waiting = False
            return verdict

        return handle

    def _on_event(self, rec: RunRecord, event: RunEvent, policy: _TrackingPolicy) -> None:
        with rec.lock:
            summary = rec.summary
            summary.state = event.state
            if event.action is not None and not event.model_call:
                # Every performed action is one recorded step, including DEOPT actions.
                summary.steps_done += 1
            if event.model_call:
                summary.model_calls += 1
            summary.tokens += event.tokens
            summary.deopt_at = event.deopt_at
            summary.elapsed_ms = int((time.monotonic() - rec.t0) * 1000)
            summary.needs_approval = event.needs_approval
            if event.needs_approval is not None:
                # Set before the approval handler blocks, so approve() can never miss the request.
                rec.waiting = True
                rec.decision = None
                rec.approval.clear()
            rec.events.append(event)
            payload = summary.model_copy(deep=True)
        for entry in audit_entries_for(rec.run_id, event, policy.last_snapshot):
            self._audit.record(entry)
        self._bus.publish("step", event)
        self._bus.publish("run", payload)

    def _finish(self, rec: RunRecord, result: RunResult, outcome: RunOutcome) -> None:
        with rec.lock:
            summary = rec.summary
            summary.state = outcome.final_state
            summary.outcome = result.outcome
            summary.error = outcome.error
            summary.ended_at = _now()
            summary.elapsed_ms = int((time.monotonic() - rec.t0) * 1000)
            summary.steps_done = outcome.steps
            summary.replayed_steps = outcome.replayed_steps
            summary.model_calls = outcome.model_calls
            summary.tokens = outcome.tokens
            summary.deopt_at = outcome.deopt_at
            summary.needs_approval = None
            rec.waiting = False
            payload = summary.model_copy(deep=True)
        self._bus.publish("run", payload)

    def _finish_failed(self, rec: RunRecord, message: str) -> None:
        with rec.lock:
            summary = rec.summary
            summary.state = RunnerState.FAILED
            summary.error = message
            summary.ended_at = _now()
            summary.elapsed_ms = int((time.monotonic() - rec.t0) * 1000)
            summary.needs_approval = None
            rec.waiting = False
            payload = summary.model_copy(deep=True)
        self._bus.publish("run", payload)

    # -- human decisions

    def approve(self, run_id: str, decision: str) -> RunSummary:
        rec = self._require(run_id)
        with rec.lock:
            if not rec.waiting or rec.summary.needs_approval is None:
                raise HTTPException(status_code=409, detail="run is not waiting for approval")
            pending = rec.summary.needs_approval
            rec.decision = decision
            rec.waiting = False
            rec.summary.needs_approval = None
            payload = rec.summary.model_copy(deep=True)
        rec.approval.set()
        self._audit.record(
            AuditEntry(
                ts=_now(),
                run_id=run_id,
                kind="approval",
                detail=f"reviewer chose {decision} for {pending.action.type} {pending.action.target}",
                target=pending.action.target,
            )
        )
        self._bus.publish("run", payload)
        return payload

    def abort(self, run_id: str) -> RunSummary:
        rec = self._require(run_id)
        rec.cancel.set()
        with rec.lock:
            ended = rec.summary.ended_at is not None
            waiting = rec.waiting
            if waiting:
                rec.decision = "reject"
                rec.waiting = False
                rec.summary.needs_approval = None
            payload = rec.summary.model_copy(deep=True)
        if waiting:
            rec.approval.set()
        if not ended:
            self._audit.record(AuditEntry(ts=_now(), run_id=run_id, kind="abort", detail="aborted by reviewer", target=None))
        return payload


# --------------------------------------------------------------------------- benchmark


def _stored_bench_state(root: Path) -> BenchState:
    """The last committed benchmark, so the Lab shows results before anyone reruns it.

    `<root>/results/bench.csv` wins when present; otherwise the results shipped next to the
    package are used. A missing or malformed file leaves the Lab idle.
    """
    candidates = [root / "results" / "bench.csv", STUDIO_DIST.parents[1] / "results" / "bench.csv"]
    path = next((candidate for candidate in candidates if candidate.is_file()), None)
    if path is None:
        return BenchState()
    try:
        return completed_state(read_csv(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return BenchState()


class BenchService:
    """One benchmark at a time. Rows are kept in memory and written to <root>/results."""

    def __init__(self, root: Path, bus: EventBus, headless: bool) -> None:
        self._root = root
        self._bus = bus
        self._headless = headless
        self._lock = threading.Lock()
        self._state = _stored_bench_state(root)

    def state(self) -> BenchState:
        with self._lock:
            return self._state.model_copy(deep=True)

    def start(self, body: BenchBody) -> BenchState:
        if body.policy not in ("mock", "byok"):
            raise HTTPException(status_code=400, detail=f"unknown policy {body.policy}")
        if not body.tasks or not body.drifts or not body.seeds:
            raise HTTPException(status_code=400, detail="tasks, drifts and seeds must not be empty")
        for task_id in body.tasks:
            try:
                get_task(task_id)
            except KeyError as exc:
                raise HTTPException(status_code=400, detail=f"unknown task {task_id}") from exc
        total = planned_runs(len(body.tasks), len(body.drifts), len(body.seeds))
        with self._lock:
            if self._state.status == "running":
                raise HTTPException(status_code=409, detail="a benchmark is already running")
            self._state = BenchState(status="running", total=total, started_at=_now())
            started = self._state.model_copy(deep=True)
        self._bus.publish("bench", started)
        thread = threading.Thread(target=self._run, args=(body,), name="deopt-bench", daemon=True)
        thread.start()
        return started

    def _publish_state(self, state: BenchState) -> None:
        with self._lock:
            self._state = state
        self._bus.publish("bench", state)

    def _run(self, body: BenchBody) -> None:
        def progress(state: BenchState) -> None:
            self._publish_state(state)

        try:
            report = run_bench(
                body.tasks,
                body.drifts,
                body.seeds,
                body.policy,
                self._root,
                progress=progress,
                headless=self._headless,
            )
            write_outputs(report, self._root / "results")
            final = BenchState(
                status="done",
                done=len(report.rows),
                total=planned_runs(len(body.tasks), len(body.drifts), len(body.seeds)),
                rows=report.rows,
                summary=report.summary,
                started_at=report.started_at,
            )
        except Exception as exc:  # noqa: BLE001 - surface any failure to the Studio
            with self._lock:
                current = self._state.model_copy(deep=True)
            final = current.model_copy(update={"status": "error", "error": f"{type(exc).__name__}: {exc}"})
        self._publish_state(final)

    def csv(self) -> str:
        return rows_to_csv(self.state().rows)


# --------------------------------------------------------------------------- application state


class AppState:
    def __init__(self, root: Path, headless: bool) -> None:
        self.root = Path(root)
        self.headless = headless
        self.bus = EventBus()
        self.audit = AuditLog(self.bus)
        self.harness: Harness | None = None
        self.runs: RunManager | None = None
        self.bench: BenchService | None = None
        self._drift = Drift.NONE
        self._drift_lock = threading.Lock()

    def start(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.harness = Harness(self.root, headless=self.headless)
        self.runs = RunManager(self.harness, self.bus, self.audit, self.root)
        self.bench = BenchService(self.root, self.bus, self.headless)

    def stop(self) -> None:
        if self.harness is not None:
            self.harness.close()
            self.harness = None

    def get_drift(self) -> Drift:
        with self._drift_lock:
            return self._drift

    def set_drift(self, drift: Drift) -> Drift:
        with self._drift_lock:
            self._drift = drift
            return self._drift

    def require_harness(self) -> Harness:
        if self.harness is None:
            raise HTTPException(status_code=503, detail="server is starting")
        return self.harness

    def require_runs(self) -> RunManager:
        if self.runs is None:
            raise HTTPException(status_code=503, detail="server is starting")
        return self.runs

    def require_bench(self) -> BenchService:
        if self.bench is None:
            raise HTTPException(status_code=503, detail="server is starting")
        return self.bench


def _frame(name: str, data: str) -> str:
    return f"event: {name}\ndata: {data}\n\n"


def _byok_view() -> dict[str, Any]:
    try:
        return public_view(load_config())
    except ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _put_byok(body: ByokBody) -> dict[str, Any]:
    preset = PROVIDER_PRESETS.get(body.provider)
    if preset is None:
        raise HTTPException(status_code=400, detail=f"unknown provider {body.provider}")
    try:
        current = load_config()
    except ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if body.provider == "mock":
        config = ByokConfig(provider="mock", base_url=None, model="mock", api_key=None)
    else:
        new_key = (body.api_key or "").strip()
        if new_key:
            key: SecretStr | None = SecretStr(new_key)
        elif current.provider == body.provider:
            key = current.api_key
        else:
            key = None
        config = ByokConfig(
            provider=body.provider,
            base_url=body.base_url.strip() or preset.base_url,
            model=body.model.strip() or preset.default_model,
            api_key=key,
        )
    save_user_config(config)
    return _byok_view()


def _test_byok() -> ByokTestResult:
    try:
        config = load_config()
    except ConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if config.provider == "mock":
        return ByokTestResult(ok=True, latency_ms=0.0, model=config.model, error=None)
    with httpx.Client(timeout=30.0) as client:
        ok, latency_ms, error = OpenAICompatPolicy(config, client=client).test_connection()
    return ByokTestResult(ok=ok, latency_ms=round(latency_ms, 1), model=config.model, error=error)


def create_api(root: Path, *, headless: bool = True) -> FastAPI:
    state = AppState(Path(root), headless)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        state.start()
        try:
            yield
        finally:
            state.stop()

    app = FastAPI(title="Deopt control API", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "version": __version__, "mock_app_url": state.require_harness().base_url}

    @app.get("/api/tasks", response_model=list[TaskInfo])
    def tasks() -> list[TaskInfo]:
        store = TraceStore(state.root)
        return [
            TaskInfo(
                task_id=task.task_id,
                slug=task.slug,
                title=task.title,
                goal=task.goal,
                has_trace=store.load(task.task_id) is not None,
            )
            for task in TASK_LIST
        ]

    @app.get("/api/runs", response_model=list[RunSummary])
    def list_runs() -> list[RunSummary]:
        return state.require_runs().list()

    @app.post("/api/runs", response_model=RunSummary)
    def start_run(body: StartRunBody) -> RunSummary:
        drift = body.drift if body.drift is not None else state.get_drift()
        return state.require_runs().start(body, drift)

    @app.get("/api/runs/{run_id}", response_model=RunDetail)
    def get_run(run_id: str) -> RunDetail:
        return state.require_runs().detail(run_id)

    @app.post("/api/runs/{run_id}/approve", response_model=RunSummary)
    def approve_run(run_id: str, body: ApproveBody) -> RunSummary:
        return state.require_runs().approve(run_id, body.decision)

    @app.post("/api/runs/{run_id}/abort", response_model=RunSummary)
    def abort_run(run_id: str) -> RunSummary:
        return state.require_runs().abort(run_id)

    @app.get("/api/inbox", response_model=Inbox)
    def inbox() -> Inbox:
        return state.require_runs().inbox()

    @app.get("/api/traces", response_model=list[TraceInfo])
    def list_traces() -> list[TraceInfo]:
        return [
            TraceInfo(
                task_id=trace.task_id,
                app=trace.app,
                created_at=trace.created_at,
                steps=len(trace.steps),
                irreversible_steps=sum(1 for step in trace.steps if step.irreversible),
            )
            for trace in TraceStore(state.root).list()
        ]

    @app.get("/api/traces/{task_id}", response_model=Trace)
    def get_trace(task_id: str) -> Trace:
        try:
            get_task(task_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"unknown task {task_id}") from exc
        trace = TraceStore(state.root).load(task_id)
        if trace is None:
            raise HTTPException(status_code=404, detail=f"no trace recorded for {task_id}")
        return trace

    @app.post("/api/bench", response_model=BenchState)
    def start_bench(body: BenchBody) -> BenchState:
        return state.require_bench().start(body)

    @app.get("/api/bench", response_model=BenchState)
    def get_bench() -> BenchState:
        return state.require_bench().state()

    @app.get("/api/bench/csv")
    def bench_csv() -> Response:
        return Response(
            content=state.require_bench().csv(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="bench.csv"'},
        )

    @app.get("/api/permissions", response_model=Permissions)
    def permissions() -> Permissions:
        harness = state.require_harness()
        runs = state.require_runs()
        running = runs.any_running()
        config = _byok_settings_for_scope()
        tools = [
            ToolAccess(
                id="chromium",
                name="Chromium DOM",
                scope="Playwright, allowlisted origins only",
                status="active" if running else "idle",
            ),
            ToolAccess(id="verifier", name="SQLite Verifier", scope="read-only, per-run workspace DB", status="idle"),
            ToolAccess(
                id="trace_store",
                name="Local Trace Store",
                scope=(state.root / "traces").as_posix(),
                status="idle",
            ),
            ToolAccess(
                id="policy",
                name="LLM Policy",
                scope=config,
                status="active" if running else "idle",
            ),
        ]
        return Permissions(
            allow_domains=[harness.base_url],
            deny_domains=["*"],
            irreversible_verbs=list(IRREVERSIBLE_VERBS),
            tools=tools,
            audit=state.audit.entries(),
        )

    @app.get("/api/settings/byok")
    def get_byok() -> dict[str, Any]:
        return _byok_view()

    @app.put("/api/settings/byok")
    def put_byok(body: ByokBody) -> dict[str, Any]:
        return _put_byok(body)

    @app.post("/api/settings/byok/test", response_model=ByokTestResult)
    def test_byok() -> ByokTestResult:
        return _test_byok()

    @app.get("/api/drift", response_model=DriftState)
    def get_drift() -> DriftState:
        return DriftState(drift=state.get_drift())

    @app.put("/api/drift", response_model=DriftState)
    def put_drift(body: DriftState) -> DriftState:
        return DriftState(drift=state.set_drift(body.drift))

    @app.get("/api/events")
    async def events(request: Request) -> StreamingResponse:
        bus = state.bus
        runs = state.require_runs()
        queue = bus.subscribe(asyncio.get_running_loop())
        existing = runs.list()

        async def stream() -> AsyncIterator[str]:
            try:
                for run in existing:
                    yield _frame("run", run.model_dump_json())
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        name, data = await asyncio.wait_for(queue.get(), timeout=SSE_PING_SECONDS)
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    yield _frame(name, data)
            finally:
                bus.unsubscribe(queue)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    _mount_studio(app)
    return app


def _byok_settings_for_scope() -> str:
    try:
        config = load_config()
    except ConfigError:
        return "unconfigured"
    return f"{config.provider}:{config.model}"


def _mount_studio(app: FastAPI) -> None:
    """Serve the built Studio when studio/dist exists. Unknown non-API paths fall back to the SPA."""
    index = STUDIO_DIST / "index.html"
    if not index.is_file():
        return
    assets = STUDIO_DIST / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    dist_root = STUDIO_DIST.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def studio(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="not found")
        candidate = (STUDIO_DIST / full_path).resolve() if full_path else index
        if candidate.is_file() and dist_root in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)
