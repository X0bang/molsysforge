"""Task locks and UTC timestamps, independent of pipeline orchestration."""

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
from pathlib import Path
import time

from .auth import ToolError


def now():
    return datetime.now(timezone.utc).isoformat()


INDEX_LOCK_WAIT = 30.0


@contextmanager
def run_lock(directory, *, wait=0.0, key="run.lock_busy"):
    """Exclusive lock on a directory.

    Task directories fail fast (wait=0): their holders run long operations.
    Shared index directories pass a short wait: their holders only write a
    small record, so a concurrent command should queue instead of failing.
    """
    directory = Path(directory)
    if not directory.is_dir():
        raise ToolError("Run directory does not exist.")
    with (directory / ".lock").open("a") as handle:
        deadline = time.monotonic() + wait if wait > 0 else None  # no clock read for fail-fast locks
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if deadline is None or time.monotonic() >= deadline:
                    raise ToolError(key=key, category="lock_busy", retryable=True,
                                    retry_after_seconds=10, next_step="charmm-gui-cli jobs list") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def index_lock(names):
    """Lock the shared job-name index; waits briefly for other commands."""
    return run_lock(names, wait=INDEX_LOCK_WAIT, key="index.lock_busy")
