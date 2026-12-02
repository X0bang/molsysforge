"""Freeze prepared upload files when a task is created, for every build kind."""

import hashlib
from pathlib import Path
import shlex

from ..store.auth import ToolError, atomic_json
from ..store.layout import task_root
from ..store.paths import read_value

NAME = "input-files-seal.json"


def _hashes(manifest):
    files = {name: Path(path) for name, path in manifest["inputs"]["files"].items()}
    prepared = manifest["inputs"].get("manifest")
    for group in (prepared.get("chemistry_groups") if isinstance(prepared, dict) else None) or []:
        if isinstance(group, dict) and isinstance(group.get("sdf"), str):
            files["group:" + str(group.get("resname"))] = Path(group["sdf"])
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())}


def seal(directory, manifest):
    """Record digests before the first task save; never replaces a seal."""
    path = Path(directory) / NAME
    if path.exists():
        return verify(directory, manifest)
    atomic_json(path, {"version": 1, "files_sha256": _hashes(manifest)})
    manifest["input_files_sealed"] = True


def verify(directory, manifest):
    """Refuse changed or missing sealed inputs; older tasks have no seal."""
    path = Path(directory) / NAME
    if not manifest.get("input_files_sealed") and not path.exists():
        return
    try:
        saved = read_value(path)
        if path.is_symlink() or saved.get("version") != 1 or saved.get("files_sha256") != _hashes(manifest):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ToolError(key="build.inputs_changed", category="input_changed",
                        next_step=shlex.join(["charmm-gui-cli", "jobs", "status", str(task_root(directory))])) from None
