"""Python functions over molsysforge, for scripts and notebooks.

    from molsysforge.client import Client

    client = Client(account="lab")
    task = client.build(protein="protein.pdb", ligand="bound.sdf", name="receptor-a",
                        builder="web", size="counts", upper="POPE:POPG=177:76", lower="POPE:POPG=168:72")
    task.wait()
    report = task.report()

Every call goes through the same entry points as the command line: options are
parsed by the CLI's own argument definitions, so names, defaults and validation
are identical (``build(salt_concentration=0.1)`` is ``--salt-concentration 0.1``),
and the same safeguards apply: sealed inputs, the per-account task limit, the
background worker, and never resending a modeling request whose outcome is
unknown. Results are the dictionaries that ``--json`` prints. Failures raise
:class:`Error` (the CLI's ToolError) with ``key``, ``category`` and ``next_step``.

The API is experimental: its functions may change before 1.0.
"""

import argparse
import contextlib
import io
import json
from pathlib import Path
import time

from .store.auth import ToolError

Error = ToolError

# Options the client controls itself, never passed through **options.
_RESERVED = {"wait", "foreground", "json", "lang", "account", "token_file", "help_all", "version", "config",
             "name", "out", "dry_run"}
_ALIASES = {"complex": "complex_pdb"}


def _subparser(root, command):
    for action in root._actions:
        if isinstance(action, argparse._SubParsersAction) and command in action.choices:
            return action.choices[command]
    raise ValueError(f"Unknown molsysforge command: {command}")


def _flags(command, options):
    """Translate keyword options into this command's own CLI flags ("jobs resume": a subcommand)."""
    from .cli import parser
    found = parser()
    for part in command.split():
        found = _subparser(found, part)
    actions = {action.dest: action for action in found._actions if action.option_strings}
    command = command.split()[-1]
    argv = []
    for key, value in options.items():
        key = _ALIASES.get(key, key)
        if value is None:
            continue
        action = actions.get(key)
        if action is None or key in _RESERVED:
            raise TypeError(f"{command}() got an unexpected option {key!r}")
        flag = next(option for option in action.option_strings if option.startswith("--") and not option.startswith("--no-"))
        if isinstance(action, argparse.BooleanOptionalAction):
            if not isinstance(value, bool):
                raise TypeError(f"{key} must be True or False")
            argv.append(flag if value else "--no-" + flag[2:])
        elif action.nargs == 0:
            if value is not True:
                raise TypeError(f"{key} only accepts True")
            argv.append(flag)
        else:
            if isinstance(value, (list, tuple)):
                value = ",".join(str(item) for item in value)
            argv += [flag, str(value)]
    return argv


