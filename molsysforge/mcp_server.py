"""MCP server over stdio (`molsysforge mcp`): molsysforge's own commands as tools.

Each tool runs the CLI entry point (``cli.main``) with ``--json`` and returns
what that command prints, so options, validation and safeguards are those of
the command line: sealed inputs, the per-account task limit, background
workers, and never resending a modeling request whose outcome is unknown.
Tool arguments are generated from the commands' argparse options.

Not exposed: login and account management (the user signs in) and the
commands that change the local task index (jobs forget, jobs relink).

Standard library only: newline-delimited JSON-RPC 2.0 on stdin/stdout.
Everything else the process writes, including child processes, goes to stderr.
"""

import argparse
import contextlib
import io
import json
import os
import sys

from . import __version__

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

INSTRUCTIONS = (
    "Build membrane protein-ligand systems through CHARMM-GUI. Order: check_inputs, start_build, "
    "task_status until summary.running is false, then task_report. "
    "Never log in for the user: on an authentication error ask them to run `molsysforge login`. "
    "Never call start_build again to retry a task: use resume_task, and reconcile_task when "
    "summary.submission_unknown is true. Report review_required warnings to the user, not only passed.")

# name -> (command, description, extra excluded option dests, annotations)
TOOLS = {
    "check_inputs": ("check", "Check protein/ligand inputs locally (structure, chemistry, bound pose). "
                     "No login or upload. With name, keeps the check as a task that start_build(from_check=...) continues.",
                     (), {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}),
    "start_build": ("build", "Start a membrane build from inputs and model options, or from a version-2 YAML file (config). "
                    "Local checks run first; then a background worker submits to CHARMM-GUI, waits (20 min to hours), "
                    "downloads and validates. Returns the task directory and state. Do not call again to retry: use resume_task. "
                    "dry_run prepares the task without login or upload.",
                    ("cookies",), {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False,
                                   "openWorldHint": True}),
    "task_status": ("jobs status", "Status of one task. Read its summary block: state, running, outcome, passed, "
                    "review_required, submission_unknown, next_step. remote_check adds a read-only query of the remote job.",
                    (), {"readOnlyHint": True, "openWorldHint": True}),
    "task_report": ("jobs report", "Final validation of a finished task: passed, review_required and warnings; full=true for all evidence.",
                    ("out",), {"readOnlyHint": True, "openWorldHint": False}),
    "list_tasks": ("jobs list", "All locally recorded tasks with their states.", (), {"readOnlyHint": True, "openWorldHint": False}),
    "resume_task": ("jobs resume", "Continue an existing task in a background worker; a recorded submission is never sent again.",
                    ("cookies",), {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True,
                                   "openWorldHint": True}),
    "reconcile_task": ("jobs reconcile", "Settle a submission whose outcome is unknown by reading the website (GET only).",
                       ("cookies", "confirm_not_submitted"), {"readOnlyHint": False, "destructiveHint": False,
                                                              "idempotentHint": True, "openWorldHint": True}),
    "check_installation": ("doctor", "Check the installation, chemistry dependencies and optional GROMACS.", (),
                           {"readOnlyHint": True, "openWorldHint": False}),
}
# Arguments a tool requires even where the command has a default (resume never guesses "the latest task").
REQUIRED = {"resume_task": ["target"]}
# Global or interactive options that tools never take.
EXCLUDED = {"help", "help_all", "version", "json", "lang", "foreground", "token_file", "account"}


def _subparser(command):
    from .cli import parser
    found = parser()
    for part in command.split():
        found = next(action.choices[part] for action in found._actions
                     if isinstance(action, argparse._SubParsersAction) and part in action.choices)
    return found


def _actions(command, excluded=()):
    skip = EXCLUDED | set(excluded)
    return [action for action in _subparser(command)._actions
            if action.dest not in skip and action.help != argparse.SUPPRESS]


def _schema_property(action):
    if isinstance(action, argparse.BooleanOptionalAction) or (action.option_strings and action.nargs == 0):
        schema = {"type": "boolean"}
    elif action.choices is not None:
        schema = {"type": "string", "enum": [str(choice) for choice in action.choices]}
    elif action.type is int:
        schema = {"type": "integer"}
    elif action.type is float:
        schema = {"type": "number"}
    else:
        schema = {"type": "string"}
    if action.help:
        try:
            schema["description"] = str(action.help) % dict(vars(action), prog="molsysforge")
        except (KeyError, TypeError, ValueError):
            schema["description"] = str(action.help)
    return schema


def tool_list():
    """The tools with JSON schemas built from the commands' own options (English descriptions)."""
    from .locales.i18n import get_language, set_language
    previous = get_language()
    set_language("en")
    try:
        tools = []
        for name, (command, description, excluded, annotations) in TOOLS.items():
            properties, required = {}, []
            for action in _actions(command, excluded):
                properties[action.dest] = _schema_property(action)
                if not action.option_strings and action.nargs not in ("?", "*") or action.dest in REQUIRED.get(name, ()):
                    required.append(action.dest)
            properties["account"] = {"type": "string", "description": "Saved account to use (default: the current one)."}
            schema = {"type": "object", "properties": properties, "additionalProperties": False}
            if required:
                schema["required"] = required
            tools.append({"name": name, "description": description, "inputSchema": schema, "annotations": annotations})
        return tools
    finally:
        set_language(previous)


