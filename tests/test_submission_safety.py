"""Wrong-job, stale-result, changed-input and stalled-queue regressions (offline)."""

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

import yaml

from charmm_gui_cli.pipeline import background, batch, build_command, cleanup, delivery, full_build, managed, sweep
from charmm_gui_cli.remote.reconcile import reconcile
from charmm_gui_cli.store import workers
from charmm_gui_cli.store.auth import ToolError, atomic_json, atomic_write
from charmm_gui_cli.store.discovery import relink
from charmm_gui_cli.store.paths import read_value
from tests import (test_acceptance, test_batch, test_full_build, test_quarantine, test_reconcile,
                   test_single_directory, test_sweep)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-submission-safety-")).resolve()
        for context in (patch.dict(os.environ, {"XDG_DATA_HOME": str(self.root / "data")}),
                        patch("requests.Session.request", side_effect=AssertionError("No network"))):
            context.start()
            self.addCleanup(context.stop)

    def fixture(self, kind, name):
        value = kind(name)
        value.setUp()
        self.addCleanup(value.doCleanups)
        return value

    def refused(self, key, action):
        with self.assertRaises(ToolError) as caught:
            action()
        self.assertEqual(caught.exception.key, key)


class ReconcileTargetTests(Base):
    def setUp(self):
        super().setUp()
        self.directory = self.root / "run"
        self.preparation = self.directory / "preparation"
        atomic_json(self.directory / "full-run.json", {"schema_version": 2, "source_job_id": "123", "state": "parameterizing"})
        atomic_write(self.preparation / "upload-response.html", test_reconcile.OLD)
        atomic_json(self.preparation / "selection.intent.json", {"state": "submission_unknown", "fields": [["jobid", "123"]]})
        self.web = Mock()

    def test_explicit_id_never_redirects_a_recorded_job(self):
        self.web.request.return_value.text = test_reconcile.OLD.replace("123", "999")
        for confirm in (False, True):
            self.refused("reconcile.source_mismatch",
                         lambda: reconcile(self.directory, self.web, confirm_not_submitted=confirm, source_job_id="999"))
        self.web.request.assert_not_called()
        self.assertTrue((self.preparation / "selection.intent.json").is_file())
        self.assertFalse((self.preparation / "selection.html").exists())
        self.assertEqual(json.loads((self.directory / "full-run.json").read_text())["source_job_id"], "123")

    def test_same_explicit_id_is_allowed(self):
        self.web.request.return_value.text = test_reconcile.OLD
        self.assertEqual(reconcile(self.directory, self.web, source_job_id="123")["state"], "confirmation_required")

    def test_lost_upload_id_gets_a_canonical_receipt(self):
        shutil.rmtree(self.preparation)
        atomic_json(self.directory / "full-run.json", {"schema_version": 2, "state": "uploading"})
        atomic_json(self.preparation / "web-run.json", {"state": "submission_unknown", "input_pdb": "complex.pdb"})
        atomic_write(self.preparation / "upload-form.html", '<form name="pdb"></form>')
        self.web.request.return_value.text = test_reconcile.OLD
        self.assertEqual(reconcile(self.directory, self.web, source_job_id="123")["state"], "response_received")
        receipt = json.loads((self.preparation / "web-run.json").read_text())
        self.assertEqual((receipt["state"], receipt["job_id"]), ("upload_response_received", "123"))


class StaleResultTests(Base):
    def test_new_row_never_adopts_an_older_quarantined_task(self):
        q = self.fixture(test_quarantine.QuarantineTests, "test_plan_is_strictly_readonly_and_bilingual")
        parent = q.base / "batch"
        child = parent / "jobs/first"
        child.parent.mkdir(parents=True)
        q.root.rename(child)
        relink("receptor-a", child)
        config = {"version": 1, "source": str(q.base / "batch.yaml"), "defaults": {}, "jobs": [{"name": "first", "options": {}}]}
        atomic_json(parent / "batch.json", {"version": 1, "state": "complete", "created_at": "2026-10-15T00:00:00+00:00", "last_start_unix": 0,
            "config": config, "config_fingerprint": batch._canonical(config),
            "jobs": [{"name": "first", "directory": str(child / ".charmm-gui"), "state": "validated", "started": True}]})
        trash = q.base / "mytrash"
        trash.mkdir()
        cleanup.clean("receptor-a", yes=True, trash_dir=trash)
        shutil.rmtree(parent)
        path = q.base / "new.yaml"
        path.write_text(yaml.safe_dump({"version": 1, "defaults": {"protein": "missing.pdb", "ligand": "missing.sdf"}, "jobs": [{"name": "first"}]}))
        with patch.object(build_command, "execute", side_effect=ToolError("missing input")) as execute:
            summary = batch.initialize(path, parent)
        self.assertEqual([job["state"] for job in summary["jobs"]], ["local_failed"])
        self.assertEqual(execute.call_count, 1)
        self.assertEqual(batch.status(parent)["validated"], 0)


