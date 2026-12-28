"""Pytest session configuration ensuring all tests use an isolated temporary SQLite DB."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest


# Configure DATABASE_URL BEFORE any backend module imports backend.config / backend.db.
_TEMP_DB_DIR = Path(tempfile.mkdtemp(prefix="bhashaguard_pytest_"))
_TEMP_DB_FILE = _TEMP_DB_DIR / "test_bhashaguard.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB_FILE.as_posix()}"
os.environ.setdefault("LLM_PROVIDER", "demo")


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:  # noqa: ARG001
    try:
        from backend.db import engine

        engine.dispose()
    except Exception:
        pass
    shutil.rmtree(_TEMP_DB_DIR, ignore_errors=True)
