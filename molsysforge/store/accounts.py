"""Local view of saved CHARMM-GUI accounts; reads files only, never the network."""

import json
import os
from pathlib import Path

from .auth import (ACCOUNT_ENV, ACCOUNT_NAME, account_token_path, config_directory, read_current_account,
                   token_info, normalize_token, ToolError)


def mask_email(email):
    """Show enough to recognise an account in a screenshot, not the whole address."""
    if not isinstance(email, str) or "@" not in email:
        return None
    local, _, domain = email.partition("@")
    shown = local[:3] if len(local) > 3 else local[:1]
    return shown + "***@" + domain


def _email(token_path):
    record = token_path.with_name(token_path.name + ".account.json")
    try:
        value = json.loads(record.read_text(encoding="utf-8"))
        return value.get("email") if isinstance(value, dict) else None
    except (OSError, ValueError, UnicodeError):
        return None


def describe(name):
    path = account_token_path(name)
    entry = {"name": name, "token_file": str(path), "email": mask_email(_email(path))}
    try:
        raw = path.read_text(encoding="utf-8")
        token, _ = normalize_token(raw)
        info = token_info(token)
        entry.update(state="expired" if info["expired"] else "valid", remaining_seconds=info["remaining_seconds"])
    except FileNotFoundError:
        entry.update(state="missing", remaining_seconds=None)
    except (OSError, UnicodeError, ToolError):
        entry.update(state="invalid", remaining_seconds=None)
    return entry


def names():
    found = ["default"]
    directory = config_directory() / "accounts"
    if directory.is_dir() and not directory.is_symlink():
        for child in sorted(directory.iterdir()):
            if child.is_dir() and not child.is_symlink() and ACCOUNT_NAME.fullmatch(child.name) and child.name != "default" \
                    and (child / "session.token").is_file():
                found.append(child.name)
    return found


def list_accounts(environ=None):
    environ = os.environ if environ is None else environ
    current = read_current_account()
    accounts = [describe(name) for name in names()]
    if current not in [entry["name"] for entry in accounts]:
        accounts.append(describe(current))
    for entry in accounts:
        entry["current"] = entry["name"] == current
    result = {"current": current, "accounts": accounts}
    overrides = [name for name in (ACCOUNT_ENV, "MOLSYSFORGE_TOKEN") if environ.get(name)]
    if overrides:
        result["environment_overrides"] = overrides
    return result
