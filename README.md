# charmm-gui-cli

**English** | [简体中文](README.zh-CN.md)

[![Tests](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/charmm-gui-cli)](https://github.com/X0bang/charmm-gui-cli/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**Build membrane protein–ligand systems with a single command.** charmm-gui-cli submits a protein structure and its bound ligand to CHARMM-GUI and returns a solvated, ionised membrane system ready for molecular dynamics, without any browser interaction.

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="A membrane protein–ligand system assembling: protein and ligand, then the lipid bilayer, then water and ions"></p>

## Workflow

<p align="center"><img src="docs/images/workflow.png" width="880" alt="Workflow: protein and ligand, local checks, CHARMM-GUI, download, validation, simulation-ready system"></p>

The whole path runs as one task. Input errors are caught locally before submission, and every returned system is validated before it is delivered.

## Quick start

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git && cd charmm-gui-cli
bash install.sh                     # Ubuntu or macOS, Python 3.10+

charmm-gui-cli login
charmm-gui-cli build --protein protein.pdb --ligand ligand.sdf
```

The full guide is in [Features and usage](docs/FEATURES.md).

## Features

- **End-to-end automation.** Building, downloading and validating the system run automatically in the background.
- **Pre-submission checks.** Input structures are checked locally before submission, so problems surface early.
- **Resumable runs.** Interrupted runs resume from the last completed step, without duplicate submissions.
- **Automatic validation.** Each system is verified against the request, including the ligand.
- **Batches and parameter sweeps.** Multiple systems and parameter scans run unattended.
- **Traceable builds.** Each task keeps a complete record of how its system was built.

## Accuracy

Systems built by charmm-gui-cli are consistent with those assembled manually through the CHARMM-GUI web interface. See the [benchmark](benchmark/README.md) for details.

<p align="center"><img src="docs/images/accuracy.png" width="880" alt="Left: CLI and website protein models superposed with their lipid phosphate planes. Right: placement and membrane-environment metrics for seven comparisons, all within tolerance"></p>

## Documentation

| Document | Contents |
| --- | --- |
| [Features and usage](docs/FEATURES.md) | Building, task management and all options |
| [INSTALL](docs/INSTALL.md) | Installation and upgrades |
| [ADVANCED](docs/ADVANCED.md) | Configuration files, multiple accounts, long jobs |
| [BATCH](docs/BATCH.md) / [SWEEP](docs/SWEEP.md) | Batch modeling and parameter sweeps |
| [Benchmark](benchmark/README.md) | Comparison with manual CHARMM-GUI builds |

All documents are also available in Chinese. Version history: [CHANGELOG](CHANGELOG.md).

## Academic use and citation

charmm-gui-cli is an independent client, not official CHARMM-GUI software. CHARMM-GUI is free for academic and governmental use; see [its license](https://www.charmm-gui.org/?doc=license_cgui). Publications using systems built with this tool should cite Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945). Terms of use: [Features and usage](docs/FEATURES.md#disclaimer-and-responsible-use).

## License

[GPL-3.0-only](LICENSE). Copyright (c) 2026 X0bang.
