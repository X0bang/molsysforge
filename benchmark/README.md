# Benchmark: molsysforge versus manual CHARMM-GUI assembly

**English** | [简体中文](README.zh-CN.md)

This benchmark compares membrane systems assembled by molsysforge with systems assembled manually through the CHARMM-GUI web interface from identical protein coordinates and ligand input. It covers eight CLI systems and five web references, built on 1 December 2026, and three website positive controls built from the CLI's own input files (2–4 December 2026). All values below come from [`results/summary.json`](results/summary.json).

## Design

**System.** One membrane protein–ligand complex, in the wild type and three variants, with a 40-carbon polyene ligand. The complex is embedded in a POPE:POPG (7:3) bilayer with 0.15 M KCl and 22.5 Å water layers, and oriented by PPM.

**Comparisons.** Seven pairs were registered before submission:
- cli-wt-1 and cli-wt-2, each against ref-wt-a and ref-wt-b;
- cli-var-1 to cli-var-3, each against ref-var-1 to ref-var-3.

Three further wild-type builds (cli-wt-3 to cli-wt-5) form a replicate set across two accounts.

**Positive control.** Three further website builds used the exact files the CLI uploaded, with the ligand parameterized by CGenFF from its SDF in PDB Reader, and the CLI's lipid counts: pos-wt-1 and pos-wt-2 (two independent builds from identical input) and pos-var-1. Five pairs were registered before these builds, with their own criteria:
- cli-wt-1 and cli-wt-2, each against pos-wt-1 and pos-wt-2;
- cli-var-1 against pos-var-1.

Because the inputs and lipid counts are matched, every metric is compared directly, including the ligand and system size, under the registered floors.

**Metrics.** Each system is evaluated on four groups of metrics:
- **Identity:** sequence, termini, histidine states and disulfides.
- **Placement:** Cα RMSD, tilt and depth.
- **Membrane environment:** area per lipid, POPE fraction per leaflet, waters per lipid and ion concentration.
- **Size:** box dimensions, lipid count per leaflet and water count.

Each system is also checked for integrity: net charge, normal termination of every CHARMM step, and `grompp -maxwarn 0`. Ligand fidelity is measured against the input structure:
- bond graph;
- E/Z configuration of the 11 double bonds;
- heavy-atom RMSD in the protein Cα frame.

The web references are not used as the ligand reference, because their ligand topology does not match their coordinates: the atom order in the uploaded PDB differs from that in the Ligand Reader topology. The positive controls do not use Ligand Reader, and their ligand is compared with the CLI's directly.

**Decision rule.** The tolerance for each metric is max(floor, 3 × replicate noise). The replicate noise is the larger of two differences: between two web builds from identical input, and between two identical CLI requests. The registered size floors are 3% for box xy and 5% for lipid and water counts. After the comparison, these floors were set to 20% for the seven reference pairs. `summary.json` reports both evaluations. The positive-control criteria were fixed before the control builds and were not changed; for these pairs the replicate noise is taken between pos-wt-1 and pos-wt-2 and between cli-wt-1 and cli-wt-2.

## Results

![Figure 1](figures/figure1.png)

**Figure 1 | CLI and web assembly of identical input.** Blue, CLI; orange, web.
- **a**, The assembly routes. Web references (ref-*) used Ligand Reader and their own lipid counts; web positive controls (pos-*) used the CLI's uploaded files and lipid counts.
- **b**, **c**, cli-wt-1 and ref-wt-b, superposed on protein Cα and shown in the same orthographic view and at the same scale. Water and ions are omitted. In **c**, ligand bonds longer than 2 Å are omitted.
- **d**, Replicate spread of five wild-type CLI builds: deviation from the five-build mean divided by the tolerance. For the ligand, the value is RMSD divided by 0.5 Å.
- **e**, Placement and membrane-environment metrics as (CLI − web) / tolerance: the seven reference pairs (left and middle blocks) and the five positive-control pairs (right block).
- **f**, Bland–Altman plots of the size metrics, in percent of the pair mean. Blue, reference pairs; grey, positive-control pairs. Grey band, registered tolerance; dashed line, mean difference of the reference pairs.
- **g**, Ligand heavy-atom RMSD to the input: pose (protein Cα frame) against conformation (self-fit). Circles, CLI and web references; diamonds, web positive controls. Point area, number of bonds longer than 2 Å; E/Z, number of double bonds with changed configuration. Dashed lines, 0.5 Å.
- **h**, Input, CLI (cli-wt-1), web reference (ref-wt-b) and web positive control (pos-wt-1) ligands in the protein Cα frame. Red dashed lines, topology bonds longer than 2 Å.

