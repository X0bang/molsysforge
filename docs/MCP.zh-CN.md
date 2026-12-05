# MCP 服务与 agent skill

[English](MCP.md) | **简体中文**

`molsysforge mcp` 以 stdio 方式运行一个 [MCP](https://modelcontextprotocol.io) 服务，让 AI agent 把 molsysforge 的命令当作工具调用，不需要额外安装依赖。源码中的 `skills/molsysforge/SKILL.md` 告诉 agent 什么时候用这些工具、哪些事不能做。

## 配置

先自己登录一次；服务本身从不登录：

```bash
molsysforge login
```

Claude Code：

```bash
claude mcp add molsysforge -- molsysforge mcp
```

其他客户端在配置里写同样的命令：

```json
{"mcpServers": {"molsysforge": {"command": "molsysforge", "args": ["mcp"]}}}
```

全局参数写在 `mcp` 前面，对每次调用都生效：`molsysforge --account lab --lang en mcp`。单次调用可以用 `account` 参数指定另一个已保存的账号。除非调用时给了 `out`，任务目录和检查目录都建在客户端启动服务时所在的目录。

skill 是可选的。Claude Code 用户把它复制到 skills 目录即可：`cp -r skills/molsysforge ~/.claude/skills/`。

## 工具

| 工具 | 对应命令 | 说明 |
|---|---|---|
| `check_inputs` | `check` | 只在本地检查，不登录、不上传 |
| `start_build` | `build` | 本地检查后由后台进程提交、等待、下载和校验；立即返回 |
| `task_status` | `jobs status` | `remote_check` 另做一次只读的远端查询 |
| `task_report` | `jobs report` | 最终校验结果；`full` 给出全部证据 |
| `list_tasks` | `jobs list` | |
| `resume_task` | `jobs resume` | 已记录的提交不会重发 |
| `reconcile_task` | `jobs reconcile` | 只用 GET 请求核实结果未知的提交 |
| `check_installation` | `doctor` | |

工具参数就是命令本身的选项，`-` 写成 `_`（如 `salt_concentration`、`dry_run`）；`engines` 这类列表可以写成 JSON 数组。参数定义由命令行定义自动生成，名称、可选值和校验都与命令行一致。工具返回命令在 `--json` 下输出的 JSON。失败时返回 `isError: true` 和 `{"error": {...}, "exit_code": N}`，错误中带有 `message_key`、`category` 和 `next_step`。

不作为工具提供的：登录、退出和账号管理（由用户自己登录）；`jobs clean`、`forget`、`restore`（会移动或归档任务目录）；`reconcile` 的 `--confirm-not-submitted`（只能由人确认）；以及网页表单开发用的命令。

## 命令行的 JSON 错误

加了 `--json` 时，命令失败也会把错误以 JSON 输出到 stdout：`{"error": {"message", "message_key", "category", "next_step", "retryable", "localized_message", ...}}`；stderr 仍保留可读的 `Error:`/`Next:` 两行。
