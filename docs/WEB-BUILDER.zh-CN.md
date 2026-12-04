# 网页 Membrane Builder（`builder: web`，实验性）

[English](WEB-BUILDER.md) | **中文**

molsysforge 默认用 CHARMM-GUI 的 Quick Bilayer API 建膜。设置 `builder: web` 后，改为在官网上依次填写 Membrane Builder 第 2–6 步的表单，也就是在浏览器里手动操作时用的那些表单。这样可以使用 API 无法设置的选项。

## 当前状态

实验性功能。已经可用的和尚未完成的：

- 可用：从 `version: 2` 的 YAML 配置或命令行参数提交第 2–6 步，每一步只提交一次；归档会自动下载，经过与 API 建膜相同的最终校验，另外还核对官网是否应用了每一项设置。2026 年 12 月用 CLI 完整跑通两次：一次按脂质个数、KCl、CHARMM36m、HMR 和 WYF；一次按边长、CaCl2、CHARMM36、310 K、GROMACS + OpenMM。
- 尚未支持：[批量](BATCH.zh-CN.md)、[参数扫描](SWEEP.zh-CN.md)和[多组分](COMPONENTS.zh-CN.md)建模仍只走 API。NPAT 和 NPγT 系综可以提交，但它们在 GROMACS 里的压力耦合只报告供复核，不做核对。

## 为什么用它

| 设置 | Quick Bilayer API（`builder: api`） | 网页（`builder: web`） |
|---|---|---|
| 膜的大小 | 按蛋白周围的侧向留白 | 按每叶脂质个数，或按比例加初始盒长 |
| 离子放置 | 不可选 | distance 或 Monte-Carlo |
| 力场 | 不可选 | CHARMM36m 或 CHARMM36 |
| 氢质量重分配（HMR） | 固定开启，4 fs 步长 | 可开可关 |
| 温度 | 303.15 K | 任意正值 |
| 系综、模拟引擎、WYF | 不可选 | 可选 |

## 配置

