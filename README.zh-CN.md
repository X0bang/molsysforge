# charmm-gui-cli

[English](README.md) | **简体中文**

[![Tests](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/charmm-gui-cli)](https://github.com/X0bang/charmm-gui-cli/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**一条命令完成膜蛋白–配体体系的构建。** charmm-gui-cli 将蛋白结构与结合态配体提交至 CHARMM-GUI，返回已完成溶剂化和离子添加、可直接用于分子动力学模拟的膜体系，全程无需浏览器操作。

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="膜蛋白–配体体系的组装过程：先是蛋白和配体，然后是脂双层，最后是水和离子"></p>

## 工作流程

<p align="center"><img src="docs/images/workflow.zh-CN.png" width="880" alt="工作流程：蛋白与配体、本地预检、CHARMM-GUI、下载、验收、可直接模拟的体系"></p>

整个流程作为一个任务运行。输入错误在提交前即于本地发现，返回的每个体系均经验收后才交付。

## 快速开始

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git && cd charmm-gui-cli
bash install.sh                     # Ubuntu 或 macOS，Python 3.10+

charmm-gui-cli login
charmm-gui-cli build --protein protein.pdb --ligand ligand.sdf
```

完整用法见[功能与使用](docs/FEATURES.zh-CN.md)。

## 功能

- **端到端自动化。** 体系的构建、下载与验收均在后台自动完成。
- **提交前预检。** 输入结构经本地检查后才提交，问题可在早期发现。
- **中断可恢复。** 网络中断或运行中止后可从断点继续，且不会重复提交任务。
- **结果自动验收。** 每个体系均依据建模请求进行核验，包括配体结构。
- **批量构建与参数扫描。** 支持多体系批量构建和参数扫描，可无人值守运行。
- **构建过程可追溯。** 每个任务完整记录体系的构建过程，便于复现。

## 准确性

charmm-gui-cli 构建的体系与 CHARMM-GUI 网页端手动构建的体系一致，详见 [benchmark](benchmark/README.zh-CN.md)。

<p align="center"><img src="docs/images/accuracy.zh-CN.png" width="880" alt="左：CLI 与网页端构建的蛋白模型叠合，并标出两者的脂质磷酸平面；右：7 组比对的定位与膜环境指标，均在容差以内"></p>

## 文档

| 文档 | 内容 |
| --- | --- |
| [功能与使用](docs/FEATURES.zh-CN.md) | 建模、任务管理与全部选项 |
| [INSTALL](docs/INSTALL.zh-CN.md) | 安装与升级 |
| [ADVANCED](docs/ADVANCED.zh-CN.md) | 配置文件、多账号、长时间任务 |
| [BATCH](docs/BATCH.zh-CN.md) / [SWEEP](docs/SWEEP.zh-CN.md) | 批量建模与参数扫描 |
| [Benchmark](benchmark/README.zh-CN.md) | 与 CHARMM-GUI 网页端手动构建的对比 |

所有文档均提供英文版。版本历史见 [CHANGELOG](CHANGELOG.md)。

## 学术使用与引用

charmm-gui-cli 是独立客户端，并非 CHARMM-GUI 官方软件。CHARMM-GUI 对学术和政府用途免费，见[其许可条款](https://www.charmm-gui.org/?doc=license_cgui)。发表使用本工具构建的体系时，请引用 Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945)。使用条款见[功能与使用](docs/FEATURES.zh-CN.md#免责声明与负责任使用)。

## 许可证

[GPL-3.0-only](LICENSE)。Copyright (c) 2026 X0bang。
