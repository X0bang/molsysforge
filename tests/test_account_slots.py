"""Per-account concurrency slots: at most four tasks of one account at once."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from molsysforge.store import account_slots
from molsysforge.store.auth import ToolError

ROOT = Path(__file__).resolve().parents[1]


class AccountSlotTests(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp(prefix="cgui-slots-")).resolve()
        patcher = patch.dict(os.environ, {"XDG_DATA_HOME": str(self.data)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(account_slots._held.clear)

    def test_four_slots_per_account_and_release(self):
        slots = [account_slots.try_acquire("alice", f"t{i}") for i in range(4)]
        self.assertTrue(all(slots))
        self.assertIsNone(account_slots.try_acquire("alice", "t4"))
        self.assertIsNotNone(account_slots.try_acquire("bob", "t0"))  # accounts are independent
        slots[2].release()
        slots[2].release()  # idempotent
        self.assertIsNotNone(account_slots.try_acquire("alice", "t4"))

    def test_slots_are_freed_when_the_holding_process_exits(self):
        code = ("import sys, time; from molsysforge.store import account_slots as s; "
                "held = [s.try_acquire('alice', i) for i in range(4)]; print('ready', flush=True); time.sleep(30)")
        child = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.PIPE, text=True,
                                 env={**os.environ, "XDG_DATA_HOME": str(self.data)})
        self.addCleanup(child.stdout.close)
        self.addCleanup(child.kill)
        self.assertEqual(child.stdout.readline().strip(), "ready")
        self.assertIsNone(account_slots.try_acquire("alice", "parent"))
        child.kill(); child.wait()
        self.assertIsNotNone(account_slots.try_acquire("alice", "parent"))

    def test_acquire_waits_then_times_out_without_request(self):
        held = [account_slots.try_acquire("alice", i) for i in range(4)]
        self.addCleanup(lambda: [s.release() for s in held])
        calls = []
        with self.assertRaises(ToolError) as caught:
            account_slots.acquire("alice", "late", max_wait=0.05, poll=0.01, on_wait=lambda: calls.append(1))
        self.assertEqual(caught.exception.key, "account.slot_timeout")
        self.assertEqual(calls, [1])

    def test_acquire_returns_once_a_slot_frees(self):
        held = [account_slots.try_acquire("alice", i) for i in range(4)]
        held[0].release()
        slot = account_slots.acquire("alice", "next", max_wait=1, poll=0.01)
        self.assertIsNotNone(slot)

    def test_hold_keeps_one_slot_per_task_across_calls(self):
        self.assertTrue(account_slots.hold("alice", "/tasks/a"))
        self.assertTrue(account_slots.hold("alice", "/tasks/a"))  # no second slot
        for name in ("b", "c", "d"):
            self.assertTrue(account_slots.hold("alice", f"/tasks/{name}"))
        self.assertFalse(account_slots.hold("alice", "/tasks/e"))
        account_slots.release_task("/tasks/a")
        self.assertTrue(account_slots.hold("alice", "/tasks/e"))


class BatchSlotTests(unittest.TestCase):
    def setUp(self):
        from test_batch import BatchTests
        self.case = BatchTests("test_default_active_limit_includes_preparation")
        self.case.setUp()

    def test_full_account_requeues_unstarted_member(self):
        from molsysforge.pipeline import batch
        self.case.prepare()
        busy = ToolError(key="account.slot_busy", params={"limit": 4}, category="account_slot_busy", retryable=True)
        with patch("molsysforge.pipeline.build_command.execute", side_effect=busy) as execute:
            result, code = batch.advance(self.case.directory, wait=False, max_active=4, submit_interval=0)
        self.assertGreaterEqual(execute.call_count, 1)
        states = [job["state"] for job in result["jobs"]]
        self.assertIn("waiting_account_slot", states)
        manifest = __import__("json").loads((self.case.directory / "batch.json").read_text())
        self.assertFalse(any(job.get("started") for job in manifest["jobs"]))
        with patch("molsysforge.pipeline.build_command.execute", return_value=({"state": "bilayer_submitted"}, 0)) as execute:
            batch.advance(self.case.directory, wait=False, max_active=4, submit_interval=0)
        self.assertEqual(execute.call_count, 3)


if __name__ == "__main__":
    unittest.main()
