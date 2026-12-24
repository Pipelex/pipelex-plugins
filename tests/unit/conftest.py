from __future__ import annotations

import os
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.unit.stub_api import StubApiServer

REPO_ROOT = Path(__file__).resolve().parents[2]
# What packaging reads: the sources the build renders from and every package it checks the build against.
PACKAGED = ("targets", "templates", "skills", "pipelex", "pipelex-agent", "pipelex-vibe", ".claude-plugin", ".agent-plugin")


@pytest.fixture(scope="session")
def node() -> str:
    """The `node` the hook bundle runs on. Skipped without one on a developer machine, never in CI.

    A gate that skips in CI is a green light for nothing, so under `CI` a missing `node` is a failure
    and `tests.yml` installs one.
    """
    found = shutil.which("node")
    if found is None:
        if os.environ.get("CI"):
            pytest.fail("no node on the PATH under CI: the hook tests must run there, and tests.yml installs Node for them")
        pytest.skip("no node on the PATH")
    return found


@pytest.fixture
def stub_api() -> Iterator[StubApiServer]:
    """A stand-in Pipelex API, serving from a thread for the length of one test."""
    server = StubApiServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.fixture
def packaging_copy(tmp_path: Path) -> Path:
    """A copy of what packaging reads, for a test that zips the Pipelex plugin's packages or breaks one first."""
    for name in PACKAGED:
        shutil.copytree(REPO_ROOT / name, tmp_path / name)
    return tmp_path
