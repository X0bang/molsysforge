"""molsysforge.client: Python calls reach the CLI's own entry points with identical arguments."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from molsysforge import client as api
from molsysforge.cli import parser
from molsysforge.store.auth import ToolError, atomic_json


class PythonAPITests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-python-api-")).resolve()
        environment = {key: value for key, value in os.environ.items()
                       if key not in ("MOLSYSFORGE_TOKEN", "MOLSYSFORGE_ACCOUNT")}
        environment.update(XDG_DATA_HOME=str(self.root / "data"), XDG_CONFIG_HOME=str(self.root / "config"))
        for context in (patch.dict(os.environ, environment, clear=True),
                        patch("pathlib.Path.home", return_value=self.root / "home"),
                        patch("requests.Session.request", side_effect=AssertionError("No network in unit tests"))):
            context.start()
            self.addCleanup(context.stop)
        self.task = self.root / "receptor-a"

    def started(self, call):
        seen = []

        def launch(args):
            seen.append(args)
            return {"directory": str(self.task / ".charmm-gui"), "state": "inputs_ready"}, 0
        with patch("molsysforge.pipeline.background.launch", side_effect=launch):
            task = call()
        return task, seen[0]

    def test_build_keywords_become_the_same_arguments_as_the_command_line(self):
        options = dict(protein="protein.pdb", ligand="bound.sdf", builder="web", size="length", upper="POPE:POPG=7:3",
                       lower="POPE:POPG=7:3", length=110, salt="CaCl2", engines=["gromacs", "openmm"], hmr=False,
                       wyf=True, temperature=310)
        task, args = self.started(lambda: api.Client(account="lab").build(name="receptor-a", **options))
        expected = parser().parse_args(["--account", "lab", "build", "--protein", "protein.pdb", "--ligand", "bound.sdf",
                                        "--builder", "web", "--size", "length", "--upper", "POPE:POPG=7:3", "--lower", "POPE:POPG=7:3",
                                        "--length", "110", "--salt", "CaCl2", "--engines", "gromacs,openmm", "--no-hmr", "--wyf",
                                        "--temperature", "310", "--name", "receptor-a"])
        for key, value in vars(expected).items():
            if key not in ("account", "token_file", "foreground"):
                self.assertEqual(getattr(args, key), value, key)
        self.assertEqual(args.account, "lab")
        self.assertTrue(str(args.token_file).endswith("accounts/lab/session.token"))
        self.assertFalse(args.foreground)
        self.assertEqual(task.root, self.task)
        self.assertEqual(task.last_result["state"], "inputs_ready")

    def test_bad_options_fail_in_python_terms_before_anything_runs(self):
        client = api.Client()
        with patch("molsysforge.pipeline.background.launch") as launch:
            with self.assertRaises(TypeError):
                client.build(protein="p.pdb", ligand="l.sdf", bogus=1)
            with self.assertRaises(TypeError):
                client.build(protein="p.pdb", ligand="l.sdf", wait_forever=True)
            with self.assertRaises(TypeError):
                client.build(protein="p.pdb", ligand="l.sdf", hmr="yes")
            with self.assertRaisesRegex(ValueError, "--salt"):
                client.build(protein="p.pdb", ligand="l.sdf", salt="LiCl")
            launch.assert_not_called()
        with self.assertRaises(ValueError):
            api.Client(account="lab", token_file="token")

    def test_cli_rules_still_apply_and_raise_the_cli_error(self):
        # A web-only option without builder=web is refused by the same check as the CLI.
        with patch("molsysforge.pipeline.managed.create_managed_build") as create, self.assertRaises(api.Error) as caught:
            api.Client().build(protein="p.pdb", ligand="l.sdf", hmr=True, dry_run=True)
        self.assertEqual(caught.exception.key, "config.web_only")
        self.assertIs(api.Error, ToolError)
        create.assert_not_called()

    def test_resume_continues_the_same_directory_without_starting_a_new_task(self):
        (self.task / ".charmm-gui").mkdir(parents=True)
        atomic_json(self.task / ".charmm-gui" / "full-run.json", {"schema_version": 2, "state": "membrane_built"})
        task = api.Task(api.Client(), self.task / ".charmm-gui")
        with patch("molsysforge.pipeline.background.launch", return_value=({"state": "membrane_built"}, 0)) as launch:
            task.resume(grompp=True)
        args = launch.call_args.args[0]
        self.assertEqual((args.command, args.directory, args.grompp), ("build-resume", self.task / ".charmm-gui", True))

    def test_wait_returns_the_final_status_and_times_out_without_stopping_the_task(self):
        task = api.Task(api.Client(), self.task / ".charmm-gui")
        states = iter([{"execution_summary": {"local_running": True}}, {"execution_summary": {"local_running": False}, "state": "validated"}])
        with patch.object(api.Task, "status", side_effect=lambda **_: next(states)), patch("time.sleep"):
            self.assertEqual(task.wait(poll=1)["state"], "validated")
        with patch.object(api.Task, "status", return_value={"execution_summary": {"local_running": True}}), \
                self.assertRaises(TimeoutError):
            task.wait(poll=1, timeout=0)

    def test_report_is_the_saved_validation_and_missing_reports_raise(self):
        directory = self.task / ".charmm-gui"
        (directory / "results").mkdir(parents=True)
        task = api.Task(api.Client(), directory)
        with patch("molsysforge.pipeline.managed.inspect_run", return_value={"state": "validated"}):
            with self.assertRaises(api.Error):
                task.report()
            (directory / "results" / "validation.json").write_text(json.dumps({"passed": True}))
            self.assertEqual(task.report(), {"passed": True})
        with patch("molsysforge.pipeline.managed.inspect_run", return_value={"validation_status": "stale_or_unreadable"}), \
                self.assertRaises(api.Error):
            task.report()
        self.assertIsNone(task.archive)


if __name__ == "__main__":
    unittest.main()
