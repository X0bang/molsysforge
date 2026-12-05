# MCP server and agent skill

**English** | [简体中文](MCP.zh-CN.md)

`molsysforge mcp` runs an [MCP](https://modelcontextprotocol.io) server over stdio, so AI agents can call molsysforge's commands as tools. It needs no extra packages. `skills/molsysforge/SKILL.md` in the source tree tells an agent when to use the tools and what not to do.

## Setup

Log in once yourself; the server never logs in:

```bash
molsysforge login
```

Claude Code:

```bash
claude mcp add molsysforge -- molsysforge mcp
```

Other clients take the same command in their configuration:

```json
{"mcpServers": {"molsysforge": {"command": "molsysforge", "args": ["mcp"]}}}
```

Global options go before `mcp` and apply to every call: `molsysforge --account lab --lang en mcp`. A call can name another saved account with its `account` argument. Tasks and check folders are created in the directory the client starts the server in, unless a call gives `out`.

The skill is optional. For Claude Code, copy it into your skills folder: `cp -r skills/molsysforge ~/.claude/skills/`.

## Tools

| Tool | Command | Notes |
|---|---|---|
| `check_inputs` | `check` | Local only; no login or upload |
| `start_build` | `build` | Local checks, then a background worker submits, waits, downloads and validates; returns at once |
| `task_status` | `jobs status` | `remote_check` adds a read-only query |
| `task_report` | `jobs report` | Final validation; `full` for all evidence |
| `list_tasks` | `jobs list` | |
| `resume_task` | `jobs resume` | A recorded submission is never sent again |
| `reconcile_task` | `jobs reconcile` | Settles an unknown submission with GET requests only |
| `check_installation` | `doctor` | |

Tool arguments are the command's own options, with `-` written as `_` (`salt_concentration`, `dry_run`); a list such as `engines` may be a JSON array. The schemas are generated from the command-line definitions, so the same names, choices and validation apply. A tool returns the JSON that the command prints with `--json`. A failure returns `isError: true` with `{"error": {...}, "exit_code": N}`; the error carries `message_key`, `category` and `next_step`.

Not offered as tools: login, logout and account management (the user signs in); `jobs clean`, `forget` and `restore` (they move or archive task directories); `reconcile`'s `--confirm-not-submitted`, which only a person can assert; and the website development commands.

## JSON errors on the command line

With `--json`, a failing command now also prints its error to stdout as `{"error": {"message", "message_key", "category", "next_step", "retryable", "localized_message", ...}}`; stderr keeps the readable `Error:`/`Next:` lines.
