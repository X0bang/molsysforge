# charmm-gui-cli

**English** | [简体中文](README.zh-CN.md)

[![Tests](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/X0bang/charmm-gui-cli/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/X0bang/charmm-gui-cli)](https://github.com/X0bang/charmm-gui-cli/releases)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**Membrane protein–ligand systems from one command.** charmm-gui-cli takes a protein structure and a bound ligand and returns a solvated, ionised, simulation-ready bilayer system built by CHARMM-GUI. It needs no browser, no wizard and no intermediate files.

<p align="center"><img src="docs/images/assembly.webp" width="480" alt="A membrane protein–ligand system assembling: protein and ligand, then the lipid bilayer, then water and ions"></p>

```bash
charmm-gui-cli login
charmm-gui-cli build --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf \
  --upper POPE:POPG=7:3 --lower POPE:POPG=7:3 --salt KCl --salt-concentration 0.15
```

## Features

- **One command, end to end.** Local preparation, upload, ligand parameterisation, membrane assembly, download and acceptance run as a single task, in the background.
- **Inputs checked before submission.** Alternate locations, termini, histidine states, chain breaks, metals, and the ligand bond graph and stereochemistry from SDF, mol2 or PDBQT are all checked locally. Bonds are never guessed from distances; ambiguous input is rejected with a reason.
- **Resumes without resubmitting.** Every submission is recorded before it is sent. Network failures, expired sessions and interrupted runs resume from the last confirmed step, and a request with an unknown outcome is never sent twice.
- **Every system verified.** Composition, box, ions, charge and CHARMM step logs are checked, along with the ligand graph and pose against the input. GROMACS `grompp` runs automatically when available.
- **Batches and parameter sweeps.** Lipid-composition scans and multi-system campaigns run unattended, with throttled submission and JSON/CSV summaries.
- **Full provenance.** Prepared inputs, parameters and archives are sealed with hashes. Each task directory records what was requested, what was applied and what came back.
- **Built for shared machines.** Several CHARMM-GUI accounts can be registered for HPC installations, and each task stays with the account that started it. Output is English or Chinese for people, and JSON for scripts.

## Accuracy

charmm-gui-cli builds the same systems as manual CHARMM-GUI assembly. In a registered benchmark against systems built by hand through the web interface from identical input:

| | Result |
|---|---|
| Protein placement | Cα RMSD 0.10–0.14 Å, tilt within 0.07° (7 pairs) |
| Membrane environment | Area per lipid, hydration, ion concentration and lipid ratio within tolerance |
| Ligand | Bond graph and all double-bond configurations reproduced; pose RMSD 0.12–0.43 Å (8 systems) |
| Reproducibility | Identical lipid counts and box dimensions across 5 builds from 2 accounts |
| Recovery | 8 tasks through network failures, an operator stop and refused resumes: 16 remote jobs, none submitted twice |

System size follows the membrane input: the CLI specifies a lateral margin, while the manual builds specified lipid counts. Full protocol, figures and data: [benchmark](benchmark/README.md).

## Installation

Ubuntu 22.04+ or macOS with Python 3.10+:

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git
cd charmm-gui-cli
bash install.sh
```

The installer brings its own environment, including RDKit, and leaves the system Python unchanged. Source archives are also on [GitHub Releases](https://github.com/X0bang/charmm-gui-cli/releases).

## Documentation

| Document | Contents |
| --- | --- |
| [Features and usage](docs/FEATURES.md) | Build workflow, inputs, tasks, recovery, output, language |
| [INSTALL](docs/INSTALL.md) | Installation, offline installation, upgrades |
| [USAGE](docs/USAGE.md) | Step-by-step user guide |
| [ADVANCED](docs/ADVANCED.md) | YAML configuration, multiple accounts, session renewal, fragments |
| [BATCH](docs/BATCH.md) / [SWEEP](docs/SWEEP.md) | Batch modeling and parameter sweeps |
| [RECOVERY](docs/RECOVERY.md) | Named tasks, error categories and recovery |
| [Benchmark](benchmark/README.md) | Equivalence with manual CHARMM-GUI builds |

All guides have Chinese versions. Version history: [CHANGELOG](CHANGELOG.md).

## Academic use and citation

charmm-gui-cli is an independent client, not official CHARMM-GUI software. It uses CHARMM-GUI's REST API and drives the web interface for the steps the API does not expose. CHARMM-GUI is free for academic and governmental use; see [its license](https://www.charmm-gui.org/?doc=license_cgui). When you publish systems built with this tool, cite Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945).

The software is provided as is, for research and teaching. The terms of use are in [Features and usage](docs/FEATURES.md#disclaimer-and-responsible-use).

## License

[GPL-3.0-only](LICENSE). Copyright (c) 2026 X0bang.
