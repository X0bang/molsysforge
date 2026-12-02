"""Per-account concurrency limit shared by every command on this machine.

Each CHARMM-GUI account gets MAX_ACTIVE slot files. A running task holds one
with an exclusive ``flock`` for as long as it works with the server; the
kernel releases the lock when the process exits, so a crashed task never
leaves a slot occupied.
"""

import fcntl
import json
import os
from pathlib import Path
import time

from .auth import ToolError

MAX_ACTIVE = 3  # The website refuses a fourth simultaneous project per account.
POLL_SECONDS = 15.0


def _root():
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "molsysforge/slots"


def _directory(identity):
    label = "".join(ch for ch in str(identity or "unidentified") if ch.isalnum())[:32] or "unidentified"
    directory = _root() / label
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


class Slot:
    """One held slot; release() is idempotent."""

    def __init__(self, fd, path):
        self.fd, self.path = fd, path

    def release(self):
        if self.fd is not None:
            try:
                os.ftruncate(self.fd, 0)
                fcntl.flock(self.fd, fcntl.LOCK_UN)
            finally:
                os.close(self.fd)
                self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()


def try_acquire(identity, task=None):
    """Take a free slot for this account, or return None when all are in use."""
    directory = _directory(identity)
    for index in range(MAX_ACTIVE):
        path = directory / f"slot-{index}.lock"
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            continue
        record = json.dumps({"pid": os.getpid(), "task": str(task) if task else None}).encode()
        os.ftruncate(fd, 0)
        os.pwrite(fd, record, 0)
        return Slot(fd, path)
    return None


def acquire(identity, task=None, *, max_wait=21600.0, on_wait=None, poll=POLL_SECONDS):
    """Wait for a slot; on_wait() is called once when the task starts waiting."""
    slot = try_acquire(identity, task)
    if slot is not None:
        return slot
    if on_wait is not None:
        on_wait()
    deadline = time.monotonic() + max_wait
    while time.monotonic() < deadline:
        time.sleep(min(poll, max(0.0, deadline - time.monotonic())))
        slot = try_acquire(identity, task)
        if slot is not None:
            return slot
    raise ToolError(key="account.slot_timeout", params={"limit": MAX_ACTIVE}, category="lock_busy",
                    retryable=True, retry_after_seconds=60, next_step="molsysforge jobs list")


# Slots kept across calls in this process, keyed by task directory. A batch
# steps each member with short no-wait calls, so the member's slot must outlive
# a single call; it is released when the batch sees the task finish.
_held = {}


def hold(identity, task):
    """Keep a slot for task in this process; False when the account is full."""
    key = str(task)
    if key in _held:
        return True
    slot = try_acquire(identity, key)
    if slot is None:
        return False
    _held[key] = slot
    return True


def holding(task):
    return str(task) in _held


def release_task(task):
    slot = _held.pop(str(task), None)
    if slot is not None:
        slot.release()