从[网页模板](../examples/web-build.yaml)开始。输入部分（`protein`、`ligand`、`ligand_resname`、`ligand_hydrogens`、`preparation`、`input_options`）与[默认模板](../examples/default-build.yaml)相同，见[用 YAML 配置文件建模](ADVANCED.zh-CN.md#用-yaml-配置文件建模)。

```yaml
version: 2
builder: web
membrane:
  size: counts                  # counts | length（必填）
  upper: "POPE:POPG=177:76"     # counts：每叶脂质个数；length：比例
  lower: "POPE:POPG=168:72"
  water_padding_A: 22.5
ions:
  type: KCl                     # KCl | NaCl | CaCl2 | MgCl2
  concentration_M: 0.15
  placement: monte_carlo        # distance（默认）| monte_carlo
simulation:
  hmr: true
  wyf: true
```

### `membrane`

- `size` 必须写明，因为它决定数字的含义。`counts` 时，`upper`/`lower` 写的是每叶各种脂质的个数，必须是整数。`length` 时写的是比例，另外用 `length_A`（Å）给出初始 X = Y 边长，官网会按组成调整。
- `water_padding_A`：Z 方向水层厚度，默认 22.5 Å。
- `margin_A` 只用于 API 建膜，这里写了会报错。脂质名称的检查与 API 相同，`allow_unknown_lipids` 的用法也相同。官网列表里没有的脂质会在第 3 步提交前被拦下。

### `ions`

- `type`：KCl、NaCl、CaCl2 或 MgCl2，默认 KCl。`concentration_M` 单位 mol/L，默认 0.15。体系电荷总是被中和。
- `placement`：`distance`（官网默认）或 `monte_carlo`。Monte-Carlo 慢得多：在约 17.8 万原子的体系上运行了 90 分钟以上。

### `simulation`（第 6 步）

没写的项使用官网默认值：

| 键 | 默认值 | 可选值 |
|---|---|---|
| `force_field` | `c36m` | `c36m`、`c36`（不支持 AMBER） |
| `engines` | `[gromacs]` | 必须包含 `gromacs`；还可加 `namd`、`amber`、`openmm`、`charmm_openmm`、`genesis`、`desmond`、`lammps`、`tinker` |
| `hmr` | `false` | `true` / `false`；为 `true` 时官网生成的生产输入使用 4 fs 步长 |
| `wyf` | `false` | `true` / `false`（WYF 阳离子-π 参数） |
| `temperature_K` | `303.15` | 正数 |
| `ensemble` | `npt` | `nvt`、`npt`、`npat`、`npgt` |
| `surface_tension` | `0` | 仅 `ensemble: npgt` 时可写，单位 dyne/cm |
| `charmm_minimization` | `true` | 生成输入时额外做 CHARMM 能量最小化 |

必须包含 GROMACS，因为最终校验读取的是 GROMACS 文件。CHARMM 输入总会生成。

本版本不设置的选项保持官网默认值：PPM 的旋转、平移细调，六角形盒子，单一脂质（均质）模式，AMBER 力场，多位点 Ca²⁺，P21，DOMDEC，手动指定 PME 网格。

配置错误会在本地上传之前报出，例如：没写 `size`、个数不是整数、`counts` 模式写了 `length_A`、盐或引擎不受支持、`builder: api` 时写了 `simulation` 或 `placement`。

### 命令行参数

同样的设置也可以写成参数，校验规则与 YAML 相同：

```bash
molsysforge build --protein protein.pdb --ligand bound.sdf --name receptor-a \
  --builder web --size counts --upper POPE:POPG=177:76 --lower POPE:POPG=168:72 \
  --salt KCl --ion-placement distance --force-field c36m --engines gromacs,openmm --hmr --wyf --temperature 303.15
```

`--size length` 时 `--upper`/`--lower` 写比例，另给 `--length`。不加 `--builder web` 时，网页专用参数（以及 CaCl2、MgCl2）会报错；加了 `--builder web` 时，`--margin` 会报错。

## 运行与恢复

```bash
molsysforge build system.yaml --dry-run      # 只做本地准备和检查
molsysforge build system.yaml --name receptor-a
molsysforge jobs status receptor-a
molsysforge jobs resume receptor-a
```

上传和 CGenFF 参数化与 API 建膜共用。从第 2 步起：

1. 每一步的表单都从官网返回的页面里读取，只改动本版本认识的控件。官网增删了控件时，建模会报错停下，不会猜测着填写。
2. 每一步只提交一次。提交前先写一个意图文件，同一步不会被提交两次。
3. 一步只有在它生成的文件出现在页面上（例如 `step4.3_ion.pdb`、`step5_assembly.psf`），并且页面给出下一步的表单时，才算完成。只出现下一步表单不够：即使某一步从没运行过，官网也会渲染出它之后的页面。
4. 某一步运行期间，官网会把与该任务有关的请求重定向到"limited"页面，或者在该步页面上显示"The CHARMM-GUI process is still running"。molsysforge 只用 GET 读取刚提交的那一步的页面，持续轮询。不影响该步运行的已知提示（例如"insertion method can not be used. Replacement method will be used instead"）会记录在任务里；其他错误文字会让建模停下。
5. 提交请求超时时（第 6 步经常超过默认的 900 秒，Monte-Carlo 放离子也是），不会重新提交：同一次运行继续读取该步的页面，等文件出现后继续。
6. 如果官网对某一步返回错误（例如"The number of lipid is too small"），建模带着这条信息停下；用同样的参数重新提交只会得到同样的错误。
7. `size: length` 时，molsysforge 先像浏览器一样调用页面的尺寸计算器（"Show the system info"，不做任何建模）得到脂质个数。如果官网对结果给出提示（例如"The lowerleaflet can have more lipids"），建模按人在确认框里点"继续"的方式进行，并把这条提示记在任务里供复核。
8. 如果官网明确没有运行某一步（任务空闲，但该步的文件不存在），这次提交会被保留为 `.refused-…` 文件，任务停下。确认账号上没有其他步骤在运行后，再运行 `jobs resume` 重新提交这一步。

在约 17.8 万原子的体系上观察到的运行时间：第 4 步建脂质层约 3.5 分钟，加水和 Monte-Carlo 离子 90 分钟以上，第 5 步约 1 分钟，第 6 步约 20 分钟。

## 结果

第 6 步完成后，官网上的这个任务本身就是建膜任务：归档通过 API 下载，与任务号绑定，并像 API 建膜一样做最终校验。最终校验还会读取归档，核对所请求的设置：力场、WYF、引擎和 HMR（`input.config.dat`），步长、温度和压力耦合（`gromacs/step7_production.mdp`），离子放置方式（`step4.3_ion.inp`），以及 `size: counts` 时每种脂质的确切个数。任何一项不符都判为校验失败。

## 账号与任务号

无论用哪种建膜方式，每个账号最多同时运行三个 CHARMM-GUI 任务。官网和 API 都只凭任务号允许访问，不检查任务由哪个账号创建。请像对待密码一样对待任务号：不要公开，含有任务号的日志也不要外传。
