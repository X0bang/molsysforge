# 网页 Membrane Builder（`builder: web`，实验性）

[English](WEB-BUILDER.md) | **中文**

molsysforge 默认用 CHARMM-GUI 的 Quick Bilayer API 建膜。设置 `builder: web` 后，改为在官网上依次填写 Membrane Builder 第 2–6 步的表单，也就是在浏览器里手动操作时用的那些表单。这样可以使用 API 无法设置的选项。

## 当前状态

实验性功能。已经可用的和尚未完成的：

- 可用：从 `version: 2` 的 YAML 配置或命令行参数提交第 2–6 步，每一步只提交一次；归档会自动下载，经过与 API 建膜相同的最终校验，另外还核对官网是否应用了每一项设置。2026 年 12 月用 CLI 完整跑通两次：一次按脂质个数、KCl、CHARMM36m、HMR 和 WYF；一次按边长、CaCl2、CHARMM36、310 K、GROMACS + OpenMM。
- 第 4、6 步的其他选项于 2026-12-05 实跑：三行盐（含离子库里的 ZnCl2）、关闭穿插检查、多位点 Ca²⁺、DOMDEC、手动 PME 网格（CHARMM36m，GROMACS + OpenMM）；以及 AMBER FF19SB/Lipid21/OPC/GAFF2、Gasteiger 电荷、12-6-4 离子和 HMR（AMBER + GROMACS），后者通过了最终校验。这些选项都能从归档中核实。P21 在那个体系上让 CHARMM 在第 6 步异常终止（`step5_input` 的 SHAKE 报错）；插入法被官网对该体系禁用，无法实测。开启 P21 或插入法时，归档里的证据形式仍未见过，只报告供复核。
- 无论页面标记哪一行，官网总是用第一行盐中和电荷，所以 molsysforge 提交时把负责中和的盐放在第一行。
- 尚未支持：[批量](BATCH.zh-CN.md)、[参数扫描](SWEEP.zh-CN.md)和[多组分](COMPONENTS.zh-CN.md)建模仍只走 API。NPAT 和 NPγT 系综可以提交，但它们在 GROMACS 里的压力耦合只报告供复核，不做核对。

## 为什么用它

| 设置 | Quick Bilayer API（`builder: api`） | 网页（`builder: web`） |
|---|---|---|
| 膜的大小 | 按蛋白周围的侧向留白 | 按每叶脂质个数，或按比例加初始盒长 |
| 离子 | 一种盐，KCl 或 NaCl | 官网离子库中的多种盐；distance 或 Monte-Carlo 放置 |
| 力场 | 不可选 | CHARMM36m、CHARMM36 或 AMBER |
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
- `method`：第 4 步的膜构建方法，`replacement`（置换法，默认）或 `insertion`（插入法）。官网对部分体系禁用插入法，这时建模会在第 4 步提交前停下，需要用 `replacement` 新建任务。
- 第 3 步（尺寸），都是可选项：
  - `box`：`rectangular`（长方体，默认）或 `hexagonal`（六方）。官网只对 CHARMM、NAMD、GROMACS 支持六方盒，所以这时 `engines` 只能有 `gromacs` 和 `namd`。
  - `hydration_number`：每个脂质分子对应的水分子数（整数，至少 10），代替 `water_padding_A` 决定 Z 方向的水量。
  - `protein_projection`：`[upper]`、`[lower]` 或两者。把蛋白投影到膜面上，使它下方不放脂质小球；官网不推荐使用，除非必要。
  - `lipid_areas`：`upper`/`lower` 里脂质的每分子面积（Å²），例如 `{CHL1: 40}`；不写时用官网的值。
  - `optimized_dag_charges`、`optimized_tag_charges`：DAG、TAG 脂质使用官网的优化电荷。
  - 官网固定 X = Y（X:Y 比例框是只读的），禁用了单一脂质（均质）模式，也没有按质量百分比定水量；这些不是可选项。
- `orientation`（第 2 步，可选）：
  - `method`：`principal_axis`（第一主轴对齐 Z）或 `vector`（两个残基的连线对齐 Z，写成 `vector: [PROA:23, PROA:250]`；残基名从页面的残基列表读取）。不写 `method` 时由 `preparation.orientation`（`ppm` 或 `prepared`）决定。
  - `ppm_chains`：用 PPM 时只送这些链（默认全部）。
  - `rotate_x_deg`、`rotate_y_deg`、`translate_z_A`：定向后的旋转和平移；`flip: true` 沿 Z 轴上下翻转。
  - `pore_water`：`protein`（按蛋白几何生成孔道水）或 `cylinder`（另给 `pore_radius_A`）。

  ```yaml
  membrane:
    orientation: {method: vector, vector: [PROA:23, PROA:250], rotate_x_deg: 5}
    box: hexagonal
    hydration_number: 40
  ```
- `check_penetration`（默认 `true`）：第 4 步官网的脂质穿插检查。它的结果（穿过蛋白表面或环状基团的脂质尾链）在最终报告里列为复核项，不会判为失败。

