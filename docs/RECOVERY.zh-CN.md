# 命名任务与恢复

[English](RECOVERY.md) | **中文**

## 移除任务

```bash
molsysforge jobs forget receptor-a          # 只显示计划
molsysforge jobs forget receptor-a --yes    # 从本地索引中移除
rm -rf receptor-a                           # 需要时再自己删除任务文件
```

`forget` 只删除该任务的本地索引记录（名称、历史和最近一次运行的条目），不会删除任务文件、取消网站任务或释放磁盘空间。任务仍在运行、远端任务尚未结束，或存在结果未知、无法读取的提交记录时，都会拒绝执行。任务目录已不存在时，`jobs forget NAME` 按名称删除索引记录。名称被移除后，`jobs status` 和 `jobs report` 仍可直接用目录路径。

整个任务目录移动后，`jobs relink NAME /新/路径` 在核对任务身份后把名称指向新位置。

0.11 及之前的 `jobs clean`、`jobs restore` 会把任务移入 `.charmm-gui-trash` 隔离目录，`jobs remember` 会从索引备份中恢复被移除的名称；这些命令已在 0.12 删除。已在隔离目录中的任务可以手动移回。

## 建模与恢复命令

```bash
molsysforge build --name receptor-a --protein protein.pdb --ligand bound.sdf
molsysforge jobs
molsysforge jobs watch receptor-a
molsysforge jobs status receptor-a
molsysforge jobs status receptor-a --remote-check
molsysforge jobs resume receptor-a
molsysforge jobs report receptor-a
```

任务名为 1–128 个 ASCII 字母、数字、点、下划线或连字符，首字符为字母或数字。同名只能指向同一个任务；创建同名新任务会被拒绝并提示恢复原任务。目录路径以及不带任务名的 `jobs resume`（继续最近的任务）仍可用。名称索引保存在 XDG 数据目录，登录会话单独保存；换工作目录后可直接恢复。

## 移动任务目录

保留整个单目录任务，包括归档、`model/`、`inputs/` 和隐藏的 `.charmm-gui/`；不要在 worker 运行时移动目录。新任务的内部文件路径相对于任务根目录保存，状态查询时解析为当前位置。旧单目录记录中的绝对路径按原始嵌入位置兼容读取，不重写原始下载回执、输入哈希或验收凭据。

按名字找不到原目录时，程序会在当前目录及子目录按 `task_id` 查找；没有 UUID 的旧名称索引必须同时匹配原始名称、路径和注册时间，不靠名称猜测。查找不进入模型、输入、虚拟环境、隐藏目录或符号链接；达到查找上限或找到多个副本时，要求明确指定目录。只读查询不会修改索引。

```bash
molsysforge jobs status ./new-location/receptor-a
molsysforge jobs relink receptor-a /new/location/receptor-a
molsysforge jobs report receptor-a
molsysforge jobs export receptor-a --to ./exported
molsysforge --foreground jobs resume receptor-a
```

`relink` 只修改任务索引，不搬运模型或重发提交；拒绝身份不符、正在运行的任务，以及原目录仍存在的副本。前处理复用源也按 UUID 重新查找，继续核对原始快照、提交意图和输入哈希；任何证据变动仍会阻止复用。完成任务的本地恢复使用已有归档与模型，不需要再次建模。

`jobs status` 默认只读本地记录，显示阶段、错误分类、下一步和最终结果位置。`--remote-check` 仅读取已有建膜 job 的最新远端状态。远端拒绝时显示脱敏后的错误摘要，下一步指向同一任务的本地状态查询，不重复失败的远端查询。`jobs report` 按名称读取可信的最终报告，`--full` 输出完整 JSON。证据失效会列出缺失或改变的归档、输入、模型、参数或编译产物，再提示恢复同一任务重新检查。

### 本地执行与远端阶段分开看

保留的 `state`、`execution_state`、错误类别和历史恢复记录不被只读查询重写。新增 `execution_summary` 提供本地诊断：已核验通过、明确远端失败、本地失败、暂停、提交待核对、等待验收、本地未运行或就绪。没有活动进程锁不代表远端任务已停止；未加 `--remote-check` 时，显示的是上次记录的官网阶段。仅有 `validated` 字样、缺少有效验收证据时，不显示通过。

旧版本若把 `remote_failure` 误记为本地失败，终端依据明确的错误类别纠正显示，原 JSON 值仍保留。HTTP、认证或网络请求失败本身不证明远端模型失败。活跃 worker 的新错误会保留；早于本轮启动的错误，以及与活动 worker 冲突的旧无时间戳中断记录，不覆盖当前运行状态。没有结束时间的陈旧锁显示“距上次启动”，不冒充实际运行时长。未登记名称的任务使用实际目录给出命令，不把嵌入的名称当成可用索引。

`submission_evidence` 仅限量读取已知网页/API 提交记录，输出状态和路径，不输出表单、凭据或响应正文。正在等待 POST 且仍持锁的进程显示运行中；未确认记录对应的本地进程已停止，或记录明确为 `submission_unknown` 时，提示先核对。损坏、符号链接或不可读取的记录保守显示待检查，并给出具体路径检查命令；此诊断不执行 reconcile、关联任务、退役意图或任何 POST。

部分早期平铺目录在成功响应后仍把选择/参数化意图保留为 `submitting`。只有本地已记录相同源 ID、不同且一致的建膜 ID、准备完成快照及后续建膜状态时，才在 `historical_receipts` 中单独标注该历史格式，不据此新增“提交未知”判断。原字段不改写；缺少谱系、快照、任意明确 `submission_unknown` 或其他不确定意图均不适用，现代单目录任务也不适用。

