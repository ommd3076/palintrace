"""Shared fixtures. DEOPT_HOME is redirected to a temporary directory for the whole session so
no test reads or writes the real ~/.deopt configuration."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from deopt.driver import BrowserSession
from deopt.harness import Harness


@pytest.fixture(scope="session")
def deopt_home(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    home = tmp_path_factory.mktemp("deopt-home")
    previous = os.environ.get("DEOPT_HOME")
    os.environ["DEOPT_HOME"] = str(home)
    try:
        yield home
    finally:
        if previous is None:
            os.environ.pop("DEOPT_HOME", None)
        else:
            os.environ["DEOPT_HOME"] = previous


@pytest.fixture(scope="session")
def harness(tmp_path_factory: pytest.TempPathFactory, deopt_home: Path) -> Iterator[Harness]:
    instance = Harness(tmp_path_factory.mktemp("harness"))
    try:
        yield instance
    finally:
        instance.close()


@pytest.fixture(scope="session")
def browser_session() -> Iterator[BrowserSession]:
    session = BrowserSession(headless=True)
    session.start()
    try:
        yield session
    finally:
        session.close()
