# molsysforge

[English](README.md) | **简体中文**

[![Tests](https://github.com/X0bang/molsysforge/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/molsysforge/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/molsysforge)](https://github.com/X0bang/molsysforge/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**一条命令完成膜蛋白–配体体系的构建。** molsysforge 将蛋白结构与结合态配体提交至 CHARMM-GUI，返回已完成溶剂化和离子添加、可直接用于分子动力学模拟的膜体系，全程无需浏览器操作。

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="膜蛋白–配体体系的组装过程：先是蛋白和配体，然后是脂双层，最后是水和离子"></p>

## 工作流程

<p align="center"><img src="docs/images/workflow.zh-CN.png" width="880" alt="工作流程：蛋白与配体、本地预检、CHARMM-GUI、下载、验收、可直接模拟的体系"></p>

## 快速开始

```bash
git clone https://github.com/X0bang/molsysforge.git && cd molsysforge
bash install.sh                     # Ubuntu 或 macOS，Python 3.10+
# 或在自己的 venv 中：pip install "molsysforge[chem]"

molsysforge login
molsysforge build --protein protein.pdb --ligand ligand.sdf
```

完整用法见[功能与使用](docs/FEATURES.zh-CN.md)。

molsysforge 原名 charmm-gui-cli。已有安装在新源码目录中运行一次 `bash install.sh` 即可升级，`charmm-gui-cli` 命令、已保存的登录、配置与任务记录均予保留，详见[从 charmm-gui-cli 升级](docs/INSTALL.zh-CN.md#从-charmm-gui-cli-升级)。

## 功能

- **端到端自动化。** 体系的构建、下载与验收均在后台自动完成。
- **提交前预检。** 输入结构经本地检查后才提交，问题可在早期发现。
- **中断可恢复。** 网络中断或运行中止后可从断点继续，且不会重复提交任务。
- **结果自动验收。** 每个体系均依据建模请求进行核验，包括配体结构。
- **批量构建与参数扫描。** 支持多体系批量构建和参数扫描，可无人值守运行。
- **构建过程可追溯。** 每个任务完整记录体系的构建过程，便于复现。

## 准确性

molsysforge 构建的体系与 CHARMM-GUI 网页端手动构建的体系在身份、蛋白定位和膜环境上一致。体系规模不同，因为 Quick Bilayer API 按横向 margin 确定膜的大小；使用相同脂质数时，网页端构建的体系规模相同。详见 [benchmark](benchmark/README.zh-CN.md)。

<p align="center"><img src="benchmark/figures/figure1.png" width="880" alt="Benchmark 主图：相同输入下 CLI 与 CHARMM-GUI 网页端手动构建的对比"></p>

## 文档

| 文档 | 内容 |
| --- | --- |
| [功能与使用](docs/FEATURES.zh-CN.md) | 建模、任务管理与全部选项 |
| [INSTALL](docs/INSTALL.zh-CN.md) | 安装与升级 |
| [ADVANCED](docs/ADVANCED.zh-CN.md) | 配置文件、多账号、长时间任务 |
| [BATCH](docs/BATCH.zh-CN.md) / [SWEEP](docs/SWEEP.zh-CN.md) | 批量建模与参数扫描 |
| [网页 Membrane Builder](docs/WEB-BUILDER.zh-CN.md) | Quick Bilayer API 之外的设置（实验性） |
| [Python API](docs/PYTHON-API.zh-CN.md) | 供脚本和 notebook 使用的 `molsysforge.client`（实验性） |
| [MCP 与 agent skill](docs/MCP.zh-CN.md) | 供 AI agent 调用的 `molsysforge mcp`，以及 `skills/molsysforge/SKILL.md` |
| [Benchmark](benchmark/README.zh-CN.md) | 与 CHARMM-GUI 网页端手动构建的对比 |

所有文档均提供英文版。版本历史见 [CHANGELOG](CHANGELOG.md)。

## 限制

- **Quick Bilayer API 的设置。** molsysforge 默认通过 CHARMM-GUI Quick Bilayer API 组装膜体系。该 API 固定启用氢质量重分配（HMR），生成的生产阶段输入采用 4 fs 步长和 303.15 K，并按横向 margin 确定膜的大小，这些都无法通过 API 修改。
- **网页 Membrane Builder（实验性）。** 设置 `builder: web`（或 `--builder web`）后，molsysforge 改为填写官网 Membrane Builder 的表单，可以按脂质个数或盒子边长定尺寸，选择膜构建方法、官网离子库中的多种盐及放置方式、CHARMM36m/CHARMM36/AMBER 力场、HMR、WYF、多位点 Ca²⁺、温度、系综、模拟引擎和 PME 网格；最终校验会从归档中核对每一项设置是否生效，少数在归档中的证据形式还没见过的选项会列出供复核。批量、参数扫描和多组分建模暂不支持这种方式。它依赖官网的表单，官网改版时建模会停下，直到 molsysforge 更新。见[网页 Membrane Builder](docs/WEB-BUILDER.zh-CN.md)。
- **并发。** 每个 CHARMM-GUI 账号同时最多运行 3 个任务（官网自身的限制），其余任务等待空闲名额。

## 学术使用与引用

molsysforge 是独立客户端，并非 CHARMM-GUI 官方软件。通过本工具使用 CHARMM-GUI 时，须遵守 [CHARMM-GUI 许可条款](https://www.charmm-gui.org/?doc=license_cgui)；该条款仅允许免费用于学术和政府用途。发表使用本工具构建的体系时，请引用 Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945)。使用条款见[功能与使用](docs/FEATURES.zh-CN.md#免责声明与负责任使用)。

## 许可证

[GPL-3.0-only](LICENSE)。Copyright (c) 2026 X0bang。
