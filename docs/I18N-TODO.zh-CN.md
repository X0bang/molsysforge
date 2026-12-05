# 双语错误迁移清单

[English](I18N-TODO.md) | **中文**

高频认证/API/CLI 错误，以及共享配置校验、输入文件查找、文件系统路径和部分任务记录错误已接入双语目录。build_command、full_build、managed、workflow 的异常调用已全部提供 key，并以 AST 回归防止遗漏动态包装；历史 JSON message 仍保留原文。旧调用不传 `key` 时仍保留原文。新增文案请使用 `ToolError(key=..., params=...)`，补齐中英文且保持占位符一致。

YAML 错误显示实际配置路径和修正后可执行的本地复查命令，不回显配置值或解析器原文。直接参数的基线检查明确使用默认建模参数，不冒充用户请求的自定义配置。已有 JSON message 尽量保持兼容，翻译和上下文通过新增 message_key/message_params/details 提供；不重写历史记录。

## 尚未迁移的静态错误调用

以下按当前规范子包路径列出：AST 中 ToolError/AuthError/SubmissionUnknown 的第一个参数为静态字符串或格式化字符串，且未传入 key。动态包装调用、普通状态说明和图内标签不计入；调用数不等于独立英文文案数，也不代表每条都会在终端出现。

| 文件 | 调用数 |
| --- | ---: |
| [chem/input_sources.py](../molsysforge/chem/input_sources.py) | 27 |
| [chem/inputs.py](../molsysforge/chem/inputs.py) | 35 |
| [chem/multicomponent.py](../molsysforge/chem/multicomponent.py) | 58 |
| [chem/pose_validation.py](../molsysforge/chem/pose_validation.py) | 25 |
| [chem/precheck.py](../molsysforge/chem/precheck.py) | 10 |
| [chem/preview.py](../molsysforge/chem/preview.py) | 15 |
| [chem/structure.py](../molsysforge/chem/structure.py) | 3 |
| [chem/validation.py](../molsysforge/chem/validation.py) | 46 |
| [commands/preview.py](../molsysforge/commands/preview.py) | 1 |
| [pipeline/acceptance.py](../molsysforge/pipeline/acceptance.py) | 15 |
| [pipeline/artifacts.py](../molsysforge/pipeline/artifacts.py) | 4 |
| [pipeline/batch.py](../molsysforge/pipeline/batch.py) | 16 |
| [pipeline/preview.py](../molsysforge/pipeline/preview.py) | 9 |
| [pipeline/sweep.py](../molsysforge/pipeline/sweep.py) | 38 |
| [presentation/reporting.py](../molsysforge/presentation/reporting.py) | 1 |
| [remote/archive_transport.py](../molsysforge/remote/archive_transport.py) | 7 |
| [remote/web.py](../molsysforge/remote/web.py) | 23 |
| [store/locking.py](../molsysforge/store/locking.py) | 1 |
| [store/run_manifest.py](../molsysforge/store/run_manifest.py) | 2 |

合计：336 处静态/格式化调用。

## 继续完善

- chem/inputs、input_sources 和 multicomponent 中的分子解析、化学映射及组分配置错误。
- validation、pose_validation、acceptance 和 precheck 中的详细结构/科学审阅说明。
- batch、sweep、preview 及 HTTP/归档处理中的剩余错误与恢复文案。
- 未列入上述静态表的动态错误包装、旧记录、图内标签和普通状态字符串，仍需逐类核对，不能据表中数量为零就宣称完成双语。

错误 category、JSON key、提交状态和重试语义不翻译。不因文案迁移重新提交任务、改写会话或重新封印证据；submission_unknown 仍须只读核对，POST 不自动重发。
