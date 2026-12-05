# 功能与使用

[English](FEATURES.md) | **简体中文**

本文介绍安装、登录、体系构建、任务管理与全部选项。概览见 [README](../README.zh-CN.md)。

独立实验性客户端，非 CHARMM-GUI 官方软件。结构上传/参数化使用官网 HTTP 表单，建膜使用官方 Quick Bilayer API；官网变化可能需要适配。本程序不做 docking，不替用户选择质子化状态，不宣称输出已充分平衡。

## 安装

支持 Ubuntu 22.04+ 和 macOS、Python 3.10+，需要 venv。安装器自动安装包括 RDKit 在内的依赖，不修改系统 Python。

```bash
git clone https://github.com/X0bang/molsysforge.git
cd molsysforge
bash install.sh
```

也可从 [GitHub Releases](https://github.com/X0bang/molsysforge/releases) 下载源码安装包，解压后运行 `bash install.sh`。若找不到命令，执行 `export PATH="$HOME/.local/bin:$PATH"`。

克隆仓库并安装：

也可以下载并解压发布源码包，在解压目录运行：

```bash
bash install.sh
```

也可在本项目源码目录直接运行同一命令。需要 Python 3.10+ 和 venv；缺少时安装器会给出对应系统包提示，不擅自运行 sudo/apt。首次安装联网下载依赖，包括 RDKit。软件安装到用户的 `~/.local`，不改系统 Python，不需要激活虚拟环境；升级保留旧版本。

```bash
# 如果 ~/.local/bin 尚未在 PATH 中，当前终端执行：
export PATH="$HOME/.local/bin:$PATH"

molsysforge doctor
molsysforge -h
```

真实 Ubuntu 22.04 / Python 3.10 非 root 安装已经测试。详细安装、离线 wheelhouse、自定义目录和升级说明见 [docs/INSTALL.md](INSTALL.zh-CN.md)。安装器不安装 GROMACS；它是可选的本地输入编译检查工具，远端建模不依赖它。

正式命令是小写 `molsysforge`，不是 `C1i`。不要把整个开发工作区当作安装包分发；发布包不包含用户结构、账号、token、Cookie、历史任务或模型归档。

### 更新

```bash
molsysforge update --check  # 只检查已发布版本
molsysforge update          # 校验下载包并更新，不删除旧安装
```

更新仅使用 GitHub Releases 的最新正式安装包，校验 SHA256；失败不切换命令入口，不修改登录会话或建模数据。旧版更新器仍使用仓库 download 路径时，请从 Releases 下载新版源码，运行一次 `bash install.sh`，或在源码目录运行 `git pull` 后重新安装。自动更新适用于本项目安装器创建的隔离安装；pip 安装请使用原安装方式升级。

本项目原名 charmm-gui-cli。charmm-gui-cli 0.8.x 需在新源码目录中运行一次 `bash install.sh` 完成升级；`charmm-gui-cli` 命令作为别名保留，已有登录、配置与任务自动沿用，原 `CHARMMGUI_*`/`CHARMM_GUI_*` 环境变量仍可读取。详见[从 charmm-gui-cli 升级](INSTALL.zh-CN.md#从-charmm-gui-cli-升级)。

## 快速开始

`molsysforge -h` 查看常用流程；`--help-all` 列出高级与兼容命令；`build -h` 查看输入和建模参数。

```bash
molsysforge doctor
molsysforge login

# 蛋白与配体必须处于同一结合姿势坐标系
molsysforge build \
  --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf \
  --upper POPC=1 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
```

已有复合物 PDB，且包含可信 CONECT 键级时：

```bash
molsysforge build --complex complex.pdb \
  --ligand-resname LIG --accept-conect-bond-orders
```

自动完成输入准备、上传、参数化、建膜、下载和验证；登录会话及中间文件由程序管理。

## 登录与续期

```bash
molsysforge login
```

按提示输入邮箱和密码。程序同时建立 API 和官网会话，并保存到 `~/.config/molsysforge/`，凭据文件权限为 0600，密码不保存。换工作目录仍可使用，过期后重新 `login` 即可。

```bash
molsysforge account list
```

`account list` 只根据本地文件显示每个已保存账号的登录状态和剩余有效期，不打印凭据；本地保存的会话在服务器上仍可能已过期。官方 token 的高级复用方式见 [docs/ADVANCED.md](ADVANCED.zh-CN.md)。

长任务可使用 `molsysforge login --remember`：密码仅保存到系统凭据库，令牌到期后重新登录 API 和网页；不重发建模 POST。服务器没有可用凭据库时，可设置 `MOLSYSFORGE_PASSWORD_COMMAND` 为返回单行密码的可信命令，再执行 `login --email 邮箱`。命令和密码不写入配置，普通 `login` 不记住密码。`doctor` 显示 JWT 剩余时间（本地解码，不验证服务端状态）；`logout` 清除所选本地会话和对应记住的密码，不删除任务或撤销已发令牌。详见 [会话续期](ADVANCED.zh-CN.md#长任务会话续期)。

有多个 CHARMM-GUI 账号时（例如个人账号和课题组账号，或 HPC 上多人共用一份安装）：`molsysforge account add lab` 登录一个账号，`account list` 查看全部，`account use lab` 切换，`--account lab` 只在一条命令里使用它。每个任务固定属于创建它的账号。详见 [多账号](ADVANCED.zh-CN.md#多账号与-hpc-部署)。

## 构建体系

### A. 蛋白 PDB + 已结合的配体 SDF（推荐）

```bash
molsysforge build \
  --protein protein.pdb \
  --ligand bound-ligand.sdf \
  --upper POPC=1 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
```

两个文件必须在**同一个结合姿势坐标系**中。配体需提供可靠的键级和形式电荷。支持 SDF V2000、可保留化学定义的 V3000 和 mol2；后两者规范化为 V2000，转换产生的坐标字段舍入会记录，不旋转、平移或优化结合姿势。程序默认按化学定义补缺失氢，不预测 pH/互变异构体。

多记录文件不能默认使用第一条，也不会按对接分数选构象；先查看预检列出的名称和分数，再明确指定记录（从 1 开始）：

```bash
molsysforge check --protein protein.pdb --ligand poses.sdf --ligand-pose 2
molsysforge build --name receptor-a --protein protein.pdb --ligand poses.sdf --ligand-pose 2
```

mol2 原子类型须可被 RDKit 识别；部分电荷与形式电荷分别报告，普通价态缺失氢也需审阅。转换不支持超过 999 个原子/键、查询结构、同位素、自由基、特殊键或增强立体组，不会静默丢弃这些定义。PDBQT 可使用 Meeko 内嵌 SMILES/索引，或 `--ligand-smiles` 提供显式 serial 映射；没有映射时必须有完整 CONECT 且图对应唯一。`--ligand-pose N` 选择其第 N 个姿势，不按分数自动选择。详见 [PDBQT 化学定义](ADVANCED.zh-CN.md#pdbqt-化学定义与结合姿势)。

### B. 已结合好的复合物 PDB

如果该 PDB 包含可靠的 CONECT 键级和电荷信息：

```bash
molsysforge build \
  --complex bound-complex.pdb \
  --ligand-resname LIG \
  --accept-conect-bond-orders \
  --salt KCl --salt-concentration 0.10
```

程序自动选取配体、拆分蛋白/配体、生成化学输入并建模。无需先执行 `split` 或手工生成 SDF。

**`--accept-conect-bond-orders` 是化学信息来源的明确确认，不是“忽略检查”。** 普通 PDB 往往没有可靠键级，仅凭坐标不能保证化学结构正确。没有可信 CONECT 时，不要为了通过检查而添加此选项；应使用下一种方式补充化学定义。

### C. 蛋白 PDB + 配体 PDB；或再提供结合好的 PDB

带可靠 CONECT 的配体 PDB：

```bash
molsysforge build \
  --protein protein.pdb --ligand ligand.pdb \
  --accept-conect-bond-orders
```

三个文件一起提供：

```bash
molsysforge build \
  --protein protein.pdb --ligand ligand.pdb \
  --complex bound-complex.pdb --ligand-resname LIG \
  --accept-conect-bond-orders
```

提供 `--complex` 后，最终结合坐标取自复合物，不使用独立配体的游离构象。蛋白输入必须与复合物中的蛋白身份和坐标一致；独立配体的原子名称、元素和连接必须可明确对应，不会忽略不一致的文件。

若 PDB 有连接图、但没有可信键级，可提供 `--ligand-smiles '...'` 定义键级和电荷。要求元素/连接图到模板存在唯一映射；无连接图或对称性歧义时不会按距离猜键、不会任意选择第一种映射。指定立体化学的复杂转移请用已结合的 SDF。

### D. 复合物 PDB + 明确命名的化学 SDF

```bash
molsysforge build \
  --complex bound-complex.pdb --ligand chemical.sdf \
  --ligand-resname LIG
```

此时坐标取复合物，化学定义取 SDF。SDF 必须含 `PDB_ATOM_NAMES` 属性，按 SDF 原子顺序列出对应 PDB 原子名；名称唯一，原子集合及元素一致（包括显式氢）。复合物不含 CONECT 时，使用明确提供的 SDF 化学图；若有 CONECT，则必须一致。未对应的氢、模糊映射和未经核对的立体化学转移会明确拒绝。

不能提供可靠映射时，直接使用方式 A 的已结合 SDF；工具不会把名字相似当作化学对应已成立。

### 配体格式与结合姿势

配体支持 SDF V2000，以及可验证保留化学图和明确立体定义的 V3000/mol2/PDBQT（规范化为 V2000，记录坐标表示舍入）。PDBQT 需 Meeko 内嵌 SMILES/索引，或 `--ligand-smiles` 与明确的原子映射/完整连接；不按距离猜键。多记录或多姿势文件须显式选择，例如 `--ligand-pose 2`；编号从 1 开始，不按分数自动选择。YAML 写作 `input_options: {ligand_pose: 2}`。mol2/PDBQT 部分电荷不等于形式电荷，预检会提示审阅。原始文件不改写，选择、转换、原子名对应和哈希写入输入证据。

### 脂质、末端与片段

脂质比例可写为 `--upper POPC:POPE=7:3`。名称先通过本地常用脂质目录检查；目录不含所有官网脂质，特殊名称核对后可使用 `--allow-unknown-lipids`（YAML：`membrane.allow_unknown_lipids: true`）。常用名称参考[官网脂质库](https://www.charmm-gui.org/?doc=archive&lib=lipid)，不代表每个 API 模块都支持全部名称。

末端补丁支持按链设置，例如 `--n-terminal A=GLYP,B=NTER`，也可用 `PROA` 等 segment 名；YAML 使用 `preparation.terminals: {A: {n_terminal: GLYP}, B: {n_terminal: NTER}}`。未指定的链使用统一默认值。

主链几何断裂默认拒绝。明确接受分离片段时，可给 `check` / `build` 加 `--split-chain-breaks`，或设置 `input_options: {split_chain_breaks: true}`。坐标和拆分前快照保留，不补缺失片段；先用 `check` 确认生成的链，再用 `fragment:B=ACE` 这类选择器指定新断端。原链设置只作用于首/末片段的外侧末端；每个末端须通过源拓扑和最终归档核验。该入口为实验性，详见[片段设置](ADVANCED.zh-CN.md#显式分离主链断裂)。

### 输入修复与拒绝规则

输入准备自动修复可安全重编号的蛋白原子序号、可推断的元素列、空链 ID；记录写入 `check.json` 和准备报告，不修改原始输入。涉及歧义 CONECT 的重复序号仍报错。Gly/Pro 末端支持 `GLYP`/`PROP`，默认 `NTER` 不可用时依据官网选项调整并记录。

结晶水默认删除；MSE 默认转换为 MET（Se→S，坐标不变）；altloc 按残基选择占有率最高的完整构象，保留共有原子。修复记录写入 `check.json` 和实际准备的 `inputs/input-manifest.json`，`check`、`build`、batch 和 sweep 使用同一套规则。

```bash
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf --altloc B
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf --drop-hetero ZN
molsysforge build --protein protein.pdb --ligand bound-ligand.sdf --model 2 --drop-additives --name receptor-a
```

`--drop-hetero` 只能逐个指定残基名，不支持通配删除。金属/辅因子仍需明确处理：失败预检会列出位置、配位原子或最近距离，并在检查目录生成 `retained-components/` 草稿；须补全可靠 SDF、电荷及参数，草稿本身不能直接提交。`--keep-mse` 保留硒，但普通远端流程会拒绝；其他修饰残基不自动转换。跨残基 altloc 独立选择，请核对关联构象。主链 C–N 距离超过 2.0 Å、未知残基、不支持的 CGenFF 元素、配体保留名称冲突及小于 2.2 Å 的蛋白–配体接触均在本地拦截；LINK 连接/配位需要专用流程。

## 参数及默认行为

| 参数 | 默认值 / 含义 |
| --- | --- |
| `--upper` / `--lower` | `POPC=1`；也可 `POPC:CHL1=3:1`，为比例而非精确分子数 |
| `--salt` | `KCl`；直接模式自动验收支持 KCl、NaCl |
| `--salt-concentration` | 0.15 mol/L |
| `--margin` | 20 Å，膜侧向边界 |
| `--water-padding` | 22.5 Å，Z 方向水层边界 |
| `--orientation` | `ppm`；`prepared` 要求输入已有正确膜取向 |
| `--n-terminal` / `--c-terminal` | 默认对所有蛋白链用 NTER / CTER，也可按链写 `A=GLYP,B=NTER`；重复的按链选项会合并 |
| `--hydrogens` | `add_missing`；可用 `preserve` 保留已有氢 |
| `--ligand-resname` | LIG；必须明确选择一个配体残基 |
| `--out` | 可省略，自动创建任务目录；指定时必须是新目录 |
| `--name` | 可选的唯一任务名；使用 `jobs status/resume/report NAME` |
| `--foreground` | 等待本地流程返回结果退出码；默认后台运行，用 `jobs watch NAME` 查看 |
| `--interval` | 常规轮询间隔，秒；默认 30、最小 10；退避或服务器 Retry-After 可延长 |
| `--max-wait` | 本地等待循环的轮询预算，秒；默认 21600（6 小时），不是远端取消或硬性总超时 |
| `--dry-run` | 仅本地准备和检查；不登录、不上传，可随后恢复 |
| `--grompp` / `--no-grompp` | 默认检测到 gmx 就编译；前者要求必须编译，后者跳过编译 |
| `--gmx` | 默认 `gmx`，可指定可执行文件路径 |

这些默认参数不是针对任意膜蛋白的科学建议。多配体/有机辅因子使用实验性 `--components` 入口，见 [组分说明](COMPONENTS.zh-CN.md)；不支持共价配体、复杂金属配位、自动缺失片段修补或自动 pH 选择。默认删除结晶水，按完整性和占有率选择 altloc，转换 MSE→MET，并保守补全可推断的元素和链 ID；修复会记入检查与输入证据，原文件不改。多模型须显式选择；其他金属、辅因子和未知残基仍需明确处理。

过近或远离的配体会被拒绝，例如蛋白–配体重原子距离小于 2.2 Å 或单配体输入整体远于 6 Å。小于 0.8 Å 属于严重重叠，2.2 Å 内可能是共价连接或坐标错误；当前流程不支持共价配体。

环境验收检查请求的脂质种类、水、离子种类及浓度直接证据。0.4.0 进一步核对上下叶层的最终脂质种类、数量与请求比例，证据来自尺寸流、packing head、最终坐标及 PSF；每种允许一个分子的离散舍入偏差。支持明确 P 头基的磷脂和 CHL1/O3；缺少可靠证据、未知头基或改变过的坐标约定会阻断验收。SMILES 转换还会拒绝同位素、自由基和配位键，避免悄悄改变化学定义。

## 配置文件

也可复制 [默认配置模板](../examples/default-build.yaml)，修改输入路径、脂质比例和其他参数：

```bash
cp examples/default-build.yaml system.yaml
# 编辑 system.yaml 后运行
molsysforge build system.yaml --name receptor-a
```

配置文件必须显式传入；不与 `--protein`、`--upper` 等结构/模型选项混用。模板下载、完整参数示例、本地检查与恢复步骤见 [配置文件建模教程](ADVANCED.zh-CN.md#用-yaml-配置文件建模)。

不想每次输入膜组成、盐浓度等参数时，可使用 [默认 YAML 模板](../examples/default-build.yaml)。先复制或下载到自己的项目目录，命名为 `system.yaml`，修改 `protein`、`ligand` 路径及模型参数，再运行：

```bash
# 只做本地准备，成功后再继续同一任务
molsysforge --lang zh build system.yaml --name receptor-a --dry-run
molsysforge login
molsysforge jobs resume receptor-a
```

若不需要分步检查，登录后直接使用 `molsysforge build system.yaml --name receptor-a`；两种方式二选一。相对结构路径以 YAML 所在目录为准。上层 POPC:POPE = 7:3 写为 `upper: "POPC:POPE=7:3"`，下层单独配置。

任务创建后恢复使用保存的配置，修改原 YAML 不会改变该任务；需要另一组参数时使用新任务名。配置不能与直接结构/模型选项混用，`--name`、`--out` 等运行选项仍放在命令中。原 0.5.2 源包尚无该模板，可以单独下载；下载位置、完整配置、参数说明及恢复步骤见 [配置文件建模教程](ADVANCED.zh-CN.md#用-yaml-配置文件建模)。

## 预检与恢复

推荐给预检命名，然后继续同一任务：

```bash
# 无需登录；默认创建 ./receptor-a/，也可加 --out DIR 指定任务目录
molsysforge check --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf
molsysforge jobs status receptor-a
molsysforge jobs report receptor-a
molsysforge preview receptor-a

molsysforge login
molsysforge build --from-check receptor-a \
  --upper POPC:POPE=7:3 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
molsysforge jobs watch receptor-a
```

`inputs/` 保留实际准备的上传文件，`check.json` 和 `previews/` 可直接查看，日志位于 `run.log`，检查及请求证据位于隐藏的 `.charmm-gui/`。预检成功后不再依赖原始文件的位置；`build --from-check NAME` 或 `--from-check /path/to/task` 不重新转换化学结构或添加氢，也不会复制出另一套输入。移动时保留整个任务目录，再用 `jobs relink` 关联新位置。

输入选择、配体姿势、氢处理及断链策略在预检时固定。接续时仅传建模参数，不混用 YAML、原始结构、`--hydrogens` 或输入处理选项；不能改任务名或输出目录。第一次 `build --from-check`（即使加了 `--dry-run`，或随后登录检查失败）就会固定膜、离子和末端等设置。相同设置可以重试；不同设置需要新任务。若直接 `jobs resume NAME`，会固定默认设置；需要自定义时先用 `build --from-check`。

预检失败或中断会保留命名任务及诊断，不静默重做或覆盖。修正原文件后使用新的任务名/目录重新预检；不要直接编辑封存的 `inputs/` 或隐藏证据。`jobs clean/restore` 可以可恢复地整理这类任务，但不会把失败预检变成可提交任务。建模前的 `jobs report` 只报告本地检查，预览也是输入结构，不是最终模型；取得最终模型后才可 `jobs export`。

不指定 `check --name` 时，仍使用独立预检目录（默认 `charmm-gui-checks/<时间戳>/`）；这种旧式预检不能用 `--from-check` 接续。YAML、batch、sweep 仍走各自已有的准备/恢复流程，暂不支持把独立预检作为输入引用。

主链断裂默认阻断。明确接受独立片段时，给命名 `check` 加 `--split-chain-breaks`，后续 `build --from-check` 自动继承，不重复传该选项。若分别运行独立的 `check` 和直接 `build`，则两者都需显式声明；配置文件用 `input_options.split_chain_breaks: true`。先查看生成的链标识，再设置逐片段末端；这不会补齐缺失片段。详见[片段设置](ADVANCED.zh-CN.md#显式分离主链断裂)。

```bash
molsysforge build \
  --complex bound-complex.pdb --accept-conect-bond-orders --dry-run
molsysforge login
molsysforge build-resume
```

`--dry-run` 不上传，保存准备好的本地任务。之后恢复会提交该任务，不需要重新处理输入。

遇到登录过期：`login` 后 `build-resume`。遇到写请求响应不确定，程序保留提交意图，不盲目重发以免产生重复任务；此类异常可能仍需人工核对远端任务，不能保证所有网站异常都自动恢复。

### 先预检，再继续同一任务

```bash
molsysforge check --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf
molsysforge build --from-check receptor-a \
  --upper POPC:POPE=7:3 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
molsysforge jobs watch receptor-a
```

命名预检无需登录，在 `./receptor-a/` 保存检查结果、预览和准备好的输入。后续建模直接使用这些文件，不重新处理原始结构，也不再创建第二个任务。`check --out DIR` 可选定任务目录；`build --from-check` 不再传结构文件、输入处理选项或另一输出位置。

首次 `build --from-check`（包括 `--dry-run`）会固定建模参数，之后只能用同一设置恢复；要更换设置，请新建任务。直接 `jobs resume receptor-a` 会选用默认建模参数，因此需要自定义脂质、盐或末端时应先执行上面的 `build --from-check`。详见[预检与恢复](#预检与恢复)。

命名预检和后续建模共用任务目录；不指定 `--name` 的独立预检保持原行为，默认位于 `charmm-gui-checks/<时间戳>/`，不能直接用 `--from-check` 接续。`check --open` 可打开 PNG 预览。

`check` 显示失败原因、自动修复和结构审阅项，`check --full` 显示完整证据；`--json`、`--lang`、`--foreground` 可放在子命令前后。直接 `build` 的初次本地准备失败不会占住任务名；显式命名的预检则保留失败目录和记录，便于检查原因。

常见配置和路径错误会指出具体文件及本地复查方式，不回显 YAML 内容。直接参数错误给出的默认基线检查不替代自定义设置；修正参数后再用 `build --dry-run` 核对。

预检还会按模型、TER、链和 segment 列出组成，提示核酸、糖链及 LINK 连接，避免误把它们当作蛋白或普通可删除配体。输入已明确指定的残基状态会记录在准备证据中，不自动选择 pH 或改变原始坐标。构建时先核验官网源 PDB/PSF 中的相应原子类型、电荷和连接，再提交建膜；验收时再次核对最终组装。不能唯一对应服务器表单或无法验证状态时停止，保留证据，不降级成普通残基继续提交。

### 网络中断与提交核对

网页建模 POST 默认读取超时 900 秒，等待期间每 30 秒记录心跳；可用 `--post-timeout 1800` 调整。GET 单次超时不变，建模期间短暂断网会退避重试，默认最长 20 分钟；`jobs status` 可查看网络等待。可用 `MOLSYSFORGE_GET_RETRY_SECONDS=600` 调为 10 分钟（范围 0–1800，0 使用短重试）。独立查询仍使用短重试，结果不明的 POST 不自动重发。

官网压缩归档时先以 20–30 秒间隔查询，再逐步退避，遵守更长的服务器等待时间。终端和 `jobs watch` 显示下载字节进度；失败响应留在 `.charmm-gui/downloads/`，不会散落在任务根目录。转换提速仍处于[等价性验证](CONVERSION.zh-CN.md)阶段，常规建模未关闭官网转换。

```bash
molsysforge jobs reconcile receptor-a  # 仅 GET 核对提交结果
# 仅在人工确认官网未接收提交后使用：
molsysforge jobs reconcile receptor-a --confirm-not-submitted
```

核对成功后再 `jobs resume`。上传响应完全丢失源任务 ID 时，先在官网确认，再加 `--source-jobid ID`。无法判断时保留意图并显示官网链接；旧意图归档保留，不删除。

### 移动任务

移动任务时保留整个目录（包括隐藏的 `.charmm-gui/`）。找不到原位置时，程序按任务身份在当前目录及其子目录查找；其他位置可显式关联：

```bash
molsysforge jobs relink receptor-a /new/path/receptor-a
```

新任务内部保存相对路径；旧记录兼容读取，不自动迁移。多个副本不会自动选择，关联也不会重新提交任务。

## 任务与结果

默认 `build` 自动完成：

输入检查/化学转换 → 补氢与合并 → 上传 → CGenFF 参数化 → PPM/脂膜构建 → 下载 → 拓扑、环境和相对位姿验证。

处理进度显示在 stderr；终端 stdout 显示易读摘要，管道或 `--json` 输出机器可读 JSON。结果给出任务、归档和完整报告位置。安装了 GROMACS 时自动使用原始最小化 MDP 执行 `grompp -maxwarn 0`，不运行 MD；未安装时会明确显示未编译。

```bash
# 最近任务，无需记住中间文件路径
molsysforge jobs
molsysforge build-resume

# 多任务时，也可指定任务目录
molsysforge build-resume /path/to/run

# 默认后台运行，按需查看日志
molsysforge build --name receptor-a --protein protein.pdb --ligand bound.sdf
molsysforge jobs watch receptor-a
```

建模默认在后台运行，任务只占当前目录下的 `./<任务名>/`，`--out DIR` 可指定其他位置，日志为该目录的 `run.log`；用 `jobs watch NAME` 跟踪，Ctrl-C 只退出查看。脚本和 Slurm 使用 `molsysforge --foreground build ...` 获取最终退出码。旧任务位置不迁移，`jobs` 仍通过全局索引查找。主要结果是：

- `charmm-gui.tgz`：完整 CHARMM-GUI 模型归档，仅保留一份。
- `model/`：解压后的模型和模拟输入，仅保留一份。
- `report.txt`：可直接阅读的验收结论；详细证据保存在 `.charmm-gui/results/validation.json`。
- `inputs/`：实际使用的输入，`system-config.json` 区分 requested 和 applied 参数。

程序不会覆盖已有任务或删除原始结构。新任务的本地准备失败时，仅撤销本次创建的暂存内容，可修正后使用同名重新建模；远端任务、提交意图和未知 POST 不会因此被清除。报告缓存核对归档、实际模型、输入、配置和编译产物。升级后可查看历史报告及其原验收版本；显式重新验收使用当前版本。

模型解压完成后才交付为 `model/`，中断可恢复。修改模型会使旧验收结论失效。新任务原地更新报告时，用户编辑过的 `report.txt` 和 `README.txt` 会先保存为 `.user-edited`（必要时带编号），再生成报告；这些备注不影响验收证据。修改过的模型、`inputs/system-config.json` 和已有独立导出副本仍不会被覆盖，需自行保留修改或导出到新的 `--to` 目录。

等待循环默认轮询预算 6 小时，常规查询间隔 30 秒；`--max-wait` 和 `--interval` 可调整。同步 POST、退避和本地验收不受这个预算硬性打断，预算到时也不取消远端任务；使用 `jobs resume NAME` 继续同一任务。

后台启动返回码 0 只表示已启动；`jobs status NAME` 查看当前状态。前台模式返回码 0 也可能是 `--no-wait` 下的运行中状态。完整完成需看到 `state: validated`；2 表示错误或验证失败，130 表示中断或退出查看。

`--wait/--no-wait` 是保留的兼容选项，常用帮助不再展示。它们与 `--foreground` 作用不同：`--no-wait` 只推进一轮，可能在建膜仍运行时返回，之后要显式 resume；不建议用它代替默认后台运行。`--foreground` 在默认等待模式下才适合脚本等待最终结果。

### 后台运行

`build`、`build-resume` 和 `jobs resume` 默认在后台运行。启动前在前台完成本地准备和登录检查；启动后显示任务名、PID、日志和查看命令。关闭终端不影响任务，退出 `watch` 也不会停止建模。

```bash
molsysforge jobs list
molsysforge jobs watch receptor-a   # Ctrl-C 仅退出查看
molsysforge jobs status receptor-a
molsysforge --foreground build system.yaml --name receptor-b
molsysforge --foreground jobs resume receptor-b  # 脚本/Slurm：等待并返回最终退出码
```

`jobs status/list` 区分本地进程与远端记录：没有活动运行锁时，不把旧的 `running` 阶段当成当前仍在执行；未查询官网时，远端阶段标为“上次记录”。旧错误记录也按类别区分远端失败、本地失败、暂停与未知提交。JSON 保留原字段，新增 `execution_summary` 和只读 `submission_evidence`；诊断不修改提交意图或重发请求。

后台进程结束时，macOS 尝试系统通知，Linux 桌面在可用时使用 `notify-send`。通知不发送账户或结构内容；缺少通知服务、无桌面的服务器或发送失败均不影响任务结果。服务器上可用 `jobs watch NAME` 或 `tail -f NAME/run.log` 查看进度；暂不发送邮件或 webhook。

### 任务目录与结果

新任务在运行命令的当前目录创建 `./<任务名>/`，`--out DIR` 可指定完整任务目录。压缩包和解压模型各只存一份，直接下载和验收到这个目录，不另建 `charmm-gui-runs/<任务名>/`，不在完成时复制一遍。

```text
receptor-a/
  charmm-gui.tgz       官网原始压缩包
  model/              解压模型和模拟输入
  previews/           自动生成的 PNG 预览，不再复制一份模型坐标
  report.txt          验收结论
  inputs/             实际上传的结构；system-config.json 区分 requested/applied
  run.log             完整日志，可以 tail -f
  README.txt
  .charmm-gui/        状态、提交意图、快照、下载回执和哈希证据
```

完成摘要显示任务目录。请保留整个目录，删除唯一的归档或内部证据会使验收报告无法复核。全局任务索引单独保存在 `~/.local/share/molsysforge/index/`（遵循 `XDG_DATA_HOME`）；登录会话仍在 `~/.config/molsysforge/`。索引不包含账户或结构副本，`jobs` 可在任意目录查询。旧任务仍按原布局读取，不自动搬迁。

```bash
molsysforge -h            # 快速引导
molsysforge build -h      # 输入组合和建模参数
molsysforge jobs          # 任务及结果位置
molsysforge jobs status receptor-a
molsysforge jobs resume receptor-a
molsysforge jobs report receptor-a
molsysforge jobs report receptor-a --format text
molsysforge jobs report receptor-a --format html --out result.html
molsysforge build-resume  # 继续最近任务
```

主要输出为任务目录内的 `charmm-gui.tgz`、`model/` 和 `report.txt`；完整 JSON 验收证据在 `.charmm-gui/results/validation.json`。检测到 GROMACS 时自动执行输入编译检查，不运行 MD。

终端和报告分别展示请求设置与提交记录；例如 NTER 自动回退为 GLYP 时显示 `NTER → GLYP`。提交结果未知或只有历史记录时会明确标注，不把请求值当作已应用值。`inputs/system-config.json` 保留原始 requested/applied 字段，并新增按链整理的 `parameter_summary`。

### 导出与整理

```bash
molsysforge jobs export receptor-a
molsysforge jobs export receptor-a --to ./my-model
```

新任务 `jobs export NAME` 只更新人类可读报告，不复制大文件；显式 `--to` 才创建独立结果副本。改过的 `report.txt` 和 `README.txt` 会先保留为 `.user-edited` 文件，再生成新报告。模型和输入配置的改动不会被覆盖。旧任务 `export` 保留原有独立导出行为。`--to` 指定目录本身，不是父目录；其他任务的目录或用户改动过的独立导出文件不会被覆盖。

旧任务导出保留报告中的原验收版本，仍核对归档、输入、参数和编译产物，不视为新版重新验收。

验收未通过的任务也可交付诊断报告，报告和终端仍明确显示失败，不会标成通过。尚未完成下载及验收的任务不能导出。成功下载后清理本次 `.download-*` 与 `.normalized-*`；导出及下载恢复时，也会清理与已验证归档字节完全匹配的历史临时副本。失败或不匹配的响应保留用于诊断，不做全目录清理。

不再需要的本地索引可用 `jobs forget NAME` 查看计划，确认后加 `--yes` 归档；任务文件全部保留。可用 `jobs relink NAME /path/to/NAME` 恢复注册。运行中或提交结果不明的任务不能清理索引；此命令不取消官网任务，也不释放模型占用的磁盘空间。

需要连同任务目录一起整理时，`jobs clean NAME` 默认只预览，`--yes` 才将整个不活动任务移到旁边的 `.charmm-gui-trash/<操作编号>/task/`，不复制或永久删除文件。`jobs restore 操作编号` 预览恢复，确认后加 `--yes`；`--to 新目录 --no-register` 可在原位置或名称被占用时只恢复文件。隔离不会释放磁盘空间，不取消官网任务；活动任务、未知提交和未完成批次成员会被保护。详细限制见[恢复说明](RECOVERY.zh-CN.md)。

## 批量、扫描与多组分

批量建模使用 [清单示例](../examples/batch.yaml)：

```bash
molsysforge batch batch.yaml --out runs/campaign --dry-run
molsysforge batch-resume runs/campaign --max-active 2
molsysforge batch-status runs/campaign
```

每项自动验收，批次自动生成 JSON/CSV 汇总。

批量清单支持与 build 一致的 v2 分节参数，旧 v1 保持兼容；`batch --name series-a`、`sweep --name scan-a` 为容器命名。CLI dry-run 不登记全局任务列表，实际 resume 时才登记。TTY 的 batch/sweep/status/preview 显示摘要；管道和 `--json` 保持机器输出。修正未提交的本地输入失败后，可用 `batch-resume DIR --retry-failed-local`；已有部分目录或提交证据时不重建。详见 [批量流程](BATCH.zh-CN.md)。

本地预检、三视图 PNG、参数扫描与多组分：

```bash
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf
molsysforge preview receptor-a
molsysforge sweep sweep.yaml --dry-run
molsysforge sweep-resume SCAN_DIR --max-active 2
molsysforge build --complex bound.pdb --components components.yaml
```

扫描使用 [清单示例](../examples/sweep.yaml)，复用核验过的前处理；[多组分清单](../examples/components.yaml) 为实验性入口。不在本地自动运行最小化、平衡或生产模拟。

批次和扫描是多任务容器，默认放在当前目录的 `./<名称>/`（未命名时为 `./batch-…/` 或 `./sweep-…/`），每个子任务内使用同样的单目录布局；独立 `preview` 输出在 `charmm-gui-previews/`。批次调度保持前台运行方式。

每个 CHARMM-GUI 账号在本机所有命令中同时最多运行 3 个任务。官网本身会以“You cannot submit more than 3 CHARMM-GUI projects simultaneously”拒绝同一账号的第 4 个并行项目。其余 `build` 或续跑命令会等待空闲名额；批量和扫描中的成员以 `waiting_account_slot`（等待账号并发名额）状态排队。

## 语言与输出

支持中文与英文，默认英文。自动检测优先级为 `--lang` > `MOLSYSFORGE_LANG` > `LANGUAGE`（按冒号分隔顺序）> `LC_ALL` > `LC_MESSAGES` > `LANG`。中文区域映射为中文，其他语言映射为英文；空值、`C`、`POSIX`（包括 `C.UTF-8`）跳过并继续检测。

```bash
molsysforge --lang zh login
molsysforge --lang en build -h
molsysforge --json jobs status receptor-a

# 手动固定当前终端语言，不改系统 locale
export MOLSYSFORGE_LANG=zh  # 中文；改为 en 切换英文
# unset MOLSYSFORGE_LANG   # 恢复按系统语言自动检测
```

全局参数可放在子命令前或后。login、check、build/build-resume、status、update 和 jobs list/status/resume 在交互终端显示易读摘要；重定向、管道、未注册摘要的命令及 `--json` 保持 JSON 输出。JSON 字段名、结构及错误 category 不翻译。`jobs report --format text/html` 可显式选择报告格式。服务器语言为 C 或英文时，可在 `~/.bashrc` 设置 `export MOLSYSFORGE_LANG=zh`，再打开新终端。尚未迁移的旧英文文案见 [清单](I18N-TODO.zh-CN.md)。

## 科学边界与验证

本工具不做分子对接、不自动选择质子化状态或修补缺失片段；配体需要可靠的化学定义。格式修复不等于修复化学结构。验收和 GROMACS 输入编译通过，不代表体系已充分最小化、平衡或完成生产模拟。使用者须审核结构、力场参数和模拟设置；官网接口变化可能需要适配。

底层真实测试已完成 CrtW–β-carotene、POPC、KCl 0.10 M 建模：367489 原子、942 POPC、78620 水、143 K⁺ 和 144 Cl⁻；配体 40 个重原子及完整连接图保留，最终蛋白拟合后的配体 RMSD 0.308 Å，GROMACS 2024.4 `grompp -maxwarn 0` 通过。盐条件错误的旧模型被正确拒绝。

原始复合物直接建模复测也已完成。0.4.0 对两份独立真实归档完成叶层、参数评分、CHARMM 日志和 GROMACS 验收；批次复用两份已完成归档的恢复验收也通过。详见 [测试记录](TESTING.zh-CN.md)。

**验证通过不是生产模拟认证。** 服务器短最小化仍有 bent-improper 警告，未证明充分收敛或平衡。本次输出使用 HMR、生产 MDP 为 4 fs 和 303.15 K；这些不是本工具保证不变的默认值。需审查质子化、取向、配体参数、质量重分配、约束和完整平衡流程。报告始终保留 `scientific_correctness_verified: false`。

证据和兼容性修复见 [RESEARCH.md](../RESEARCH.md)。测试记录、目录清单及发布验收见 [docs/TESTING.md](TESTING.zh-CN.md)。

## 开发

`commands/` 放子命令处理，`pipeline/` 放建模流程，`remote/` 放官网访问，`chem/` 放结构规范化和化学检查，`store/` 放任务、索引、交付和会话管理，`presentation/` 放终端摘要与报告，`locales/` 放双语文案。包顶层旧模块仅保留兼容导入入口。发行安装包仅放 GitHub Releases；版本历史见 [CHANGELOG](../CHANGELOG.md)。

```bash
python -m pip install '.[chem]'
MOLSYSFORGE_LANG=en python -m unittest discover -s tests -q
MOLSYSFORGE_LANG=zh python -m unittest discover -s tests -q
```

```bash
python -m pip install -e '.[chem]'
python -m unittest discover -s tests -v
python3 scripts/build_release.py --out dist/new-release
```

YAML、官方 token、自定义会话、已准备 job ID 及低层诊断见 [docs/ADVANCED.md](ADVANCED.zh-CN.md)。发布包不含私有 CrtW PDB，因此依赖该文件的集成测试会明确跳过；合成数据测试继续运行。

命名任务、错误分类及恢复操作见 [恢复说明](RECOVERY.zh-CN.md)；多体系清单、并发和汇总见 [批量建模](BATCH.zh-CN.md)。

```text
molsysforge/   CLI、输入化学、认证、HTTP/API、任务管理、验证
tests/            离线回归测试
scripts/          用户级安装与白名单发布构建
install.sh        一键安装入口
docs/             安装、高级用法、完整性及测试说明（中英文）
examples/         高级 YAML 示例
README.md         英文主手册
README.zh-CN.md   中文主手册
RESEARCH.md       接口调研及真实建模证据
```

## 免责声明与负责任使用

本项目面向科研与教学，属于实验性工具，非 CHARMM-GUI 官方软件。建模结果须由使用者独立审核，不构成医疗、临床或其他专业建议，也不保证适用于任何特定目的。

使用者应自行确保具有账户、输入数据及第三方服务的合法使用权限，遵守适用法律、科研伦理和 CHARMM-GUI 等服务的使用条款。不得从事违法、未经授权的访问、绕过访问限制、损害第三方权益或干扰服务运行等滥用行为。使用者对其输入、操作、结果应用及相关后果自行负责；作者及维护者不认可或授权任何违法或不当使用。

本软件按“现状”提供，不作任何明示或默示保证。在适用法律允许的最大范围内，作者及维护者不对使用或无法使用本软件造成的损失承担责任，包括数据丢失、结果错误、服务中断及其他损害。