class SealedInputTests(Base):
    def make(self):
        sweeps = self.fixture(test_sweep.SweepTests, "test_bare_source_id_rejected")
        return sweeps.make_run("ordinary", seal=False)

    def web(self):
        web = Mock()
        def upload(pdb, directory):
            directory.mkdir()
            (directory / "upload-response.html").write_text(test_full_build.UPLOAD)
        web.upload_structure.side_effect = upload
        web.submit_snapshot.side_effect = ToolError("network", category="transient_network", retryable=True)
        return web

    def test_edit_after_upload_is_refused_before_any_later_post(self):
        directory, web = self.make(), self.web()
        with self.assertRaises(ToolError):
            full_build.advance(directory, web, Mock())
        sdf = directory / "inputs/ligand.sdf"
        sdf.write_text(sdf.read_text().replace(" O ", " N "))
        web.submit_snapshot.reset_mock()
        with self.assertRaisesRegex(ToolError, "changed after sealing"), patch.object(full_build, "start_api") as start:
            full_build.advance(directory, web, Mock())
        web.submit_snapshot.assert_not_called()
        start.assert_not_called()

    def test_edit_between_local_preparation_and_upload_is_refused(self):
        from charmm_gui_cli.pipeline.input_seal import seal
        directory, web = self.make(), self.web()
        manifest = json.loads((directory / "full-run.json").read_text())
        seal(directory, manifest)
        atomic_json(directory / "full-run.json", manifest)
        original = (directory / "inputs/complex.pdb").read_text()
        (directory / "inputs/complex.pdb").write_text("EDITED\n")
        self.refused("build.inputs_changed", lambda: full_build.advance(directory, web, Mock()))
        web.upload_structure.assert_not_called()
        (directory / "inputs/complex.pdb").write_text(original)
        (directory / "input-files-seal.json").unlink()
        self.refused("build.inputs_changed", lambda: full_build.advance(directory, web, Mock()))
        web.upload_structure.assert_not_called()


class ExplicitSourceTests(Base):
    def scan(self, source=None):
        t = self.t
        t.raw["inputs"] = {"protein": str(self.protein), "ligand": str(self.ligand), "hydrogens": "preserve"}
        t.raw["axes"] = {"margin": [20, 25]}
        t.raw.pop("source_run", None)
        if source:
            t.raw["source_run"] = str(source)
        t.path = t.root / ("explicit.yaml" if source else "source.yaml")
        t.write()
        return sweep.prepare(t.path, t.root / ("explicit" if source else "source"), register=False)

    def setUp(self):
        super().setUp()
        self.t = self.fixture(test_sweep.SweepTests, "test_bare_source_id_rejected")
        template = self.t.make_run("template")
        self.protein, self.ligand = self.root / "p.pdb", self.root / "l.sdf"
        shutil.copy(template / "inputs/protein.pdb", self.protein)
        shutil.copy(template / "inputs/ligand.sdf", self.ligand)
        self.leader = Path(self.scan()["leader"])
        self.t.complete_source(self.leader)

    def retry(self, change=lambda: None):
        original = self.protein.read_text()
        self.protein.unlink()
        result = self.scan(self.leader.parent)  # A task root is accepted, not only its internal directory.
        self.assertEqual(result["failed"], 2)
        self.protein.write_text(original)
        change()
        real, paths = build_command.execute, []
        def execute(args):
            if args.command == "build":
                return real(args)
            value = json.loads((args.directory / "full-run.json").read_text())
            paths.append(bool(value.get("reused_preparation")))
            return {"state": "running"}, 0
        with patch.object(build_command, "execute", side_effect=execute):
            summary, _ = batch.advance(self.t.root / "explicit/batch", wait=False, submit_interval=0, retry_failed_local=True)
        return summary, paths

    def test_retried_rows_reuse_the_named_source(self):
        summary, paths = self.retry()
        self.assertEqual(paths, [True])
        self.assertTrue(all(job["preparation_reused"] for job in summary["jobs"]))
        sweep.read(self.t.root / "explicit")

    def test_retried_rows_with_other_inputs_never_upload(self):
        def change():
            self.protein.write_text(self.protein.read_text().replace("0.000   0.000   0.000", "0.500   0.000   0.000"))
        summary, paths = self.retry(change)
        self.assertEqual(paths, [])
        self.assertEqual({job["state"] for job in summary["jobs"]}, {"local_failed"})