### `ions`

- `type`：KCl、NaCl、CaCl2 或 MgCl2，默认 KCl。`concentration_M` 单位 mol/L，默认 0.15。体系电荷总是被中和。
- `salts`：多种盐或其他离子时代替 `type` 和 `concentration_M`。每一项写 `type`（上面四种之一），或者用官网离子库里的残基名写 `cation` 和 `anion`，再加 `concentration_M`。可以有一项写 `neutralizing: true`；不写时由第一项中和体系电荷。官网总是用第一行中和，所以负责中和的盐会被放到第一行提交。官网离子库有 65 种阳离子（碱金属、碱土金属、过渡金属、镧系金属和 `NH4`）和 14 种阴离子（`CLA`、`ACET`、`PO4`、`HPO4`、`H2PO4`、`SO4`、`HSO4`、`CO3`、`CO31`、`OH`、`FORA`、`ALF4`、`MES1`、`METO`）；名称在本地检查，第 4 步提交前还会和官网页面上的离子库比对。

  ```yaml
  ions:
    placement: distance
    salts:
      - {type: KCl, concentration_M: 0.15, neutralizing: true}
      - {cation: CAL, anion: CLA, concentration_M: 0.002}
  ```
- `placement`：`distance`（官网默认）或 `monte_carlo`。Monte-Carlo 慢得多：在约 17.8 万原子的体系上运行了 90 分钟以上。

### `simulation`（第 6 步）

没写的项使用官网默认值：

| 键 | 默认值 | 可选值 |
|---|---|---|
| `force_field` | `c36m` | `c36m`、`c36`、`amber` |
| `engines` | `[gromacs]` | 必须包含 `gromacs`；还可加 `namd`、`amber`、`openmm`、`charmm_openmm`、`genesis`、`desmond`、`lammps`、`tinker` |
| `hmr` | `false` | `true` / `false`；为 `true` 时官网生成的生产输入使用 4 fs 步长 |
| `wyf` | `false` | `true` / `false`（WYF 阳离子-π 参数） |
| `temperature_K` | `303.15` | 正数 |
| `ensemble` | `npt` | `nvt`、`npt`、`npat`、`npgt` |
| `surface_tension` | `0` | 仅 `ensemble: npgt` 时可写，单位 dyne/cm |
| `charmm_minimization` | `true` | 生成输入时额外做 CHARMM 能量最小化 |
| `multisite_calcium` | `false` | 多位点 Ca²⁺ 模型；仅 CHARMM 力场，`ions` 里要有 Ca²⁺，引擎限 `gromacs`、`namd`、`openmm` |
| `charmm_p21` | `false` | CHARMM 输入使用 P21 周期性边界；仅 CHARMM 力场。2026 年 12 月在一个蛋白-配体膜体系上测试时，它让 CHARMM 在第 6 步异常终止（SHAKE 报错） |
| `charmm_domdec` | `false` | CHARMM 输入使用 DOMDEC；仅 CHARMM 力场 |
| `pme_grid` | `auto` | `auto`，或三个正整数 `[x, y, z]`，写进 CHARMM 平衡输入；仅 CHARMM 力场 |
| `amber` | 见下表 | 仅 `force_field: amber` 时 |

必须包含 GROMACS，因为最终校验读取的是 GROMACS 文件。CHARMM 输入总会生成。

`force_field: amber` 时，用 `amber` 选择页面提供的 AMBER 力场：

| 键 | 默认值 | 可选值 |
|---|---|---|
| `protein` | `FF19SB` | `FF19SB`、`FF14SB`、`FF14SBonlysc` |
| `lipid` | `Lipid21` | `Lipid21`、`SLipids`、`Lipid17` |
| `water` | FF19SB 时 `OPC`，否则 `TIP3P` | `OPC`、`TIP3P`、`TIP4PEW`、`TIP4PD` |
| `ligand` | `GAFF2` | `GAFF2`、`GAFF`（OpenFF 需要上传 SDF，不支持） |
| `ligand_charge` | `bcc` | `bcc`、`abcg2`、`gas`、`mul` |
| `ion_12_6_4` | `false` | 12-6-4 离子参数 |

此时 `hmr` 对应 AMBER 自己的 HMR 选项。`engines` 必须包含 `amber`（以及 `gromacs`）：AMBER 力场下官网不写 CHARMM 输入，第 6 步是否完成要靠 AMBER 输入文件确认。AMBER 只允许 `amber`、`gromacs`、`openmm`、`namd`、`genesis`、`tinker` 这些引擎，FF19SB 时还不能用 `namd` 和 `tinker`；WYF、多位点 Ca²⁺、P21、DOMDEC 和手动 PME 网格是 CHARMM 选项，会报错。配体在第 6 步用 GAFF/GAFF2 参数化，因此不做 CGenFF 罚分复核。

