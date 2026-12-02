# Testing and acceptance

**English** | [中文](TESTING.zh-CN.md)

This page describes the current testing methods and the limits of the evidence. Version history and past acceptance records are collected in the [CHANGELOG](../CHANGELOG.md); for authentication protocol research see [RESEARCH](../RESEARCH.md), and for conversion experiments see [CONVERSION](CONVERSION.md).

## Local regression

In a Python environment with the dependencies installed, run from the source root:

```bash
python -m pip install '.[chem]'
CHARMM_GUI_CLI_LANG=en python -m unittest discover -s tests -q
CHARMM_GUI_CLI_LANG=zh python -m unittest discover -s tests -q
```

Tests use synthetic structures, mock HTTP and separate temporary directories; they need no real account and create no website models. Release packages do not contain the private test-dataset; tests that depend on private structures explicitly skip rather than faking a pass. Some tests need local tools such as pip/venv, and installing dependencies itself needs network access or a complete local wheelhouse.

Local regression covers English/Python 3.13 and Chinese/Python 3.10, and additionally runs the full tests from the public source package and targeted tests from a standalone wheel. One-command installation of the source package and version/help/doctor checks across directories are verified separately. For specific release records, the CHANGELOG and the CI of the corresponding commit are authoritative; historical test counts are not a fixed guarantee for the current version.

## Test coverage

| Area | Main evidence |
| --- | --- |
| CLI and help | Actual command dispatch, handler module entry points, bilingual help, argument positions, next steps of errors and non-TTY/JSON compatibility |
| Inputs | Crystal waters, altloc, MSE, element/chain/serial repair, model/ligand record selection, geometric chain breaks, element/name/contact rejection; original files kept and unified repair records |
| Ligands and states | Verifiable recovery of V3000/mol2/PDBQT, graph/charge/stereo definitions; evidence of types, charges and connections in the source and final PDB/PSF for explicit protein states |
| Remote and recovery | GET backoff, POST heartbeats, no replay of unknown submissions, read-only reconcile, invalid authentication and bounded sanitized diagnostics |
| Background and queues | Real locks/worker process launch, stable PID, watch interruption not stopping tasks, deferral on lock conflicts, pending-state recovery, sealing and reuse of source preparation |
| Tasks and products | Single directory, move/relink, backups of edited notes, invalidation of damaged evidence, restoring the model from the original archive, private download staging and visible previews |
| Continuing a named precheck | check → build in the same directory, no repeated chemical processing, one-time modeling settings, sealing of inputs/source files, move and cleanup recovery, refusal of tampering before authentication, priority of unknown submissions, explicit scope of precheck reports and PNGs |
| Task index and quarantine | forget's default read-only plan, backup and recovery; clean/restore non-overwriting whole moves, protection of running/unknown-submission/dependency cases, receipt and identity verification after faults |
| Reports and status | Diagnostics for current/old tasks, separation of the last remote record from the local process, specific failures/missing files, time format and requested/applied sources |
| Release and installation | Source allowlist, source/package module agreement, wheel RECORD/license, update SHA256, no entry switch on failure, old installations kept |

Specific cases are in tests/; structural layer checks also forbid lower modules from depending on the CLI/orchestration or internally depending on old aliases. Mock service tests prove only the protocol and recovery behavior in the corresponding cases and cannot guarantee that the website never changes.

## CI and release acceptance

The four GitHub CI environments, Ubuntu 22.04/macOS × Python 3.10/3.13, each run English and Chinese tests and packaging checks. Python 3.14 and real macOS remote modeling have not completed dedicated acceptance.

Before release, the source package and wheel are also generated from the allowlist, and unpacked bytes, wheel RECORD, SHA256SUMS and actual installation are checked in a new directory. After the official attachments are published they are downloaded again and verified, main/tag/version agreement and attachment completeness are confirmed, and the new version's visibility is checked with the previous version's updater. Release assets do not overwrite an officially published version and do not carry sessions, accounts, private structures, models or internal audit records.

```bash
python scripts/build_release.py --out /path/to/new-release-directory
```

The builder refuses to overwrite existing attachments; choose a new output directory. A successful build does not mean that a tag has been pushed or a GitHub Release published.

## Real model acceptance

