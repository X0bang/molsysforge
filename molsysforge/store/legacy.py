"""Carry settings over from the project's former name, charmm-gui-cli.

Standard library only: the installer loads this file directly, before the
package and its dependencies are installed.
"""

import os
from pathlib import Path

OLD_NAME, NEW_NAME = "charmm-gui-cli", "molsysforge"
OLD_INSTALLER_MARKER = "charmm-gui-cli-user-install-v1"

# New environment variable -> the name it had before the rename.
LEGACY_ENVIRONMENT = {
    "MOLSYSFORGE_TOKEN": "CHARMMGUI_TOKEN",
    "MOLSYSFORGE_COOKIE_FILE": "CHARMMGUI_COOKIE_FILE",
    "MOLSYSFORGE_PASSWORD_COMMAND": "CHARMM_GUI_PASSWORD_COMMAND",
    "MOLSYSFORGE_ACCOUNT": "CHARMM_GUI_ACCOUNT",
    "MOLSYSFORGE_GET_RETRY_SECONDS": "CHARMM_GUI_GET_RETRY_SECONDS",
    "MOLSYSFORGE_LANG": "CHARMM_GUI_CLI_LANG",
    "MOLSYSFORGE_PYTHON": "CHARMM_GUI_PYTHON",
    "MOLSYSFORGE_INSTALL_ROOT": "CHARMM_GUI_INSTALL_ROOT",
    "MOLSYSFORGE_BIN_DIR": "CHARMM_GUI_BIN_DIR",
}


def adopt_environment(environ=None):
    """Accept the old variable names; a variable under the new name wins."""
    environ = os.environ if environ is None else environ
    adopted = []
    for new, old in LEGACY_ENVIRONMENT.items():
        if not environ.get(new) and environ.get(old):
            environ[new] = environ[old]
            adopted.append(old)
    return adopted


def legacy_directories(home=None, environ=None):
    """(old, new) pairs for the configuration and data directories."""
    environ = os.environ if environ is None else environ
    home = Path(home) if home is not None else Path.home()
    config = home / ".config"
    data = Path(environ.get("XDG_DATA_HOME") or home / ".local/share")
    return [(config / OLD_NAME, config / NEW_NAME), (data / OLD_NAME, data / NEW_NAME)]


def migrate_directories(home=None, environ=None):
    """Move pre-rename directories to the new name and leave a symlink behind.

    The symlink keeps an older installation, its logins and its task index
    working. A directory that already exists under the new name is never
    touched, and failures leave the old directory in place.
    """
    moved = []
    for old, new in legacy_directories(home, environ):
        try:
            if old.is_symlink() or not old.is_dir() or os.path.lexists(new):
                continue
            new.parent.mkdir(parents=True, exist_ok=True)
            os.rename(old, new)
        except OSError:
            continue  # Another process may have moved it first.
        try:
            os.symlink(new, old, target_is_directory=True)
        except OSError:
            pass
        moved.append((str(old), str(new)))
    return moved


def legacy_path(path):
    """The pre-rename spelling of a path inside the configuration directory."""
    text = str(Path(path).absolute())
    marker = os.sep + ".config" + os.sep + NEW_NAME + os.sep
    return text.replace(marker, os.sep + ".config" + os.sep + OLD_NAME + os.sep, 1)
