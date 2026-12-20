"""Run the mock app under uvicorn in a daemon thread (used by the runner and tests)."""
from __future__ import annotations

import threading
import time
from collections.abc import Callable

import uvicorn

from deopt.mock_app.app import create_app
from deopt.mock_app.workspace import WorkspaceRegistry


def start_in_thread(
    registry: WorkspaceRegistry,
    host: str = "127.0.0.1",
    port: int = 0,
) -> tuple[str, Callable[[], None]]:
    """Start the app on `host:port` (port 0 picks a free port).

    Returns the base URL and a function that stops the server and joins its thread.
    """
    app = create_app(registry)
    config = uvicorn.Config(app, host=host, port=port, log_level="warning", lifespan="off")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="deopt-mock-app", daemon=True)
    thread.start()

    deadline = time.monotonic() + 15.0
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("mock app server exited during startup")
        if time.monotonic() > deadline:
            server.should_exit = True
            raise RuntimeError("mock app server did not start within 15 seconds")
        time.sleep(0.02)

    bound_port = int(server.servers[0].sockets[0].getsockname()[1])
    base_url = f"http://{host}:{bound_port}"

    def stop() -> None:
        server.should_exit = True
        thread.join(timeout=10.0)

    return base_url, stop