The latest independent protein/SDF control, and the PDBQT variant that went through water removal, altloc, MSE and explicit HIE/HSE state handling, have both obtained final original archives and passed verification of coordinates/topology, lipid leaflets, ions, relative ligand poses and GROMACS input compilation. They contain 370471/370567 atoms and 78667/78699 TIP3 respectively; the repaired variant keeps its 15 METs, and the explicitly requested HSE has the correct types, charges and NE2–HE2 connection in the final PSF. This is evidence from actual models, not from mock forms or from source-task residue names alone.

Both are POPC/POPE mixed membranes: upper leaflet 350/150, lower leaflet 338/145, 144 POT/145 CLA, with 0.10 M KCl in the build record; the independent water-ratio estimate is about 0.10159/0.10155 M and is not passed off as a box-volume concentration. Each ligand has 96 atoms and 97 PSF bonds; the ligand heavy-atom RMSD after a common protein fit is about 0.273/0.125 Å. Archives, PDB/PSF, compilation logs and TPR hashes were verified item by item, and 3 quality review warnings were kept for each.

The two conditions, 0.10/0.20 M, of one sweep have now each obtained a final archive and passed independent verification of PDB/PSF, HSE types/charges/hydrogen connections, ligand poses, lipid leaflets, archive hashes and GROMACS compilation evidence, 2/2 for the whole batch. The second contains 370856 atoms, 78700 TIP3 and 287 POT/288 CLA, with a water-ratio estimate of about 0.20240 M; its ligand RMSD after a protein fit is about 0.247 Å. The second really did reuse the same preparation source and original membrane ID: source PDB/PSF hashes are identical item by item, the reuse certificate passed offline again, and the child task has no re-uploaded preparation directory. Each still has 3 quality review warnings; private inputs and run records are not distributed with the source.

## Scope not yet proven

- Real OS credential stores and renewal beyond twelve hours, real macOS modeling/notifications, new multi-chain modeling with per-chain Gly/Pro, and all fault injection still have incomplete practical thresholds.
- Geometric backbone breaks are still rejected by default. The experimental `--split-chain-breaks` / `input_options.split_chain_breaks: true` is connected to shared functions for single ligands, multiple components, CLI/YAML, batch/sweep and local precheck: the actual split is validated first, the plan is generated after the final complex is renumbered, and a normalized pre-split snapshot is kept. TER folding, handover of original repair records and ligand chain occupancy do not silently lose state or fragment evidence. Direct preparation, source-file staging and local precheck of copies with real chain breaks gave consistent upload plans, with original files unchanged. Parameter inheritance, per-fragment termini, handover of background options, sealed cache continuation and refusal after destroyed evidence are covered by actual command regressions.
- Internal form adaptation maps original-chain N/C settings to the first/last fragments respectively, supports independent fragment overrides, and verifies chains, residues and both end controls in the saved form one by one; generated form values are not proof that they were submitted or that patches were added. Internal file acceptance uses the actual CHARMM topology definition to verify independent chain segments, terminal atom types/charges/masses and bonds, retained cross-fragment bonds and disulfide states in the source/final PDB/PSF, and refuses conflicting single-residue patches and changing evidence.
- The workflow seals the actual uploaded inputs, recomputes the fields of the two successful form submissions, restricts PDB/PSF/protein RTF GETs to the same source task, and verifies the topology before building the membrane. Reuse certificates keep source proofs, and the final archive checks both source and assembled files; source file hashes must agree with those actually downloaded. The cache and per-fragment parameter reports use the same request identity. The relevant protocol, interruption recovery, moves, tamper refusal and final acceptance are covered by synthetic structures and a simulated transport. A new real three-fragment source has passed topology checks of NTER/PROP/GLYP, CTER/CT2 and HSE; the same membrane task still awaits final archive/GROMACS acceptance, and passing the source stage cannot be called a real end-to-end pass.
- Explicit `check --name` is connected to task management and `build --from-check`. A real three-fragment input passed the public CLI's precheck, modeling dry-run and generation of three PNGs; prepared file bytes and inodes were unchanged, and existing source topology evidence and successful form fields were replayed offline, with no new website requests throughout. This is not a real remote end-to-end acceptance of the new entry point. The default behavior of unnamed prechecks and YAML/batch/sweep precheck references are still not integrated.
- Local force-field conversion is still an offline experiment. Atom alignment or single-point energy passes cannot replace acceptance of complete parameters, position/dihedral restraints and different systems; website conversion still runs by default.
- Input checks and grompp do not run local minimization, equilibration or production MD. Researchers still need to review protonation, force-field suitability, ligand parameters, membrane orientation, HMR/time step and warnings, and complete equilibration for their own environment.