[PDF](figures/figure1.pdf)

**Structural equivalence.**
- **Identity:** all identity metrics agree in all seven pairs.
- **Placement:** Cα RMSD is 0.10–0.14 Å and tilt differs by at most 0.07°. Depth also lies within tolerance.
- **Membrane environment:** area per lipid, POPE fraction, hydration and ion concentration lie within tolerance in every pair (Fig. 1e).

**System size.** The size of the system follows the membrane input mode. The web interface takes a lipid count per leaflet; the Quick Bilayer API used by the CLI takes a lateral margin, set here to 22 Å. Relative to the web references, the CLI systems are 3–7% larger in box xy, with 5–17% more lipids and 6–15% more water molecules. Packing density is the same. All seven pairs pass under the 20% floor. Box xy and lipid counts exceed the registered floors in every pair (Fig. 1f). When the website is given the CLI's lipid counts, the two systems are the same size: the positive controls differ from the CLI systems by 0% in box dimensions and lipid counts and by at most 0.06% in water count.

**Ligand fidelity.** All eight CLI systems reproduce the input bond graph and the configuration of all 11 double bonds. The pose RMSD is 0.12–0.43 Å (Fig. 1g, h). The three web positive controls also reproduce the input: no bond longer than 2 Å, no changed double bond, pose RMSD 0.20–0.32 Å. Their ligand topology and parameters are identical to the CLI's (same atom names, types, partial charges and bonds). The broken ligands of the web references therefore come from their manual Ligand Reader step, not from the website itself.

**Integrity.** All eight CLI systems and all three positive controls have zero net charge, complete every CHARMM step normally and pass `grompp -maxwarn 0`.

**Reproducibility.** Five wild-type builds from two accounts yield identical lipid counts (253/240) and box dimensions (125.5 Å). Water counts vary by 0.07% and protein tilt by 0.08°.

| Pair | Cα RMSD | Tilt | Area per lipid (upper/lower) | Waters per lipid | Box xy | Lipids (upper/lower) | Water count |
|---|---|---|---|---|---|---|---|
| cli-wt-1 / ref-wt-b | 0.10 Å | 0.01° | 1.2% / 2.2% | 0.5% | 3.2% | 5.3% / 8.7% | 6.4% |
| cli-wt-2 / ref-wt-b | 0.13 Å | 0.03° | 1.2% / 2.2% | 0.5% | 3.2% | 5.3% / 8.7% | 6.4% |
| cli-wt-1 / ref-wt-a | 0.14 Å | 0.03° | 1.2% / 2.2% | 0.6% | 3.2% | 5.3% / 8.7% | 6.4% |
| cli-wt-2 / ref-wt-a | 0.14 Å | 0.01° | 1.2% / 2.2% | 0.5% | 3.2% | 5.3% / 8.7% | 6.4% |
| cli-var-1 / ref-var-1 | 0.12 Å | 0.01° | 1.1% / 2.5% | 0.8% | 5.1% | 9.1% / 12.8% | 10.1% |
| cli-var-2 / ref-var-2 | 0.13 Å | 0.00° | 0.1% / 2.2% | 0.5% | 7.2% | 14.3% / 16.7% | 14.9% |
| cli-var-3 / ref-var-3 | 0.13 Å | 0.07° | 1.1% / 0.2% | 1.2% | 4.4% | 9.9% / 9.1% | 8.4% |
| Tolerance | 0.5 Å | 3° | 3% | 5% | 3% (20%) | 5% (20%) | 5% (20%) |

