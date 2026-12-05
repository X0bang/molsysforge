"""High-level user workflow tests; transport is always disabled."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from molsysforge.store.auth import ToolError, atomic_json
from molsysforge.cli import main
import os


def setUpModule():
    # Account slots and the task index live under XDG_DATA_HOME; keep them out
    # of the developer's real data directory.
    global _data_home
    _data_home = patch.dict(os.environ, {"XDG_DATA_HOME": tempfile.mkdtemp(prefix="cgui-xdg-")})
    _data_home.start()


def tearDownModule():
    _data_home.stop()


class BuildCommandTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-build-command-test-")).resolve()
        self.run = self.root / "run"
        self.cookies = self.root / "session.cookies.json"
        atomic_json(self.cookies, {"cookies": []})
        self.stack = contextlib.ExitStack()
        self.stack.enter_context(patch("requests.Session.request", side_effect=AssertionError("No network in unit tests")))
        self.token = self.stack.enter_context(patch("molsysforge.pipeline.build_command.load_token", return_value=("test-token", str(self.root / "session.token"))))
        self.preview = self.stack.enter_context(patch("molsysforge.pipeline.preview.preview_run", return_value={"status": "generated"}, create=True))

    def tearDown(self):
        self.stack.close()

    def call(self, arguments):
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            code = main(["--foreground", *arguments])
        return code, json.loads(output.getvalue()) if output.getvalue() else None, error.getvalue()

    def test_top_help_guides_user_before_advanced_commands(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as error:
            main(["-h"])
        self.assertEqual(error.exception.code, 0)
        for command in ("molsysforge login", "--complex complex.pdb", "--protein protein.pdb", "jobs resume", "--help-all"):
            self.assertIn(command, output.getvalue())
        self.assertNotIn("--no-wait", output.getvalue())
        self.token.assert_not_called()

    def test_missing_inputs_has_actionable_error_without_authentication(self):
        code, _, errors = self.call(["build"])
        self.assertEqual(code, 2)
        self.assertIn("--protein", errors)
        self.assertIn("molsysforge check --protein", errors)
        self.assertIn("--ligand", errors)
        self.token.assert_not_called()

    def test_dry_run_does_not_login_or_submit_and_propagates_model_options(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run) as create, \
                patch("molsysforge.pipeline.full_build.advance") as advance:
            code, result, _ = self.call(["build", "--complex", "bound.pdb", "--accept-conect-bond-orders",
                                        "--salt", "KCl", "--salt-concentration", "0.1", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertFalse(result["server_submitted"])
        self.assertEqual(create.call_args.kwargs["ions"], {"type": "KCl", "concentration_M": 0.1})
        self.assertTrue(create.call_args.kwargs["accept_conect_bond_orders"])
        advance.assert_not_called()
        self.token.assert_not_called()

    def test_web_builder_flags_become_the_same_config_keys_as_yaml(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run) as create, \
                patch("molsysforge.pipeline.full_build.advance") as advance:
            code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--builder", "web",
                                        "--size", "length", "--upper", "POPE:POPG=7:3", "--lower", "POPE:POPG=7:3", "--length", "110",
                                        "--salt", "CaCl2", "--ion-placement", "monte_carlo", "--force-field", "c36",
                                        "--engines", "gromacs, openmm", "--no-hmr", "--wyf", "--temperature", "310", "--dry-run"])
        self.assertEqual(code, 0, error)
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["builder"], "web")
        self.assertEqual(kwargs["membrane"], {"size": "length", "upper": "POPE:POPG=7:3", "lower": "POPE:POPG=7:3", "length_A": 110.0})
        self.assertEqual(kwargs["ions"], {"type": "CaCl2", "placement": "monte_carlo"})
        self.assertEqual(kwargs["simulation"], {"force_field": "c36", "engines": ["gromacs", "openmm"], "hmr": False,
                                                "wyf": True, "temperature_K": 310.0})
        advance.assert_not_called()

    def test_step_four_and_six_flags_map_to_config_keys(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run) as create, \
                patch("molsysforge.pipeline.full_build.advance"):
            code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--builder", "web",
                                        "--size", "counts", "--upper", "POPC=100", "--lower", "POPC=100",
                                        "--salts", "KCl=0.15, ZN2:SO4=0.01", "--lipid-method", "insertion", "--no-penetration-check",
                                        "--force-field", "amber", "--amber-protein", "FF14SB", "--amber-12-6-4",
                                        "--engines", "amber,gromacs", "--pme-grid", "96,96,100", "--dry-run"])
        self.assertEqual(code, 0, error)
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["ions"], {"salts": [{"type": "KCl", "concentration_M": 0.15, "neutralizing": True},
                                                    {"cation": "ZN2", "anion": "SO4", "concentration_M": 0.01}]})
        self.assertEqual((kwargs["membrane"]["method"], kwargs["membrane"]["check_penetration"]), ("insertion", False))
        self.assertEqual(kwargs["simulation"], {"force_field": "amber", "engines": ["amber", "gromacs"], "pme_grid": [96, 96, 100],
                                                "amber": {"protein": "FF14SB", "ion_12_6_4": True}})
        for arguments, key in ((["--salts", "KCl"], "config.salts_flag"), (["--salts", "POT=0.1"], "config.salts_flag"),
                               (["--pme-grid", "96,x,100"], "config.pme_grid")):
            with self.subTest(arguments=arguments), patch("molsysforge.pipeline.managed.create_managed_build") as create:
                code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--builder", "web",
                                            "--size", "counts", *arguments, "--dry-run"])
                self.assertEqual(code, 2, error)
                create.assert_not_called()
        for arguments in (["--salts", "KCl=0.1"], ["--charmm-p21"], ["--amber-protein", "FF14SB"]):
            with self.subTest(arguments=arguments):
                code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", *arguments, "--dry-run"])
                self.assertEqual(code, 2)
                self.assertIn(arguments[0], error)

    def test_step_two_and_three_flags_map_to_config_keys(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run) as create, \
                patch("molsysforge.pipeline.full_build.advance"):
            code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--builder", "web",
                                        "--size", "counts", "--upper", "POPC=100", "--lower", "POPC:CHL1=80:20",
                                        "--align", "vector", "--align-vector", "PROA:23, PROA:250", "--rotate-x", "5",
                                        "--translate-z", "-1.5", "--flip", "--pore-water", "cylinder", "--pore-radius", "8",
                                        "--box", "hexagonal", "--nhydration", "40", "--xy-projection", "upper",
                                        "--optimized-dag-charges", "--lipid-areas", "CHL1=40", "--dry-run"])
        self.assertEqual(code, 0, error)
        membrane = create.call_args.kwargs["membrane"]
        self.assertEqual(membrane["orientation"], {"method": "vector", "vector": ["PROA:23", "PROA:250"], "rotate_x_deg": 5.0,
                                                   "translate_z_A": -1.5, "flip": True, "pore_water": "cylinder", "pore_radius_A": 8.0})
        self.assertEqual([membrane[key] for key in ("box", "hydration_number", "protein_projection", "optimized_dag_charges", "lipid_areas")],
                         ["hexagonal", 40, ["upper"], True, {"CHL1": 40.0}])
        code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--builder", "web", "--size", "counts",
                                    "--orientation", "ppm", "--align", "principal_axis", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("--align", error)

    def test_web_only_flags_and_margin_are_refused_on_the_wrong_builder(self):
        for arguments, name in ((["--size", "counts"], "--size"), (["--hmr"], "--hmr"), (["--salt", "MgCl2"], "--salt=MgCl2"),
                                (["--builder", "web", "--margin", "20"], "--margin")):
            with self.subTest(arguments=arguments), patch("molsysforge.pipeline.managed.create_managed_build") as create:
                code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", *arguments, "--dry-run"])
                self.assertEqual(code, 2)
                self.assertIn(name, error)
                create.assert_not_called()
        code, _, error = self.call(["build", "--complex", "bound.pdb", "--components", "c.yaml", "--builder", "web", "--dry-run"])
        self.assertEqual(code, 2)
        code, _, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--wyf"])  # no --dry-run
        self.assertEqual(code, 2)
        self.assertIn("--wyf", error)
        self.token.assert_not_called()

    def test_direct_completed_build_automatically_validates(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "ligands_present"}) as advance, \
                patch("molsysforge.pipeline.managed.finalize_managed_build", return_value={"passed": True, "checks": {}}) as finalize, \
                patch("molsysforge.pipeline.build_command.shutil.which", return_value=None):
            code, result, _ = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf"])
        self.assertEqual(code, 0)
        self.assertTrue(advance.call_args.kwargs["wait"])
        self.assertEqual(result["state"], "validated")
        self.assertFalse(result["gromacs_compiled"])
        self.assertIn("not run", result["gromacs_note"])
        finalize.assert_called_once_with(self.run, grompp=False, gmx="gmx")

    def test_no_wait_does_not_mislabel_pending_as_complete(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "preparation_running"}) as advance, \
                patch("molsysforge.pipeline.managed.finalize_managed_build") as finalize:
            code, result, _ = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf", "--no-wait"])
        self.assertEqual(code, 0)
        self.assertFalse(advance.call_args.kwargs["wait"])
        self.assertEqual(result["state"], "preparation_running")
        finalize.assert_not_called()

    def test_reused_preparation_needs_api_token_but_no_cookie(self):
        self.run.mkdir()
        atomic_json(self.run / "full-run.json", {"schema_version": 2, "state": "prepared_reused", "reused_preparation": {"certificate": "mocked"}})
        with patch("molsysforge.pipeline.build_command.resolve_cookie_path", return_value=self.root / "missing.cookies"), \
                patch("molsysforge.remote.web.WebClient", side_effect=AssertionError("No website session")), \
                patch("molsysforge.store.tasks.remember_run"), patch("molsysforge.store.tasks.record_recovery"), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "bilayer_submitted"}) as advance:
            code, result, error = self.call(["build-resume", str(self.run), "--no-wait"])
        self.assertEqual(code, 0, error)
        self.token.assert_called_once()
        self.assertIsNone(advance.call_args.args[1])

    def test_preview_failure_does_not_invalidate_model_acceptance(self):
        self.preview.side_effect = ToolError("Preview conversion unavailable")
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "ligands_present"}), \
                patch("molsysforge.pipeline.managed.finalize_managed_build", return_value={"passed": True, "checks": {}}):
            code, result, error = self.call(["build", "--protein", "protein.pdb", "--ligand", "bound.sdf"])
        self.assertEqual(code, 0, error)
        self.assertEqual(result["state"], "validated")
        self.assertEqual(result["preview"]["status"], "failed")

    def test_no_preview_disables_optional_generation(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "ligands_present"}), \
                patch("molsysforge.pipeline.managed.finalize_managed_build", return_value={"passed": True, "checks": {}}):
            code, result, error = self.call(["build", "--protein", "p.pdb", "--ligand", "l.sdf", "--no-preview"])
        self.assertEqual(code, 0, error)
        self.preview.assert_not_called()
        self.assertEqual(result["preview"]["status"], "disabled")

    def test_components_dry_run_uses_component_builder_without_auth(self):
        with patch("molsysforge.pipeline.managed.create_component_build", return_value=self.run) as create, \
                patch("molsysforge.pipeline.managed.create_managed_build") as single:
            code, result, error = self.call(["build", "--complex", "complex.pdb", "--components", "components.yaml",
                                             "--salt", "KCl", "--salt-concentration", "0.1", "--dry-run"])
        self.assertEqual(code, 0, error)
        self.assertFalse(result["server_submitted"])
        self.assertEqual(create.call_args.kwargs["components_config"], Path("components.yaml"))
        self.assertEqual(create.call_args.kwargs["complex_pdb"], Path("complex.pdb"))
        self.assertEqual(create.call_args.kwargs["ions"]["concentration_M"], 0.1)
        single.assert_not_called()
        self.token.assert_not_called()

    def test_component_conflicts_rejected_before_auth(self):
        cases = (["--components", "c.yaml"],
                 ["--complex", "complex.pdb", "--components", "c.yaml", "--ligand", "ligand.sdf"],
                 ["--complex", "complex.pdb", "--components", "c.yaml", "--ligand-resname", "LIG"],
                 ["--complex", "complex.pdb", "--components", "c.yaml", "--accept-conect-bond-orders"],
                 ["system.yaml", "--components", "c.yaml"])
        for arguments in cases:
            with self.subTest(arguments=arguments):
                code, result, error = self.call(["build", *arguments, "--dry-run"])
                self.assertEqual(code, 2)
                self.assertTrue("components" in error or "not both" in error or "不能混用" in error)
        self.token.assert_not_called()

    def test_yaml_and_direct_flags_are_not_silently_mixed(self):
        code, _, error = self.call(["build", "system.yaml", "--salt", "NaCl"])
        self.assertEqual(code, 2)
        self.assertTrue("not both" in error or "不能混用" in error)
        self.token.assert_not_called()

    def test_resume_without_path_uses_latest(self):
        with patch("molsysforge.pipeline.managed.latest_run", return_value=self.run) as latest, \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "running"}) as advance:
            code, _, _ = self.call(["build-resume", "--no-wait"])
        self.assertEqual(code, 0)
        latest.assert_called_once()
        self.assertEqual(advance.call_args.args[0], self.run)

    def test_explicit_grompp_missing_executable_fails_before_login(self):
        for language, text in (('en', 'No job was submitted'), ('zh', '本次未提交任务')):
            with patch("molsysforge.pipeline.build_command.shutil.which", return_value=None):
                code, _, error = self.call(['--lang', language, "build", "--protein", "p.pdb", "--ligand", "l.sdf", "--grompp"])
            self.assertEqual(code, 2)
            self.assertIn(text, error)
            self.assertIn('molsysforge doctor', error)
        self.token.assert_not_called()

    def test_failed_final_validation_is_nonzero(self):
        with patch("molsysforge.pipeline.managed.create_managed_build", return_value=self.run), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "ligands_present"}), \
                patch("molsysforge.pipeline.managed.finalize_managed_build", return_value={"passed": False, "checks": {}}):
            code, result, _ = self.call(["build", "--protein", "p.pdb", "--ligand", "l.sdf", "--no-grompp"])
        self.assertEqual(code, 2)
        self.assertEqual(result["state"], "validation_failed")


if __name__ == "__main__":
    unittest.main()
