"""Canonical imports, command dispatch and layer boundaries."""

import ast
import contextlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

import yaml

from molsysforge.cli import main
from molsysforge.store.auth import ToolError, atomic_write
from test_client import archive_bytes, config, pdb, token
import test_managed_provenance as provenance

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "molsysforge"


def imports(path):
    package = ".".join(path.relative_to(ROOT).parts[:-1])
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = importlib.util.resolve_name("." * node.level + (node.module or ""), package) if node.level else node.module
            yield module
            yield from (module + "." + alias.name for alias in node.names)


class PackageArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-package-layers-")).resolve()

    def child(self, code):
        environment = dict(os.environ)
        for name in ("MOLSYSFORGE_TOKEN", "MOLSYSFORGE_PASSWORD_COMMAND", "MOLSYSFORGE_COOKIE_FILE"):
            environment.pop(name, None)
        environment.update(XDG_CONFIG_HOME=str(self.root / "config"), XDG_DATA_HOME=str(self.root / "data"))
        isolated = ("import os\nfrom pathlib import Path\nfrom unittest.mock import patch\n"
                    "with patch('pathlib.Path.home', return_value=Path(os.environ['XDG_CONFIG_HOME']).parent):\n"
                    + textwrap.indent(textwrap.dedent(code), "    "))
        result = subprocess.run([sys.executable, "-c", isolated], cwd=ROOT,
                                env=environment, capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_package_has_no_legacy_import_shims(self):
        # The pre-0.7 import aliases were removed in 0.12.0; only real modules remain at top level.
        self.assertFalse((PACKAGE / "_compat.py").exists())
        self.assertEqual(sorted(path.name for path in PACKAGE.glob("*.py")),
                         ["__init__.py", "__main__.py", "cli.py", "client.py", "mcp_server.py"])

    def test_commands_directory_contains_only_handlers(self):
        for path in (PACKAGE / "commands").glob("*.py"):
            if path.name == "__init__.py":
                continue
            with self.subTest(module=path.stem):
                handler = importlib.import_module("molsysforge.commands." + path.stem)
                self.assertTrue(callable(getattr(handler, "execute", None)))
                for node in ast.walk(ast.parse(path.read_text())):
                    if isinstance(node, ast.ImportFrom) and node.module in ("cli", "molsysforge.cli"):
                        self.assertEqual([alias.name for alias in node.names], ["emit"])

    def test_lower_layers_and_views_do_not_import_cli_or_handlers(self):
        for folder in ("pipeline", "store", "chem", "remote", "locales", "presentation"):
            for path in (PACKAGE / folder).glob("*.py"):
                for module in imports(path):
                    with self.subTest(path=path.relative_to(ROOT), module=module):
                        self.assertNotEqual(module, "molsysforge.cli")
                        self.assertFalse(module.startswith("molsysforge.commands"))

    def test_presentation_and_locale_modules_do_not_depend_on_orchestration(self):
        for folder in ("presentation", "locales"):
            for path in (PACKAGE / folder).glob("*.py"):
                for module in imports(path):
                    with self.subTest(path=path.relative_to(ROOT), module=module):
                        self.assertFalse(module.startswith(("molsysforge.pipeline", "molsysforge.remote")))

    def test_data_chemistry_and_http_modules_never_import_upper_layers(self):
        for folder in ("store", "chem", "remote"):
            for path in (PACKAGE / folder).glob("*.py"):
                for module in imports(path):
                    with self.subTest(path=path.relative_to(ROOT), module=module):
                        self.assertFalse(module.startswith(("molsysforge.pipeline", "molsysforge.commands", "molsysforge.cli")))

    def test_pure_storage_and_chemistry_work_when_upper_layers_are_unavailable(self):
        self.child('''
            import importlib, importlib.abc, json, pathlib, sys, tempfile
            class NoUpperLayers(importlib.abc.MetaPathFinder):
                def find_spec(self, fullname, path=None, target=None):
                    if fullname.startswith(("molsysforge.pipeline", "molsysforge.commands", "molsysforge.cli")):
                        raise AssertionError("Upward dependency: " + fullname)
            sys.meta_path.insert(0, NoUpperLayers())
            for name in ("store.tasks", "store.workers", "store.result_files", "store.run_manifest",
                         "store.provenance", "store.configuration", "chem.inputs", "chem.precheck",
                         "chem.pose_validation", "chem.preview", "remote.api", "remote.reconcile"):
                importlib.import_module("molsysforge." + name)
            from molsysforge.store.tasks import _new_json, _read_json, remember_run, resolve_run, list_records
            from molsysforge.store.locking import run_lock
            from molsysforge.store.workers import claim, metadata
            import os
            root=pathlib.Path(tempfile.mkdtemp(prefix="cgui-pure-store-")).resolve()
            _new_json(root/"full-run.json", {"schema_version":2,"state":"inputs_ready"})
            remember_run(root)
            assert resolve_run(None)==root
            assert len(list_records())==1
            with run_lock(root):
                assert _read_json(root/"full-run.json")["state"]=="inputs_ready"
            fd=claim(root)
            try: assert metadata(root)["running"]
            finally: os.close(fd)
            assert not metadata(root)["running"]
        ''')

    def test_all_modules_import_and_readonly_cli_work_without_network(self):
        output = self.child('''
            import contextlib, importlib, importlib.abc, io, json, pkgutil, sys
            from unittest.mock import patch
            import molsysforge
            with patch("requests.Session.request", side_effect=AssertionError("No network in import/readonly smoke")):
                for item in pkgutil.walk_packages(molsysforge.__path__, "molsysforge."):
                    if item.name != "molsysforge.__main__":
                        importlib.import_module(item.name)
                from molsysforge.cli import main
                for language in ("zh", "en"):
                    for args in (["doctor"], ["jobs", "list"]):
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                            result = main(["--lang", language, "--json", "--token-file", str(Path(os.environ["XDG_CONFIG_HOME"])/"missing.token"), *args])
                        assert result in (0, 2), stderr.getvalue()
                        assert isinstance(json.loads(stdout.getvalue()), dict), stdout.getvalue()
            print("all modules import and bilingual readonly commands run")
        ''')
        self.assertIn("readonly commands run", output)

    def test_shared_lock_and_yaml_loader_preserve_public_objects_and_semantics(self):
        from molsysforge.pipeline import config as configuration, workflow
        from molsysforge.store.configuration import UniqueLoader
        from molsysforge.store.locking import now, run_lock
        self.assertIs(workflow.run_lock, run_lock)
        self.assertIs(workflow.now, now)
        self.assertIs(configuration.UniqueLoader, UniqueLoader)
        with run_lock(self.root):
            with self.assertRaises(ToolError) as error:
                with workflow.run_lock(self.root):
                    self.fail("The same task must stay locked")
        self.assertEqual(error.exception.category, "lock_busy")
        with run_lock(self.root):
            pass
        with self.assertRaises(ToolError):
            yaml.load("same: 1\nsame: 2\n", Loader=configuration.UniqueLoader)

    def test_readonly_inspect_and_plan_dispatch_use_actual_implementations(self):
        archive, path = self.root / "model.tgz", self.root / "plan.yaml"
        archive.write_bytes(archive_bytes({"step5_assembly.pdb": pdb("LIG")}))
        atomic_write(path, yaml.safe_dump(config()))
        for language in ("zh", "en"):
            for args, expected_key in ((["inspect", str(archive), "--ligand", "LIG"], "passed"),
                                       (["plan", str(path)], "ready_to_submit")):
                stdout, stderr = io.StringIO(), io.StringIO()
                with self.subTest(args=args, language=language), contextlib.redirect_stdout(stdout), \
                        contextlib.redirect_stderr(stderr), patch("requests.Session.request", side_effect=AssertionError("No POST or GET")):
                    code = main(["--lang", language, "--json", *args])
                self.assertEqual(code, 0, stderr.getvalue())
                self.assertTrue(json.loads(stdout.getvalue())[expected_key])

    def test_readonly_authenticated_status_dispatch_never_posts(self):
        from molsysforge.remote.api import Client
        session = self.root / "test.token"
        atomic_write(session, token())
        for language in ("zh", "en"):
            for args in (["auth", "--jobid", "234"], ["status", "234"], ["status", "234", "--diagnostic"]):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
                        patch("requests.Session.request", side_effect=AssertionError("No network")), \
                        patch.object(Client, "status", return_value={"jobid": "234", "status": "done", "hasTarFile": True}) as query:
                    code = main(["--lang", language, "--json", "--token-file", str(session), *args])
                self.assertEqual(code, 0, stderr.getvalue())
                query.assert_called_once_with("234")
                self.assertIsInstance(json.loads(stdout.getvalue()), dict)

    def test_completed_status_and_report_dispatch_are_local_and_nonmutating(self):
        fixture = provenance.ManagedProvenanceTests()
        fixture.setUp()
        fixture.publish_report()
        manifest = fixture.run / "full-run.json"
        before = manifest.read_bytes()
        for language in ("zh", "en"):
            for command in ("status", "report"):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
                        patch("requests.Session.request", side_effect=AssertionError("No remote calls")):
                    code = main(["--lang", language, "--json", "jobs", command, str(fixture.run)])
                self.assertEqual(code, 0, stderr.getvalue())
                self.assertIsInstance(json.loads(stdout.getvalue()), dict)
        self.assertEqual(manifest.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
