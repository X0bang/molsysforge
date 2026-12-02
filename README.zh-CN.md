# charmm-gui-cli

[English](README.md) | **简体中文**

[![Tests](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/charmm-gui-cli)](https://github.com/X0bang/charmm-gui-cli/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**一条命令构建膜蛋白–配体体系。** 输入蛋白结构和结合态配体，charmm-gui-cli 交给 CHARMM-GUI 构建，返回已溶剂化、加离子、可直接用于模拟的脂双层体系。全程无需浏览器、无需逐页填写向导，也无需手工管理中间文件。

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="膜蛋白–配体体系的组装过程：先是蛋白和配体，然后是脂双层，最后是水和离子"></p>

```bash
charmm-gui-cli login
charmm-gui-cli build --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf \
  --upper POPE:POPG=7:3 --lower POPE:POPG=7:3 --salt KCl --salt-concentration 0.15
```

## 功能

- **一条命令，端到端。** 本地预处理、上传、配体参数化、膜组装、下载和验收作为一个任务在后台完成。
- **提交前检查输入。** 在本地检查 altloc、末端、组氨酸状态、主链断裂、金属，以及来自 SDF、mol2 或 PDBQT 的配体键连图和立体化学。不按距离推断化学键；输入有歧义时直接拒绝并说明原因。
- **续跑不重复提交。** 每次提交前先记录提交意图。网络故障、会话过期或运行中断后，任务从最后确认的步骤继续；结果未知的请求绝不会被发送第二次。
- **逐个验收体系。** 检查组成、盒子、离子、电荷和 CHARMM 各步日志，并将配体的键连图和位姿与输入比对；检测到 GROMACS 时自动运行 `grompp`。
- **批量与参数扫描。** 脂质组成扫描和多体系任务可无人值守运行，提交自动节流，并生成 JSON/CSV 汇总。
- **完整溯源。** 预处理输入、参数和归档均以哈希封存；每个任务目录都记录请求了什么、实际应用了什么、服务器返回了什么。
- **适合共享计算环境。** 可登记多个 CHARMM-GUI 账号，便于在 HPC 上部署；每个任务始终使用启动它的账号。终端输出支持中英文，脚本调用可输出 JSON。

## 准确性

charmm-gui-cli 构建的体系与 CHARMM-GUI 网页端手动构建的体系一致。在一项预先登记判据的 benchmark 中，以相同输入与网页手动构建的体系比较：

| | 结果 |
|---|---|
| 蛋白定位 | Cα RMSD 0.10–0.14 Å，倾角差 ≤ 0.07°（7 组比对） |
| 膜环境 | 单脂面积、水合度、离子浓度和脂质比例均在容差内 |
| 配体 | 键连图和全部双键构型一致，位姿 RMSD 0.12–0.43 Å（8 个体系） |
| 重复性 | 跨 2 个账号的 5 次构建，脂质数和盒子尺寸完全相同 |
| 故障恢复 | 8 个任务经历网络故障、人工中断和被拒的续跑：共 16 个远端任务，无一重复提交 |

体系规模取决于膜的输入方式：CLI 指定横向 margin，手动构建指定脂质个数。完整方案、图表和数据见 [benchmark](benchmark/README.zh-CN.md)。

## 安装

Ubuntu 22.04+ 或 macOS，Python 3.10+：

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git
cd charmm-gui-cli
bash install.sh
```

安装程序自带运行环境（含 RDKit），不改动系统 Python。源码包也可从 [GitHub Releases](https://github.com/X0bang/charmm-gui-cli/releases) 下载。

## 文档

| 文档 | 内容 |
| --- | --- |
| [功能与使用](docs/FEATURES.zh-CN.md) | 建模流程、输入、任务、恢复、输出、语言 |
| [INSTALL](docs/INSTALL.zh-CN.md) | 安装、离线安装、升级 |
| [USAGE](docs/USAGE.zh-CN.md) | 分步使用指南 |
| [ADVANCED](docs/ADVANCED.zh-CN.md) | YAML 配置、多账号、会话续期、片段 |
| [BATCH](docs/BATCH.zh-CN.md) / [SWEEP](docs/SWEEP.zh-CN.md) | 批量建模与参数扫描 |
| [RECOVERY](docs/RECOVERY.zh-CN.md) | 命名任务、错误分类与恢复 |
| [Benchmark](benchmark/README.zh-CN.md) | 与 CHARMM-GUI 网页手动构建的等价性 |

所有文档均有英文版。版本历史见 [CHANGELOG](CHANGELOG.md)。

## 学术使用与引用

charmm-gui-cli 是独立客户端，不是 CHARMM-GUI 官方软件。它调用 CHARMM-GUI 的 REST API，API 未开放的步骤通过网页界面完成。CHARMM-GUI 对学术和政府用途免费，见[其许可条款](https://www.charmm-gui.org/?doc=license_cgui)。发表使用本工具构建的体系时，请引用 Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945)。

本软件按现状提供，用于科研和教学。使用条款见[功能与使用](docs/FEATURES.zh-CN.md#免责声明与负责任使用)。

## 许可证

[GPL-3.0-only](LICENSE)。Copyright (c) 2026 X0bang。