本版本不设置的选项保持官网默认值：AMBER 的 DNA、RNA、糖链力场（这类体系不含这些分子），不加离子，以及官网自己固定或禁用的选项（X:Y 比例、单一脂质模式、按质量百分比定水量）。

配置错误会在本地上传之前报出，例如：没写 `size`、个数不是整数、`counts` 模式写了 `length_A`、盐或引擎不受支持、`builder: api` 时写了 `simulation` 或 `placement`。

### 命令行参数

同样的设置也可以写成参数，校验规则与 YAML 相同：

```bash
molsysforge build --protein protein.pdb --ligand bound.sdf --name receptor-a \
  --builder web --size counts --upper POPE:POPG=177:76 --lower POPE:POPG=168:72 \
  --salt KCl --ion-placement distance --force-field c36m --engines gromacs,openmm --hmr --wyf --temperature 303.15
```

`--size length` 时 `--upper`/`--lower` 写比例，另给 `--length`。不加 `--builder web` 时，网页专用参数（以及 CaCl2、MgCl2）会报错；加了 `--builder web` 时，`--margin` 会报错。

第 2、3、4、6 步的其他选项：

| 参数 | YAML |
|---|---|
| `--salts KCl=0.15,CAL:CLA=0.002` | `ions.salts`（第一项用于中和；代替 `--salt`） |
| `--lipid-method insertion` | `membrane.method` |
| `--no-penetration-check` | `membrane.check_penetration: false` |
| `--force-field amber --amber-protein FF14SB --amber-lipid … --amber-water … --amber-ligand … --amber-ligand-charge … --amber-12-6-4` | `simulation.force_field`、`simulation.amber` |
| `--multisite-calcium`、`--charmm-p21`、`--charmm-domdec` | `simulation.multisite_calcium`、`charmm_p21`、`charmm_domdec` |
| `--pme-grid 96,96,100` | `simulation.pme_grid` |
| `--align vector --align-vector PROA:23,PROA:250`、`--align principal_axis` | `membrane.orientation.method`、`vector`（不能和 `--orientation` 同用） |
| `--ppm-chains PROA,PROB` | `membrane.orientation.ppm_chains` |
| `--rotate-x`、`--rotate-y`、`--translate-z`、`--flip` | `membrane.orientation.rotate_x_deg`、`rotate_y_deg`、`translate_z_A`、`flip` |
| `--pore-water cylinder --pore-radius 8` | `membrane.orientation.pore_water`、`pore_radius_A` |
| `--box hexagonal` | `membrane.box` |
| `--nhydration 40` | `membrane.hydration_number` |
| `--xy-projection upper,lower` | `membrane.protein_projection` |
| `--lipid-areas CHL1=40` | `membrane.lipid_areas` |
| `--optimized-dag-charges`、`--optimized-tag-charges` | `membrane.optimized_dag_charges`、`optimized_tag_charges` |

[Python API](PYTHON-API.zh-CN.md) 里同样的选项写成关键字，例如 `salts=["KCl=0.15", "CAL:CLA=0.002"]`、`amber_protein="FF14SB"`、`pme_grid=[96, 96, 100]`。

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

第 6 步完成后，官网上的这个任务本身就是建膜任务：归档通过 API 下载，与任务号绑定，并像 API 建膜一样做最终校验。最终校验还会读取归档，核对所请求的设置：力场、WYF、引擎和 HMR（`input.config.dat`），步长、温度和压力耦合（`gromacs/step7_production.mdp`），离子放置方式（`step4.3_ion.inp`），每一行盐及其浓度和负责中和的那一行（`step2.2_ions_count.str`），PME 网格（`step6.*_equilibration.inp` 的 `ewald` 行），CHARMM 输入里的 P21 和 DOMDEC 关键字，多位点 Ca²⁺（GROMACS 拓扑里的 `CAM.itp`；此时钙的残基名是 CAM），AMBER 的各项选择（`input.config.dat` 里的 `leaprc` 文件和 Lipid21/OPC/12-6-4 条目，`comm.base.dat` 里 antechamber 命令的配体电荷方法），以及 `size: counts` 时每种脂质的确切个数。盒子类型和水层厚度从 `step3_size.str` 读取。任何一项不符都判为校验失败。AMBER 力场下 GROMACS 文件使用 AMBER 残基名，所以脂质、水和离子改在 CHARMM 组装结构（`step5_assembly.pdb`）里计数，并核对它与转换后的文件含有同样多的水分子和离子。归档形式还没见过的选项（P21、插入法，以及第 2 步的调整、水合数、蛋白投影、脂质面积、DAG/TAG 电荷）标为 `not_verified` 并给出复核提示。脂质穿插检查的结果（`step4_lipid_pentest.out`）是不阻断的复核项。

## 账号与任务号

无论用哪种建膜方式，每个账号最多同时运行三个 CHARMM-GUI 任务。官网和 API 都只凭任务号允许访问，不检查任务由哪个账号创建。请像对待密码一样对待任务号：不要公开，含有任务号的日志也不要外传。