class UnprovenLeaderTests(ExplicitSourceTests):
    test_retried_rows_reuse_the_named_source = test_retried_rows_with_other_inputs_never_upload = None

    def test_unproven_source_keeps_advancing_without_a_second_upload(self):
        directory = self.t.root / "source/batch"
        rows = json.loads((directory / "batch.json").read_text())["jobs"]
        # The later row is the uploaded source whose evidence is incomplete.
        first, second = (Path(row["directory"]) for row in rows)
        shutil.rmtree(first / "preparation")
        values = [read_value(path / "full-run.json") for path in (first, second)]
        for key in ("source_job_id", "preparation_snapshot", "preparation_page_state"):
            values[1][key] = values[0].pop(key)
        values[0]["state"], values[1]["state"] = "inputs_ready", "prepared"
        for path, value in zip((first, second), values):
            atomic_json(path / "full-run.json", value)
        (second / "preparation").mkdir()
        called = []
        def execute(args):
            called.append(args.directory)
            return {"state": "running"}, 0
        with patch.object(build_command, "execute", side_effect=execute):
            batch.advance(directory, wait=False, submit_interval=0, max_active=4)
        self.assertEqual(called, [second])


class QueueProgressTests(Base):
    def queue(self, **updates):
        b = self.fixture(test_batch.BatchTests, "test_auth_failure_pauses_whole_batch")
        b.prepare()
        value = json.loads((b.directory / "batch.json").read_text())
        for job in value["jobs"]:
            job.update(updates)
        atomic_json(b.directory / "batch.json", value)
        return b

    def test_one_stuck_row_does_not_starve_started_rows(self):
        b, calls = self.queue(started=True), []
        def execute(args):
            name = args.directory.parent.name if args.directory.name == ".charmm-gui" else args.directory.name
            calls.append(name)
            if name == "first":
                raise ToolError("missing ligand", category="validation_failure")
            return {"state": "running"}, 0
        with patch.object(build_command, "execute", side_effect=execute):
            summary, code = batch.advance(b.directory, wait=False, submit_interval=0, max_active=3)
        self.assertEqual(calls, ["first", "second", "third"])
        self.assertEqual((summary["state"], code), ("paused_inspection", 2))

    def test_waiting_queue_tries_a_stuck_row_once_and_finishes_others(self):
        b, calls, clock = self.queue(started=True), [], [0.0]
        def execute(args):
            name = args.directory.parent.name if args.directory.name == ".charmm-gui" else args.directory.name
            calls.append(name)
            if name == "first":
                raise ToolError("missing ligand", category="validation_failure")
            return {"state": "remote_error" if calls.count(name) == 2 else "running"}, 0
        with patch.object(build_command, "execute", side_effect=execute), patch.object(batch.time, "monotonic", lambda: clock[0]), \
                patch.object(batch.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + max(seconds, 1))):
            summary, code = batch.advance(b.directory, submit_interval=0, interval=10, max_wait=1000, max_active=3)
        self.assertEqual([calls.count(name) for name in ("first", "second", "third")], [1, 2, 2])
        self.assertEqual((summary["state"], code), ("paused_inspection", 2))
        self.assertLess(clock[0], 100)

    def test_unknown_submission_still_pauses_the_whole_queue(self):
        from charmm_gui_cli.remote.api import SubmissionUnknown
        b = self.queue(started=True)
        with patch.object(build_command, "execute", side_effect=SubmissionUnknown("unknown")) as execute:
            summary, code = batch.advance(b.directory, wait=False, submit_interval=0, max_active=3)
        self.assertEqual(execute.call_count, 1)
        self.assertEqual((summary["state"], code), ("paused_inspection", 2))

    def test_timeout_with_a_failed_row_is_nonzero(self):
        b, clock = self.queue(), [0.0]
        value = json.loads((b.directory / "batch.json").read_text())
        value["jobs"][0].update(state="remote_error", started=True)
        atomic_json(b.directory / "batch.json", value)
        with patch.object(build_command, "execute", return_value=({"state": "preparation_running"}, 0)), \
                patch.object(batch.time, "monotonic", lambda: clock[0]), \
                patch.object(batch.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + max(seconds, .001))):
            summary, code = batch.advance(b.directory, submit_interval=0, interval=10, max_wait=25)
        self.assertEqual((summary["state"], code), ("waiting", 2))

    def test_names_differing_only_by_case_are_refused(self):
        b = self.fixture(test_batch.BatchTests, "test_auth_failure_pauses_whole_batch")
        b.raw["jobs"] = [{"name": "Wt"}, {"name": "wt"}]
        b.write()
        self.refused("batch.names_case", lambda: batch.load_batch(b.config))


