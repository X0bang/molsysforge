# charmm-gui-cli

**English** | [简体中文](README.zh-CN.md)

[![Tests](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/charmm-gui-cli)](https://github.com/X0bang/charmm-gui-cli/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**Membrane protein–ligand systems from one command.** Give it a protein and a ligand; get back a CHARMM-GUI membrane system ready to simulate. No browser, no wizard, no clicking.

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="A membrane protein–ligand system assembling: protein and ligand, then the lipid bilayer, then water and ions"></p>

```bash
charmm-gui-cli login
charmm-gui-cli build --protein protein.pdb --ligand ligand.sdf
```

## Features

- **One command, end to end.** From your structure files to a finished, downloaded system, running in the background.
- **Catches input problems first.** Structures are checked locally before anything is sent, so a bad input fails in seconds rather than after an hour.
- **Picks up where it stopped.** Network drops and interrupted runs resume automatically, without submitting the same job twice.
- **Checks what comes back.** Every system is verified against what you asked for, ligand included.
- **Scales to many systems.** Batches and parameter sweeps run unattended.
- **Reproducible.** Every task keeps a complete record of how its system was built.

## Accuracy

Systems built by charmm-gui-cli match those built by hand on the CHARMM-GUI website. See the [benchmark](benchmark/README.md).

## Installation

Ubuntu or macOS with Python 3.10+:

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git
cd charmm-gui-cli
bash install.sh
```

Then see [Features and usage](docs/FEATURES.md) for the full guide.

## Documentation

| Document | Contents |
| --- | --- |
| [Features and usage](docs/FEATURES.md) | Full guide to building, tasks and options |
| [INSTALL](docs/INSTALL.md) | Installation and upgrades |
| [ADVANCED](docs/ADVANCED.md) | Configuration files, multiple accounts, long jobs |
| [BATCH](docs/BATCH.md) / [SWEEP](docs/SWEEP.md) | Many systems at once |
| [Benchmark](benchmark/README.md) | Comparison with manual CHARMM-GUI builds |

All guides are also available in Chinese. Version history: [CHANGELOG](CHANGELOG.md).

## Academic use and citation

charmm-gui-cli is an independent client, not official CHARMM-GUI software. CHARMM-GUI is free for academic and governmental use; see [its license](https://www.charmm-gui.org/?doc=license_cgui). If you publish systems built with this tool, please cite Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945). Terms of use: [Features and usage](docs/FEATURES.md#disclaimer-and-responsible-use).

## License

[GPL-3.0-only](LICENSE). Copyright (c) 2026 X0bang.
