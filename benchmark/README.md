# Benchmark: charmm-gui-cli versus manual CHARMM-GUI assembly

**English** | [简体中文](README.zh-CN.md)

This benchmark compares membrane systems assembled by charmm-gui-cli with systems assembled manually through the CHARMM-GUI web interface from identical protein coordinates and ligand input. It covers eight CLI systems and five web references, built on 1 December 2026. All values below come from [`results/summary.json`](results/summary.json).

## Design

**System.** One membrane protein–ligand complex, in the wild type and three variants, with a 40-carbon polyene ligand. The complex is embedded in a POPE:POPG (7:3) bilayer with 0.15 M KCl and 22.5 Å water layers, and oriented by PPM.

**Comparisons.** Seven pairs were registered before submission:
- cli-wt-1 and cli-wt-2, each against ref-wt-a and ref-wt-b;
- cli-var-1 to cli-var-3, each against ref-var-1 to ref-var-3.

Three further wild-type builds (cli-wt-3 to cli-wt-5) form a replicate set across two accounts.

**Metrics.** Each system is evaluated on four groups of metrics:
- **Identity:** sequence, termini, histidine states and disulfides.
- **Placement:** Cα RMSD, tilt and depth.
- **Membrane environment:** area per lipid, POPE fraction per leaflet, waters per lipid and ion concentration.
- **Size:** box dimensions, lipid count per leaflet and water count.

Each system is also checked for integrity: net charge, normal termination of every CHARMM step, and `grompp -maxwarn 0`. Ligand fidelity is measured against the input structure:
- bond graph;
- E/Z configuration of the 11 double bonds;
- heavy-atom RMSD in the protein Cα frame.

The web references are not used as the ligand reference, because their ligand topology does not match their coordinates: the atom order in the uploaded PDB differs from that in the Ligand Reader topology.

**Decision rule.** The tolerance for each metric is max(floor, 3 × replicate noise). The replicate noise is the larger of two differences: between two web builds from identical input, and between two identical CLI requests. The registered size floors are 3% for box xy and 5% for lipid and water counts. After the comparison, these floors were set to 20%. `summary.json` reports both evaluations.

## Results

![Figure 1](figures/figure1.png)

**Figure 1 | CLI and web assembly of identical input.** Blue, CLI; orange, web.
- **a**, The two assembly routes.
- **b**, **c**, cli-wt-1 and ref-wt-b, superposed on protein Cα and shown in the same orthographic view and at the same scale. Water and ions are omitted. In **c**, ligand bonds longer than 2 Å are omitted.
- **d**, Replicate spread of five wild-type CLI builds: deviation from the five-build mean divided by the tolerance. For the ligand, the value is RMSD divided by 0.5 Å.
- **e**, Placement and membrane-environment metrics for the seven registered pairs, as (CLI − web) / tolerance.
- **f**, Bland–Altman plots of the size metrics, in percent of the pair mean. Grey band, registered tolerance; dashed line, mean difference.
- **g**, Ligand heavy-atom RMSD to the input: pose (protein Cα frame) against conformation (self-fit). Point area, number of bonds longer than 2 Å; E/Z, number of double bonds with changed configuration. Dashed lines, 0.5 Å.
- **h**, Input, CLI and web ligands in the protein Cα frame. Red dashed lines, topology bonds longer than 2 Å.

[PDF](figures/figure1.pdf)

**Structural equivalence.**
- **Identity:** all identity metrics agree in all seven pairs.
- **Placement:** Cα RMSD is 0.10–0.14 Å and tilt differs by at most 0.07°. Depth also lies within tolerance.
- **Membrane environment:** area per lipid, POPE fraction, hydration and ion concentration lie within tolerance in every pair (Fig. 1e).

**System size.** The size of the system follows the membrane input mode. The web interface takes a lipid count per leaflet; the Quick Bilayer API used by the CLI takes a lateral margin, set here to 22 Å. Relative to the web references, the CLI systems are 3–7% larger in box xy, with 5–17% more lipids and 6–15% more water molecules. Packing density is the same. All seven pairs pass under the 20% floor. Box xy and lipid counts exceed the registered floors in every pair (Fig. 1f).

**Ligand fidelity.** All eight CLI systems reproduce the input bond graph and the configuration of all 11 double bonds. The pose RMSD is 0.12–0.43 Å (Fig. 1g, h).

**Integrity.** All eight CLI systems have zero net charge, complete every CHARMM step normally and pass `grompp -maxwarn 0`.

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
- integrity checks;
- the replicate set;
- the recovery record.

Structures, archives and analysis scripts are not distributed, because they contain unpublished research data.
