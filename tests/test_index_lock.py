"""The shared job-name index lock queues briefly; task locks still fail fast.

Regression: two commands registering tasks at the same moment (for example two
accounts submitting together, or a batch publishing status while a new build
starts) made the second one exit with "Another process is operating on this run".
"""

import fcntl
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from charmm_gui_cli.store import locking
from charmm_gui_cli.store.auth import ToolError
from charmm_gui_cli.store.locking import index_lock, run_lock
import test_input_policy as fixtures


def hold(directory, seconds, ready):
    with (Path(directory) / ".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        ready.set()
        time.sleep(seconds)
        fcntl.flock(handle, fcntl.LOCK_UN)


class IndexLockTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-index-lock-")).resolve()

    def held(self, directory, seconds):
        ready = threading.Event()
        thread = threading.Thread(target=hold, args=(directory, seconds, ready))
        thread.start()
        self.addCleanup(thread.join)
        ready.wait(5)

    def test_index_lock_waits_for_a_short_holder(self):
        self.held(self.root, 0.4)
        started = time.monotonic()
        with index_lock(self.root):
            waited = time.monotonic() - started
        self.assertGreater(waited, 0.2)

    def test_index_lock_gives_up_with_a_clear_message(self):
        self.held(self.root, 1.0)
        with patch.object(locking, "INDEX_LOCK_WAIT", 0.2), self.assertRaises(ToolError) as error:
            with index_lock(self.root):
                pass
        self.assertEqual((error.exception.key, error.exception.category), ("index.lock_busy", "lock_busy"))
        self.assertIn("job index", str(error.exception))

    def test_task_locks_still_fail_fast(self):
        self.held(self.root, 0.6)
        started = time.monotonic()
        with self.assertRaises(ToolError) as error:
            with run_lock(self.root):
                pass
        self.assertLess(time.monotonic() - started, 0.2)
        self.assertEqual(error.exception.key, "run.lock_busy")


class ConcurrentRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.InputPolicyTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_new_task_waits_while_another_command_holds_the_index(self):
        from charmm_gui_cli.store import tasks
        names = tasks._registry() / "names"
        names.mkdir(parents=True, exist_ok=True)
        ready = threading.Event()
        thread = threading.Thread(target=hold, args=(names, 0.5, ready))
        thread.start()
        self.addCleanup(thread.join)
        ready.wait(5)
        code, output, errors = self.fixture.call(["build", "--protein", str(self.fixture.protein), "--ligand",
            str(self.fixture.ligand), "--out", str(self.fixture.root / "task"), "--name", "concurrent-a",
            "--dry-run", "--no-preview", "--json"])
        self.assertEqual(code, 0, errors)
        self.assertEqual(json.loads(output)["state"], "inputs_ready")


if __name__ == "__main__":
    unittest.main()
