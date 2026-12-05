# 包分层

[English](ARCHITECTURE.md) | **中文**

Python 实现使用规范子包路径导入，不使用历史遗留的顶层别名。

- `commands/`：命令适配层，各模块提供 `execute(args)`。同类命令变体可重新导出同一处理函数。从 `cli.py` 只导入 `emit`；认证、配置和任务操作来自各自所属模块。
- `pipeline/`：build/batch/sweep 编排、已准备源的复用、验收、worker 启动与执行、绑定证据的预览、最终交付和更新。
- `remote/`：API/官网请求、重试策略、归档传输，以及仅用 GET 的核对。
- `chem/`：坐标/化学规范化、验证和坐标渲染；已完成任务的预览编排位于 `pipeline.preview`。
- `store/`：任务路径、索引和持久记录（`tasks`）、进程锁元数据（`workers`）、自有文件/模型哈希（`result_files`）、严格的 YAML/配置加载、运行记录，以及归档归属/回执。这些模块不导入 pipeline、CLI 或 commands。
- `presentation/`：进度标签、终端摘要、稳定的 JSON 摘要和经转义的报告。视图不导入 pipeline、远端请求或命令处理模块。
- `locales/`：双语文案目录、语言选择和帮助文本。

0.7 之前的顶层导入别名（`molsysforge.auth`、`molsysforge.workflow` 等）及其登记处 `_compat.py` 已在 0.12.0 删除。请从规范子包导入；顶层模块只有 `cli`、`client`（Python API）和 `mcp_server`。

以前位于 `commands/` 的实现库现在位于 `pipeline.build_command`、`pipeline.updater`、`presentation.reporting` 和 `presentation.terminal_output`。任务管理、后台执行和交付编排使用 `pipeline.managed`、`pipeline.background` 和 `pipeline.delivery`。

依赖方向为：命令/CLI 适配层 → 编排层 → 更底层的化学、传输和存储。底层不能导入编排、commands 或 CLI。只读视图不能依赖编排或远端请求。

## 回归检查

`tests/test_package_architecture.py` 检查不再存在旧式导入垫片，并在全新进程中导入每个模块。另一个全新进程在禁止全部上层导入的情况下测试纯任务记录和锁。测试还检查真实的只读 CLI 分发、命令处理模块、presentation 边界，以及共用的锁/YAML 语义。

`tests/test_layer_boundaries.py` 使用继承的锁和合成的离线缓存验收任务，测试真实的后台进程入口（`molsysforge.pipeline.background`）；禁止 HTTP。它独立于 pipeline 检查严格的来源/配置行为。这些是进程、存储和软件兼容性检查，不是新的远端建模或科学等价性验收。完整流程测试继续覆盖提交意图、中断的 GET 和不确定的 POST。