class SpecialLipidTests(Base):
    def test_batch_accepts_only_with_the_explicit_option(self):
        b = self.fixture(test_batch.BatchTests, "test_auth_failure_pauses_whole_batch")
        membrane = {"upper": "NEWPC=1", "lower": "NEWPC=1"}
        for flag in (True, False):
            b.raw = {"version": 2, "defaults": {"protein": "p", "ligand": "l", "membrane": {**membrane, "allow_unknown_lipids": flag}}, "jobs": [{"name": "a"}]}
            b.write()
            if flag:
                batch.load_batch(b.config)
            else:
                self.refused("config.unknown_lipid", lambda: batch.load_batch(b.config))

    def test_final_acceptance_can_pass(self):
        a = self.fixture(test_acceptance.AcceptanceTests, "test_matching_final_leaflet_counts_and_ratios")
        a.write_coordinates(["NEWP"] * 4, ["NEWP"] * 4)
        result = test_acceptance.assess_acceptance(a.root, membrane={"upper": "NEWP=1", "lower": "NEWP=1", "allow_unknown_lipids": True})
        self.assertNotIn("catalog", str(result["checks"]["leaflets"].get("error")))


class ModelFilesTests(Base):
    def setUp(self):
        super().setUp()
        self.x = self.fixture(test_single_directory.SingleDirectoryTests, "test_publish_does_not_copy_archive_or_model")

    def test_finder_metadata_does_not_invalidate_a_model(self):
        (self.x.model / ".DS_Store").write_bytes(b"\0\0\0\1Bud1")
        self.assertEqual(managed._final_summary(self.x.run)["state"], "validated")
        (self.x.model / "extra.pdb").write_text("not from the archive\n")
        self.assertNotEqual(managed._final_summary(self.x.run).get("state"), "validated")

    def test_export_inside_owned_content_is_refused(self):
        self.refused("delivery.unsafe", lambda: delivery.export_run(self.x.run, to=self.x.model / "exported"))
        self.assertFalse((self.x.model / "exported").exists())


class WatchTests(Base):
    def watch(self, record):
        directory = self.root / "task/.charmm-gui"
        directory.mkdir(parents=True, exist_ok=True)
        os.close(workers.claim(directory))
        (directory / "run.lock").write_text(json.dumps(record))
        with contextlib.redirect_stderr(io.StringIO()) as error, contextlib.redirect_stdout(io.StringIO()):
            return background.watch(directory), error.getvalue()

    def test_lost_worker_is_not_success(self):
        code, error = self.watch({"pid": 1, "started_at": "2026-01-01T00:00:00+00:00"})
        self.assertEqual(code, 1)
        self.assertIn("jobs resume", error)

    def test_finished_and_idle_tasks_keep_their_codes(self):
        self.assertEqual(self.watch({"started_at": "2026-01-01T00:00:00+00:00", "finished_at": "2026-01-01T00:01:00+00:00", "exit_code": 0})[0], 0)
        self.assertEqual(self.watch({})[0], 0)


if __name__ == "__main__":
    unittest.main()