## 错误与处理

| 分类 | 处理方式 |
| --- | --- |
| authentication | 普通会话运行 `login` 后恢复原任务；显式配置 `login --remember` 或 `MOLSYSFORGE_PASSWORD_COMMAND` 的会话可自动成对续期，不重发建模 POST |
| access_denied | 确认登录账户拥有该任务，切换正确账户后恢复 |
| transient_network / transient_http | 建模期间 GET 默认退避等待最多 20 分钟；独立查询最多尝试三次，耗尽后记录可恢复错误 |
| transport_error | TLS/代理等非瞬时错误进入 `paused_network`，修复后显式恢复同一批次，不关闭证书验证或循环自动重试 |
| rate_limited | 遵守服务端 Retry-After；建模 GET 在等待窗口内分段等待，超过窗口则交回调度器，批次保存最早重试时间 |
| archive_preparing | 官网正在按需压缩归档；等待记录的重试时间后恢复原任务，仅重试下载，不重新建模 |
| component_classification | 官网把非共价组分识别成蛋白工程残基；保留原源任务，检查 TER 和分类，不伪造字段或重传旧意图 |
| wait_timeout | 远端任务继续存在，之后恢复原任务 |
| interrupted | 任务、阶段和错误历史保留，恢复同一任务 |
| remote_failure | 已确认的服务端失败，检查具体阶段及服务端产物 |
| submission_unknown | 写请求结果不确定，先核对既有任务，不自动重发 |
| archive_provenance | 归档与任务 ID/下载收据/已记录哈希不符；保留文件并检查，不覆盖收据或自动重建 |

自动重试只适用于只读 GET。上传与建模 POST 始终保留提交意图；网络失败、认证响应或 Ctrl-C 都不能证明服务端没有创建任务。认证问题也可能同时伴随 `submission_unknown`，此时登录后仍需核对原任务。

`MOLSYSFORGE_GET_RETRY_SECONDS` 可设置建模 GET 的等待窗口（0–1800 秒，默认 1200；0 使用原短重试）。单次读取超时保持不变，TLS 证书错误和 401/403 不进入长重试。等待每次不超过 30 秒，`run.log` 记录等待阶段和心跳，`jobs status` 显示等待时间；网络恢复后清除等待标记并继续原步骤。

给 `report.txt` 或 `README.txt` 添加的备注不作为验收证据；重新生成时，先保存为 `.user-edited`（重复备注使用编号备份）。若唯一的 `model/` 不见了，恢复从原始归档重新解压并验收；修改过的模型或输入配置不会被覆盖。

官网可能先报告 `done`，但尚未生成归档；第一次下载会触发压缩，状态变成 `compressing`。程序将其显示为 `archive_preparing`，保留原响应和任务 ID；先以 20–30 秒间隔查询，再逐步退避至 120 秒，并遵守更长的 Retry-After 或已记录等待时间。`--wait` 在时限内等待；单轮运行则提示稍后恢复。压缩期间批量任务仍占用活动槽位，不另建替代任务。其他未知文本、HTML 或损坏归档仍会拒绝。

若不确定的 Quick Bilayer 提交实际上已创建任务，关联其**新建膜** job ID：

```bash
molsysforge jobs attach receptor-a --jobid YOUR_EXISTING_BUILD_ID
molsysforge jobs resume receptor-a
```

关联前会只读验证该 ID 可访问，并拒绝把前处理源 ID 当作建膜 ID。这只恢复 Quick Bilayer 提交；初始上传、选择或参数化表单的未知结果仍需要检查保留的响应和意图，不能用此命令任意跳过前处理。

网页准备意图使用 `molsysforge jobs reconcile receptor-a` 仅 GET 核对。确认已进入后续步骤时保存快照，之后 `jobs resume`。原步骤仍在时，人工确认确实未提交后才加 `--confirm-not-submitted`；记录归档保留，不自动 POST。上传响应丢失 ID 时加 `--source-jobid ID` 显式关联人工核对过的任务；与已记录编号不同的 ID 会被拒绝。无法判断时按显示的官网链接核对，意图保持不变。

0.6.0 的恢复默认在后台运行；需要同步退出码时执行 `molsysforge --foreground jobs resume receptor-a`。陈旧锁在重新启动时复用，活跃操作系统锁阻止重复启动；锁文件和日志保留。

## 离线验收与证据

已有完整归档时，本地恢复和验证不需要可用会话。若进程在下载完成、父任务状态尚未同步时中断，程序依据已有建膜记录和归档完成同步，再检查产物。

验收包括坐标/拓扑一致性、配体图和相对位姿、盐种类与浓度、每叶脂质组成、CGenFF penalty 及 CHARMM 完成日志。短最小化警告和参数评分作为审阅项呈现，`review_required` 与检查通过状态分开记录；没有执行本地 MD。

每份归档保留不可变 `download-receipt.json`，绑定建膜 ID、SHA256 与官方 `charmm-gui-ID` 根目录；前处理源、完整流程和 bilayer 的任务谱系必须一致。已下载归档的哈希变化不得默默重算覆盖，也不能拿其他任务归档替代。旧下载只有原已记录哈希与任务根一致时才允许迁移收据；没有这两项证据的本地文件不能自动标为该任务的最终模型。

缓存绑定任务谱系、下载收据、归档、输入、配置、工具版本、GROMACS 可执行文件身份以及编译日志/TPR 内容。证据变化或产物缺失后重新验收；归属不符则明确停止，批次状态也使用同一规则。恢复事件、旧报告、失败下载和旧安装均保留。
