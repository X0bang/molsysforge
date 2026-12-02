"""Carrying settings over from the former name, charmm-gui-cli."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from molsysforge.store import legacy


class EnvironmentTests(unittest.TestCase):
    def test_old_names_are_adopted_and_new_names_win(self):
        environ = {"CHARMMGUI_TOKEN": "/old/token", "CHARMM_GUI_CLI_LANG": "en", "MOLSYSFORGE_LANG": "zh",
                   "CHARMM_GUI_INSTALL_ROOT": "/old/root"}
        adopted = legacy.adopt_environment(environ)
        self.assertEqual(environ["MOLSYSFORGE_TOKEN"], "/old/token")
        self.assertEqual(environ["MOLSYSFORGE_LANG"], "zh")
        self.assertEqual(environ["MOLSYSFORGE_INSTALL_ROOT"], "/old/root")
        self.assertEqual(sorted(adopted), ["CHARMMGUI_TOKEN", "CHARMM_GUI_INSTALL_ROOT"])

    def test_every_new_name_has_the_project_prefix(self):
        for new, old in legacy.LEGACY_ENVIRONMENT.items():
            self.assertTrue(new.startswith("MOLSYSFORGE_"), new)
            self.assertTrue(old.startswith("CHARMM"), old)


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="molsysforge-legacy-")).resolve()
        self.environ = {}

    def test_old_directories_move_and_leave_links(self):
        config, data = self.home / ".config/charmm-gui-cli", self.home / ".local/share/charmm-gui-cli"
        for directory in (config, data):
            directory.mkdir(parents=True)
            (directory / "marker.txt").write_text(directory.name)
        moved = legacy.migrate_directories(self.home, self.environ)
        self.assertEqual(len(moved), 2)
        for old, new in ((config, self.home / ".config/molsysforge"), (data, self.home / ".local/share/molsysforge")):
            self.assertTrue(new.is_dir() and not new.is_symlink())
            self.assertTrue(old.is_symlink())
            self.assertEqual(old.resolve(), new)
            self.assertEqual((old / "marker.txt").read_text(), "charmm-gui-cli")
        self.assertEqual(legacy.migrate_directories(self.home, self.environ), [])

    def test_existing_new_directory_is_never_replaced(self):
        old, new = self.home / ".config/charmm-gui-cli", self.home / ".config/molsysforge"
        old.mkdir(parents=True)
        new.mkdir(parents=True)
        (new / "keep.txt").write_text("new")
        self.assertEqual(legacy.migrate_directories(self.home, self.environ), [])
        self.assertTrue(old.is_dir() and not old.is_symlink())
        self.assertEqual((new / "keep.txt").read_text(), "new")

    def test_data_directory_follows_xdg_data_home(self):
        xdg = self.home / "xdg"
        (xdg / "charmm-gui-cli").mkdir(parents=True)
        legacy.migrate_directories(self.home, {"XDG_DATA_HOME": str(xdg)})
        self.assertTrue((xdg / "molsysforge").is_dir())
        self.assertTrue((xdg / "charmm-gui-cli").is_symlink())

    def test_legacy_path_maps_only_the_configuration_directory(self):
        path = self.home / ".config/molsysforge/session.token"
        self.assertEqual(legacy.legacy_path(path), str(self.home / ".config/charmm-gui-cli/session.token"))
        other = self.home / "elsewhere/session.token"
        self.assertEqual(legacy.legacy_path(other), str(other))

    def test_main_does_not_migrate_but_the_console_entry_point_does(self):
        (self.home / ".config/charmm-gui-cli").mkdir(parents=True)
        from molsysforge import cli
        with patch("pathlib.Path.home", return_value=self.home), patch.dict(os.environ, {}, clear=True), \
                patch.object(cli, "main", return_value=0) as main:
            self.assertEqual(cli.run(), 0)
        main.assert_called_once_with()
        self.assertTrue((self.home / ".config/molsysforge").is_dir())


class InstallerTests(unittest.TestCase):
    def test_installer_accepts_releases_installed_under_the_former_name(self):
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        sys.path.insert(0, str(scripts))
        self.addCleanup(sys.path.remove, str(scripts))
        spec = importlib.util.spec_from_file_location("_install_user_fixture", scripts / "install_user.py")
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        root = Path(tempfile.mkdtemp(prefix="molsysforge-installer-")).resolve()
        prefix, bin_dir = root / "share/molsysforge", root / "bin"
        release = prefix / "releases/0.8.11-old"
        (release / "venv/bin").mkdir(parents=True)
        (release / "venv/bin/charmm-gui-cli").write_text("#!/bin/sh\n")
        bin_dir.mkdir()
        link = bin_dir / "charmm-gui-cli"
        link.symlink_to(release / "venv/bin/charmm-gui-cli")
        for name, expected in (("charmm-gui-cli-user-install-v1", True), ("molsysforge-user-install-v1", True),
                               ("someone-else", False)):
            (release / "install.json").write_text(json.dumps({"installer": name, "status": "ready"}))
            self.assertEqual(installer.owned_link(link, prefix), expected, name)


if __name__ == "__main__":
    unittest.main()