Size tolerances are given as registered, with the amended value in parentheses.

**Positive control.** All five pairs pass every registered criterion, including the size metrics under the original 3% and 5% floors, and all three controls pass integrity and the ligand check against the input (Fig. 1e–h).

| Pair | Cα RMSD | Ligand RMSD | Tilt | Ligand depth | Box xy | Lipids (upper/lower) | Water count | Salt |
|---|---|---|---|---|---|---|---|---|
| cli-wt-1 / pos-wt-1 | 0.13 Å | 0.45 Å | 0.01° | 0.00 Å | 0% | 0% / 0% | 0.05% | 1.0% |
| cli-wt-2 / pos-wt-1 | 0.13 Å | 0.35 Å | 0.01° | 0.01 Å | 0% | 0% / 0% | 0.01% | 0.0% |
| cli-wt-1 / pos-wt-2 | 0.10 Å | 0.22 Å | 0.01° | 0.08 Å | 0% | 0% / 0% | 0.06% | 0.9% |
| cli-wt-2 / pos-wt-2 | 0.13 Å | 0.28 Å | 0.01° | 0.09 Å | 0% | 0% / 0% | 0.02% | 0.0% |
| cli-var-1 / pos-var-1 | 0.14 Å | 0.35 Å | 0.12° | 0.17 Å | 0% | 0% / 0% | 0.05% | 0.0% |
| Tolerance | 0.5 Å | 1.47 Å | 3° | 1 Å | 3% | 5% | 5% | 10% |

Ligand RMSD is between the CLI and web ligands after superposing the two systems on protein Cα. Its tolerance is set by the replicate noise: the two identical web builds pos-wt-1 and pos-wt-2 differ by 0.49 Å. All five pairs are also below the 0.5 Å floor. Area per lipid, POPE fraction, box z and all identity and ligand-topology metrics are identical in every pair.

## Fault recovery

![Supplementary Figure S1](figures/figureS1.png)

**Supplementary Figure S1 | Timeline of the eight CLI builds (1 December 2026, local time).**
- **Bars:** the account is given in parentheses. Shades, in order: upload, preparation and membrane assembly; server-side force-field conversion; download and local validation.
- **Markers:** crosses, faults; open circles, recovery; dashed line, batch interrupted at 21:03 and resumed at 21:05.

[PDF](figures/figureS1.pdf)

The following faults occurred during the runs:
- three network failures;
- one operator interruption of the batch;
- three resume attempts under a non-matching account, each rejected locally.

Every interrupted task resumed to completion. Each task produced one source job and one membrane job; the 16 remote job IDs are unique, so no request was submitted twice. The acceptance step of cli-var-2 raised an internal exception. Recomputation from the same files, with the cache bypassed, passed. The regression suite for these fault classes passes (77 tests).

## Known issues

Fixed in this round:
- Concurrent task starts now wait for the job-index lock instead of failing.

Open:
- Transient network errors terminate batch and background runs; idempotent reads are not retried.
- Web login is verified by page content only, and a rejected session is reported as expired.
- Without a reference structure, `validate` does not check ligand bond lengths against the topology.
- Exceptions in pose validation are reported without their cause, and the failed result is cached.
- Membranes cannot be specified by lipid count.
- A recovery record is written on every poll.

## Data availability

[`results/summary.json`](results/summary.json) contains:
- the decision rule and its amendments;
- per-pair metrics under both sets of size tolerances;
- the positive control: its criteria, per-pair metrics, integrity and ligand checks;
- integrity checks;
- the replicate set;
- the recovery record.

Structures, archives and analysis scripts are not distributed, because they contain unpublished research data.
