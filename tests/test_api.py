"""Control API: endpoints against the real runner, approval flow, abort, inbox, SSE stream."""
from __future__ import annotations

import socket
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from deopt.api import create_api

TERMINAL_STATES = {"DONE", "FAILED", "ABSTAIN"}


def wait_for(predicate: Callable[[], Any], timeout: float = 60.0) -> Any:
    deadline = time.monotonic() + timeout
    while True:
        value = predicate()
        if value:
            return value
        if time.monotonic() > deadline:
            raise AssertionError("timed out waiting for condition")
        time.sleep(0.2)


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    root = tmp_path_factory.mktemp("api-root")
    home = tmp_path_factory.mktemp("api-home")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DEOPT_HOME", str(home))
        patch.chdir(root)
        app = create_api(root, headless=True)
        with TestClient(app) as test_client:
            test_client.app_root = root  # type: ignore[attr-defined]
            yield test_client


def _run_done(client: TestClient, run_id: str) -> dict[str, Any]:
    def poll() -> dict[str, Any] | None:
        body = client.get(f"/api/runs/{run_id}").json()
        return body if body["state"] in TERMINAL_STATES and body["ended_at"] else None

    return wait_for(poll)


def _run_waiting(client: TestClient, run_id: str) -> dict[str, Any]:
    def poll() -> dict[str, Any] | None:
        body = client.get(f"/api/runs/{run_id}").json()
        return body if body["needs_approval"] is not None else None

    return wait_for(poll)