def _argv(name, arguments):
    """Tool arguments -> the command's own argv (raises ValueError for unknown or ill-typed arguments)."""
    command, _, excluded, _ = TOOLS[name]
    actions = {action.dest: action for action in _actions(command, excluded)}
    arguments = dict(arguments or {})
    prefix = ["--account", str(arguments.pop("account"))] if arguments.get("account") is not None else []
    positional, options = [], []
    for key, value in arguments.items():
        action = actions.get(key)
        if action is None:
            raise ValueError(f"{name} has no argument {key!r}")
        if value is None:
            continue
        if not action.option_strings:
            positional.append(str(value))
            continue
        flag = next(option for option in action.option_strings if option.startswith("--") and not option.startswith("--no-"))
        if isinstance(action, argparse.BooleanOptionalAction):
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false")
            options.append(flag if value else "--no-" + flag[2:])
        elif action.nargs == 0:
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false")
            if value:
                options.append(flag)
        else:
            if isinstance(value, list):
                value = ",".join(str(item) for item in value)
            elif isinstance(value, bool):
                raise ValueError(f"{key} takes a value, not true/false")
            options += [flag, str(value)]
    return [*prefix, "--json", *command.split(), *options, *positional]


def call_tool(name, arguments, *, server_options=None):
    """Run one tool; returns an MCP CallToolResult. ``server_options``: the server's own
    --lang/--account/--token-file, applied unless the call names an account."""
    from . import cli
    if name not in TOOLS:
        raise KeyError(name)
    try:
        argv = _argv(name, arguments)
    except ValueError as error:
        return _result({"error": {"message": str(error), "category": "invalid_arguments"}}, True)
    options = dict(server_options or {})
    if "--account" in argv:
        options.pop("account", None)
        options.pop("token_file", None)
    for key in ("token_file", "account", "lang"):
        if options.get(key) is not None:
            argv = ["--" + key.replace("_", "-"), str(options[key]), *argv]
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                _no_input():
            code = cli.main(argv)
    except SystemExit as stop:  # argparse rejected the arguments
        code = stop.code if isinstance(stop.code, int) else 2
    except Exception as error:  # the server keeps serving; the call reports the failure
        return _result({"error": {"message": f"{type(error).__name__}: {error}", "category": "internal_error"}}, True)
    finally:
        if err.getvalue():
            sys.stderr.write(err.getvalue())
    try:
        value = json.loads(out.getvalue()) if out.getvalue().strip() else None
    except ValueError:
        value = {"output": out.getvalue()}
    if code == 0 and value is not None:
        return _result(value, False)
    if value is None:
        lines = [line for line in err.getvalue().splitlines() if line.strip()]
        value = {"error": {"message": "\n".join(lines[-6:]) or "failed", "category": "invalid_arguments" if code == 2 else "interrupted"}}
    return _result({**value, "exit_code": code} if isinstance(value, dict) else {"result": value, "exit_code": code}, code != 0)


@contextlib.contextmanager
def _no_input():
    """Commands must never read the protocol stream: input() sees end of file."""
    previous = sys.stdin
    sys.stdin = io.StringIO("")
    try:
        yield
    finally:
        sys.stdin = previous


def _result(value, is_error):
    return {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, indent=1)}], "isError": is_error}


def handle(message, *, server_options=None):
    """One JSON-RPC message -> response dict, or None for notifications."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return _error(message.get("id") if isinstance(message, dict) else None, -32600, "Invalid Request")
    if "id" not in message:
        return None  # notifications/initialized, notifications/cancelled, ...
    ident, method, params = message["id"], message["method"], message.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        return _reply(ident, {"protocolVersion": requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                              "capabilities": {"tools": {"listChanged": False}},
                              "serverInfo": {"name": "molsysforge", "version": __version__},
                              "instructions": INSTRUCTIONS})
    if method == "ping":
        return _reply(ident, {})
    if method == "tools/list":
        return _reply(ident, {"tools": tool_list()})
    if method == "tools/call":
        name = params.get("name")
        if name not in TOOLS:
            return _error(ident, -32602, f"Unknown tool: {name}")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _error(ident, -32602, "arguments must be an object")
        return _reply(ident, call_tool(name, arguments, server_options=server_options))
    return _error(ident, -32601, f"Method not found: {method}")


def _reply(ident, result):
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def _error(ident, code, message):
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}


def serve(args=None, *, stdin=None, stdout=None):
    """Read requests until end of input. With no streams given, take over fds 0 and 1:
    the protocol keeps private copies, fd 1 is pointed at stderr and fd 0 at /dev/null."""
    # Forward only what was given on the server's command line; each call resolves
    # MOLSYSFORGE_ACCOUNT and the current account itself, as a CLI call would.
    server_options = {"lang": getattr(args, "lang", None)}
    if getattr(args, "account_origin", None) == "option":
        server_options["account"] = args.account
    elif getattr(args, "account", None) is None and getattr(args, "token_file", None) is not None:
        server_options["token_file"] = args.token_file
    if stdin is None or stdout is None:
        sys.stdout.flush()
        stdin = os.fdopen(os.dup(0), "r", encoding="utf-8")
        stdout = os.fdopen(os.dup(1), "w", encoding="utf-8")
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null, 0)
        os.close(null)
        os.dup2(2, 1)
        sys.stdin = io.StringIO("")
    for line in stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            responses = [_error(None, -32700, "Parse error")]
        else:
            batch = message if isinstance(message, list) else [message]
            responses = []
            for item in batch:
                try:
                    response = handle(item, server_options=server_options)
                except Exception as error:
                    response = _error(item.get("id") if isinstance(item, dict) else None, -32603, f"Internal error: {error}")
                if response is not None:
                    responses.append(response)
        for response in responses:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0