class Client:
    """One account (or token file) and output language for all calls."""

    def __init__(self, *, account=None, token_file=None, language=None):
        if account is not None and token_file is not None:
            raise ValueError("Give account or token_file, not both.")
        self.account, self.token_file, self.language = account, token_file, language

    def _args(self, argv):
        """Parse exactly as `molsysforge ...` would, then select the account."""
        from .cli import parser
        from .locales.i18n import set_language
        from .store.auth import apply_account
        set_language(self.language)
        prefix = (["--account", self.account] if self.account is not None else
                  ["--token-file", str(self.token_file)] if self.token_file is not None else [])
        errors = io.StringIO()
        try:
            with contextlib.redirect_stderr(errors):
                args = parser().parse_args([*prefix, *argv])
        except SystemExit:
            # argparse's message without the usage block (its first, indented lines).
            lines = errors.getvalue().strip().splitlines()
            while lines and (lines[0].startswith("usage:") or lines[0].startswith(" ")):
                lines.pop(0)
            raise ValueError("\n".join(lines) or "Invalid options.") from None
        apply_account(args)
        return args

    # -- local -------------------------------------------------------------
    def check(self, *, name=None, out=None, **options):
        """Check inputs locally (`molsysforge check`); no account or website is used.

        Returns the full check report. With ``name`` the check is kept as a task
        that ``build(from_check=name)`` can continue.
        """
        args = self._args(["check", *_flags("check", options),
                           *(["--name", name] if name else []), *(["--out", str(out)] if out else []), "--no-preview"])
        from .chem.residues import options_from_args
        values = dict(protein=args.protein, ligand=args.ligand, complex_pdb=args.complex_pdb, components=args.components,
                      ligand_resname=args.ligand_resname, ligand_smiles=args.ligand_smiles,
                      accept_conect_bond_orders=args.accept_conect_bond_orders, hydrogens=args.hydrogens,
                      input_options=options_from_args(args))
        if name:
            from .pipeline.checked_inputs import create
            return create(name=name, output=args.out, preview=False, **values)
        from .chem.precheck import check_inputs
        from .chem.preview import new_preview_path
        return check_inputs(out=args.out or new_preview_path("checks"), **values)

    # -- tasks -------------------------------------------------------------
    def build(self, config=None, *, name=None, out=None, wait=False, dry_run=False, **options):
        """Start a build (`molsysforge build`) and return its :class:`Task`.

        ``config`` is a version-2 YAML file; otherwise give the inputs and model
        options as keywords (``protein``, ``ligand``, ``complex``, ``upper``,
        ``salt``, ``builder="web"``, ``size``, ``hmr`` ...). With ``wait=False``
        (default) local checks run now and modeling continues in a background
        worker; with ``wait=True`` the call returns only after final validation.
        """
        argv = ["build", *([str(config)] if config is not None else []), *_flags("build", options),
                *(["--name", name] if name else []), *(["--out", str(out)] if out else []),
                *(["--dry-run"] if dry_run else [])]
        return self._start(self._args(argv), wait or dry_run)

    def task(self, target):
        """A task by its name or directory."""
        from .store.tasks import resolve_run
        return Task(self, resolve_run(target))

    def tasks(self):
        """All locally recorded tasks (`molsysforge jobs list`)."""
        from .pipeline.managed import list_runs
        return list_runs()

    def _start(self, args, foreground):
        args._managed_cli = True
        args.foreground = foreground
        from .pipeline.build_command import execute
        from .pipeline.background import launch
        result, code = execute(args) if foreground else launch(args)
        task = Task(self, Path(result["directory"]))
        task.last_result, task.last_code = result, code
        return task


class Task:
    """One build task directory; every method reads or resumes that task only."""

    def __init__(self, client, directory):
        from .store.layout import task_root
        self.client, self.directory = client, Path(directory)
        self.root = task_root(self.directory)
        self.last_result, self.last_code = None, None

    def __repr__(self):
        return f"Task({str(self.root)!r})"

    @property
    def name(self):
        from .store.tasks import _job_metadata
        return _job_metadata(self.directory).get("name")

    def status(self, *, remote_check=False):
        """Local status (`jobs status`); ``remote_check`` adds a read-only API query."""
        from .pipeline.managed import inspect_run
        token_file = self.client._args(["jobs", "status", str(self.root)]).token_file if remote_check else None
        return inspect_run(self.directory, remote_check=remote_check, token_file=token_file)

    def resume(self, *, wait=False, **options):
        """Continue this task (`jobs resume`); a recorded submission is never sent again."""
        args = self.client._args(["jobs", "resume", str(self.root), *_flags("jobs resume", options)])
        from .pipeline.build_command import execute
        from .pipeline.background import launch
        args.directory, args.command, args.foreground = self.directory, "build-resume", wait
        result, code = execute(args) if wait else launch(args)
        self.last_result, self.last_code = result, code
        return result

    def wait(self, *, poll=60, timeout=None):
        """Block until the background worker stops; return the final status.

        Raises TimeoutError after ``timeout`` seconds; the task keeps running.
        """
        if poll <= 0:
            raise ValueError("poll must be positive")
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            status = self.status()
            if not status.get("execution_summary", {}).get("local_running"):
                return status
            if deadline is not None and time.monotonic() >= deadline:
                raise TimeoutError(f"{self!r} is still running")
            time.sleep(poll if deadline is None else max(0, min(poll, deadline - time.monotonic())))

    def report(self):
        """The final validation report (`jobs report --format json --full`)."""
        from .pipeline.managed import inspect_run
        result = inspect_run(self.directory, full_check=True)
        if result.get("validation_status") == "stale_or_unreadable":
            raise ToolError(key="cli.stale_report", details=result.get("validation_issues"),
                            next_step="molsysforge jobs resume " + str(self.root))
        path = self.directory / "results" / "validation.json"
        if not path.is_file():
            raise ToolError(key="cli.no_report")
        return json.loads(path.read_text(encoding="utf-8"))

    @property
    def archive(self):
        """The downloaded CHARMM-GUI archive, or None before download."""
        from .store.layout import full_archive_path
        path = full_archive_path(self.directory)
        return path if path.is_file() else None