def test_health(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["ok"] is True
    assert body["mock_app_url"].startswith("http://127.0.0.1:")


def test_tasks_lists_ten_with_trace_flag(client: TestClient) -> None:
    tasks = client.get("/api/tasks").json()
    assert [task["task_id"] for task in tasks] == [f"T{i:02d}" for i in range(1, 11)]
    assert all(set(task) == {"task_id", "slug", "title", "goal", "has_trace"} for task in tasks)
    assert next(task for task in tasks if task["task_id"] == "T03")["has_trace"] is False


def test_byok_round_trip_never_returns_key(client: TestClient) -> None:
    secret = "sk-test-0123456789abcdef"
    put = client.put(
        "/api/settings/byok",
        json={"provider": "groq", "base_url": "", "model": "", "api_key": secret},
    )
    assert put.status_code == 200
    assert secret not in put.text
    body = put.json()
    assert body["provider"] == "groq"
    assert body["api_key_set"] is True
    assert body["api_key_hint"] == "…cdef"

    get = client.get("/api/settings/byok")
    assert secret not in get.text
    assert get.json()["api_key_set"] is True

    kept = client.put("/api/settings/byok", json={"provider": "groq", "base_url": "", "model": "x"})
    assert kept.json()["api_key_set"] is True
    assert kept.json()["model"] == "x"

    mock = client.put("/api/settings/byok", json={"provider": "mock", "base_url": "", "model": ""})
    assert mock.json()["provider"] == "mock"
    result = client.post("/api/settings/byok/test").json()
    assert result == {"ok": True, "latency_ms": 0.0, "model": "mock", "error": None}


def test_drift_put_get(client: TestClient) -> None:
    assert client.get("/api/drift").json() == {"drift": "none"}
    assert client.put("/api/drift", json={"drift": "tab_move"}).json() == {"drift": "tab_move"}
    assert client.get("/api/drift").json() == {"drift": "tab_move"}
    client.put("/api/drift", json={"drift": "none"})


def test_warm_run_without_trace_is_conflict(client: TestClient) -> None:
    response = client.post("/api/runs", json={"task_id": "T09", "mode": "warm_guarded", "policy": "mock"})
    assert response.status_code == 409


def test_unknown_task_and_run_are_404(client: TestClient) -> None:
    assert client.post("/api/runs", json={"task_id": "T99", "mode": "cold"}).status_code == 404
    assert client.get("/api/runs/does-not-exist").status_code == 404
    assert client.get("/api/traces/T10").status_code == 404


def test_cold_run_then_guarded_replay_abstains_then_approves(client: TestClient) -> None:
    cold = client.post("/api/runs", json={"task_id": "T03", "mode": "cold", "drift": "none", "policy": "mock"})
    assert cold.status_code == 200
    cold_done = _run_done(client, cold.json()["run_id"])
    assert cold_done["state"] == "DONE"
    assert cold_done["outcome"] == "CORRECT"
    assert cold_done["model_calls"] > 0

    trace = client.get("/api/traces/T03")
    assert trace.status_code == 200
    assert len(trace.json()["steps"]) > 0

    warm = client.post(
        "/api/runs",
        json={"task_id": "T03", "mode": "warm_guarded", "drift": "confirm_dialog", "policy": "mock"},
    )
    assert warm.status_code == 200
    run_id = warm.json()["run_id"]
    waiting = _run_waiting(client, run_id)
    assert waiting["state"] == "ABSTAIN"
    assert waiting["needs_approval"]["action"]["type"] in {"click", "type", "select", "navigate", "scroll", "back", "home"}

    inbox = client.get("/api/inbox").json()
    assert any(item["run_id"] == run_id for item in inbox["needs_you"])

    approved = client.post(f"/api/runs/{run_id}/approve", json={"decision": "approve"})
    assert approved.status_code == 200
    final = _run_done(client, run_id)
    assert final["state"] == "DONE"
    assert final["outcome"] == "CORRECT"
    assert final["needs_approval"] is None

    again = client.post(f"/api/runs/{run_id}/approve", json={"decision": "approve"})
    assert again.status_code == 409

    detail = client.get(f"/api/runs/{run_id}").json()
    assert detail["events"] and detail["trace"] is not None
    kinds = {entry["kind"] for entry in client.get("/api/permissions").json()["audit"] if entry["run_id"] == run_id}
    assert {"navigate", "approval"} <= kinds


def test_abort_while_waiting_ends_run(client: TestClient) -> None:
    warm = client.post(
        "/api/runs",
        json={"task_id": "T03", "mode": "warm_guarded", "drift": "confirm_dialog", "policy": "mock"},
    )
    run_id = warm.json()["run_id"]
    _run_waiting(client, run_id)
    aborted = client.post(f"/api/runs/{run_id}/abort")
    assert aborted.status_code == 200
    final = _run_done(client, run_id)
    assert final["state"] == "ABSTAIN"
    assert final["outcome"] == "ABSTAINED"
    audit = client.get("/api/permissions").json()["audit"]
    assert any(entry["run_id"] == run_id and entry["kind"] == "abort" for entry in audit)


def test_permissions_manifest(client: TestClient) -> None:
    body = client.get("/api/permissions").json()
    assert body["deny_domains"] == ["*"]
    assert body["allow_domains"][0].startswith("http://127.0.0.1:")
    assert body["irreversible_verbs"] == [
        "save", "submit", "delete", "discontinue", "confirm", "update record", "send", "remove", "pay",
    ]
    assert [tool["id"] for tool in body["tools"]] == ["chromium", "verifier", "trace_store", "policy"]


def test_inbox_buckets_and_run_order(client: TestClient) -> None:
    inbox = client.get("/api/inbox").json()
    assert set(inbox) == {"needs_you", "running", "done"}
    assert all(item["ended_at"] for item in inbox["done"])
    runs = client.get("/api/runs").json()
    assert runs and runs[0]["started_at"] >= runs[-1]["started_at"]


def test_bench_endpoints_reject_bad_input(client: TestClient) -> None:
    assert client.get("/api/bench").json()["status"] in {"idle", "done"}
    bad = client.post("/api/bench", json={"tasks": ["T99"], "drifts": [], "seeds": [0], "policy": "mock"})
    assert bad.status_code == 400
    empty = client.get("/api/bench/csv")
    assert empty.status_code == 200
    assert empty.headers["content-type"].startswith("text/csv")


def test_sse_stream_sends_run_frames(client: TestClient) -> None:
    app = client.app
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="off")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        wait_for(lambda: server.started, timeout=15)
        url = f"http://127.0.0.1:{port}/api/events"
        frames: list[str] = []
        with httpx.stream("GET", url, timeout=20.0) as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            for line in response.iter_lines():
                if line.startswith("event: "):
                    frames.append(line)
                    if line == "event: run":
                        break
        assert "event: run" in frames
    finally:
        server.should_exit = True
        thread.join(timeout=20)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_bench_lab_hydrates_from_committed_results(client: TestClient) -> None:
    state = client.get("/api/bench").json()
    assert state["status"] == "done"
    assert state["done"] == state["total"] == len(state["rows"]) > 0
    assert state["summary"], "summary is recomputed from the stored rows"


def test_bench_lab_prefers_results_under_the_api_root(tmp_path: Path) -> None:
    (tmp_path / "results").mkdir()
    header = "task_id,drift,mode,seed,outcome,final_state,model_calls,tokens,seconds,deopt_at,replayed_steps"
    (tmp_path / "results" / "bench.csv").write_text(
        header + "\nT01,none,cold,0,CORRECT,DONE,2,228,0.2,,0\n", encoding="utf-8", newline="\n"
    )
    with TestClient(create_api(tmp_path, headless=True)) as local:
        state = local.get("/api/bench").json()
    assert state["status"] == "done" and state["done"] == 1 and state["rows"][0]["task_id"] == "T01"
