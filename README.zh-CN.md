# charmm-gui-cli

[English](README.md) | **简体中文**

[![Tests](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/charmm-gui-cli)](https://github.com/X0bang/charmm-gui-cli/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**一条命令构建膜蛋白–配体体系。** 给它蛋白和配体，拿回可以直接模拟的 CHARMM-GUI 膜体系。不用浏览器，不用填向导，不用一页页点击。

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="膜蛋白–配体体系的组装过程：先是蛋白和配体，然后是脂双层，最后是水和离子"></p>

```bash
charmm-gui-cli login
charmm-gui-cli build --protein protein.pdb --ligand ligand.sdf
```

## 功能

- **一条命令，从头到尾。** 从结构文件到下载好的完整体系，全程在后台完成。
- **先查输入。** 结构在本地检查后才提交，有问题几秒钟内就会指出，不用等上一小时才失败。
- **断了能接着跑。** 网络中断或运行被打断后自动续跑，同一个任务不会被提交两次。
- **结果逐个验收。** 每个体系都会对照你的请求核验，包括配体。
- **批量也省心。** 批量建模和参数扫描可以无人值守地运行。
- **可复现。** 每个任务都完整记录体系是怎么建出来的。

## 准确性

charmm-gui-cli 构建的体系与 CHARMM-GUI 网页端手动构建的体系一致，详见 [benchmark](benchmark/README.zh-CN.md)。

## 安装

Ubuntu 或 macOS，Python 3.10+：

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git
cd charmm-gui-cli
bash install.sh
```

完整用法见[功能与使用](docs/FEATURES.zh-CN.md)。

## 文档

| 文档 | 内容 |
| --- | --- |
| [功能与使用](docs/FEATURES.zh-CN.md) | 建模、任务管理和全部选项 |
| [INSTALL](docs/INSTALL.zh-CN.md) | 安装与升级 |
| [ADVANCED](docs/ADVANCED.zh-CN.md) | 配置文件、多账号、长任务 |
| [BATCH](docs/BATCH.zh-CN.md) / [SWEEP](docs/SWEEP.zh-CN.md) | 批量建模与参数扫描 |
| [Benchmark](benchmark/README.zh-CN.md) | 与 CHARMM-GUI 网页手动构建的对比 |

所有文档均有英文版。版本历史见 [CHANGELOG](CHANGELOG.md)。

## 学术使用与引用

charmm-gui-cli 是独立客户端，不是 CHARMM-GUI 官方软件。CHARMM-GUI 对学术和政府用途免费，见[其许可条款](https://www.charmm-gui.org/?doc=license_cgui)。发表使用本工具构建的体系时，请引用 Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945)。使用条款见[功能与使用](docs/FEATURES.zh-CN.md#免责声明与负责任使用)。

## 许可证

[GPL-3.0-only](LICENSE)。Copyright (c) 2026 X0bang。
