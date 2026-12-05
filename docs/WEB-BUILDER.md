# Website Membrane Builder (`builder: web`, experimental)

**English** | [中文](WEB-BUILDER.zh-CN.md)

By default molsysforge builds the membrane with the CHARMM-GUI Quick Bilayer API. With `builder: web`, it instead fills in Membrane Builder steps 2–6 on the website, the same forms you would use in a browser. This gives access to settings the API cannot set.

## Status

Experimental. What works and what does not yet:

- Works: steps 2–6 are submitted from a `version: 2` YAML file or from command-line options, each step once; the archive is downloaded and goes through the same final validation as an API build, plus a check that the website applied every requested option. Two full CLI runs passed in December 2026: lipid counts with KCl, CHARMM36m, HMR and WYF; and a box length with CaCl2, CHARMM36, 310 K and GROMACS + OpenMM.
- Step-4 and step-6 extras, run live on 2026-12-05: three salt rows including a catalogue ion (ZnCl2), the penetration check off, multi-site Ca²⁺, DOMDEC and an explicit PME grid (CHARMM36m, GROMACS + OpenMM); and AMBER FF19SB/Lipid21/OPC/GAFF2 with Gasteiger charges, 12-6-4 ions and HMR (AMBER + GROMACS), which passed final validation. Each of these options is confirmed from the archive. P21 made CHARMM stop at step 6 on that system (SHAKE error in `step5_input`); the insertion method could not be tried because the website disabled it for that system. With P21 or insertion turned on, the archive form is still unobserved and is reported for review.
- The website neutralizes with the first salt row, whatever row the page marks, so molsysforge posts the neutralizing salt first.
- Not yet: [batch](BATCH.md), [sweep](SWEEP.md) and [component](COMPONENTS.md) builds always use the API. The NPAT and NPγT ensembles are submitted but their GROMACS pressure coupling is only reported for review, not checked.

## Why use it

| Setting | Quick Bilayer API (`builder: api`) | Website (`builder: web`) |
|---|---|---|
| Membrane size | lateral margin around the protein | lipid counts per leaflet, or ratios with an initial box length |
| Ions | one salt, KCl or NaCl | several salts from the website's ion list; distance or Monte-Carlo placement |
| Force field | not selectable | CHARMM36m, CHARMM36 or AMBER |
| Hydrogen mass repartitioning | always on, 4 fs step | on or off |
| Temperature | 303.15 K | any positive value |
| Ensemble, engines, WYF | not selectable | selectable |

## Configuration

Start from the [web template](../examples/web-build.yaml). The input part (`protein`, `ligand`, `ligand_resname`, `ligand_hydrogens`, `preparation`, `input_options`) is the same as in the [default template](../examples/default-build.yaml); see [Building with a YAML configuration file](ADVANCED.md#building-with-a-yaml-configuration-file).

```yaml
version: 2
builder: web
membrane:
  size: counts                  # counts | length (required)
  upper: "POPE:POPG=177:76"     # counts: lipids per leaflet; length: ratios
  lower: "POPE:POPG=168:72"
  water_padding_A: 22.5
ions:
  type: KCl                     # KCl | NaCl | CaCl2 | MgCl2
  concentration_M: 0.15
  placement: monte_carlo        # distance (default) | monte_carlo
simulation:
  hmr: true
  wyf: true
```

### `membrane`

- `size` must be given, because it decides what the numbers mean. With `counts`, `upper`/`lower` give the number of each lipid per leaflet and must be whole numbers. With `length`, they are ratios, and `length_A` (Å) is the initial X = Y length that the website adjusts to the composition.
- `water_padding_A` is the water thickness along Z (default 22.5 Å).
- `margin_A` belongs to the API builder and is refused here. Lipid names are checked as for the API; `allow_unknown_lipids` works the same way. A lipid that the website's list does not offer stops the build at step 3, before that step is posted.
- `method`: `replacement` (default) or `insertion`, the step-4 bilayer building method. The website disables insertion for some systems; the build then stops at step 4, before that step is posted, and a new task with `replacement` is needed.
- Step 3 (size), all optional:
  - `box`: `rectangular` (default) or `hexagonal`. The website supports the hexagonal box only for CHARMM, NAMD and GROMACS, so `engines` may then hold only `gromacs` and `namd`.
  - `hydration_number`: water molecules per lipid (whole number, at least 10) instead of `water_padding_A` to set the water along Z.
  - `protein_projection`: `[upper]`, `[lower]` or both. Projects the protein onto the membrane plane so that no lipid spheres are packed beneath it; the website advises against it unless necessary.
  - `lipid_areas`: area per molecule in Å² for lipids of `upper`/`lower`, for example `{CHL1: 40}`; otherwise the website's values are used.
  - `optimized_dag_charges`, `optimized_tag_charges`: the website's optimized charges for DAG and TAG lipids.
  - The website fixes X = Y (its X:Y ratio field is read-only), has disabled single-lipid (homogeneous) mode and offers no weight-percent hydration; these are not options here.
- `orientation` (step 2, optional):
  - `method`: `principal_axis` (first principal axis along Z) or `vector` (the line between two residues along Z, given as `vector: [PROA:23, PROA:250]`; residue names are taken from the page's residue list). Without `method`, `preparation.orientation` (`ppm` or `prepared`) decides.
  - `ppm_chains`: with PPM, the chains to send (default: all listed).
  - `rotate_x_deg`, `rotate_y_deg`, `translate_z_A`: positioning after the alignment; `flip: true` turns the molecule upside down along Z.
  - `pore_water`: `protein` (pore water within the protein geometry) or `cylinder` with `pore_radius_A`.

  ```yaml
  membrane:
    orientation: {method: vector, vector: [PROA:23, PROA:250], rotate_x_deg: 5}
    box: hexagonal
    hydration_number: 40
  ```
- `check_penetration` (default `true`): the website's lipid penetration check at step 4. Its findings (lipid tails through the protein surface or through rings) are a review item in the final report, never a failure.

### `ions`

- `type`: KCl, NaCl, CaCl2 or MgCl2 (default KCl). `concentration_M` in mol/L (default 0.15). The system is always neutralized.
- `salts` replaces `type` and `concentration_M` for several salts or other ions. Each entry gives `type` (one of the four above) or `cation` and `anion` as residue names from the website's ion list, plus `concentration_M`. One entry may set `neutralizing: true`; by default the first one neutralizes the system. The website always neutralizes with its first row, so the neutralizing salt is posted first. The website's list holds 65 cations (alkali, alkaline-earth, transition and lanthanide metals, `NH4`) and 14 anions (`CLA`, `ACET`, `PO4`, `HPO4`, `H2PO4`, `SO4`, `HSO4`, `CO3`, `CO31`, `OH`, `FORA`, `ALF4`, `MES1`, `METO`); molsysforge checks the names locally and compares the live page's list before step 4.

  ```yaml
  ions:
    placement: distance
    salts:
      - {type: KCl, concentration_M: 0.15, neutralizing: true}
      - {cation: CAL, anion: CLA, concentration_M: 0.002}
  ```
- `placement`: `distance` (website default) or `monte_carlo`. Monte-Carlo placement is much slower: on a system of about 178,000 atoms it ran for more than 90 minutes.

### `simulation` (step 6)

Options left out keep the website's defaults:

| Key | Default | Allowed |
|---|---|---|
| `force_field` | `c36m` | `c36m`, `c36`, `amber` |
| `engines` | `[gromacs]` | must include `gromacs`; also `namd`, `amber`, `openmm`, `charmm_openmm`, `genesis`, `desmond`, `lammps`, `tinker` |
| `hmr` | `false` | `true` / `false`; with `true` the website's production inputs use a 4 fs step |
| `wyf` | `false` | `true` / `false` (WYF cation–π parameters) |
| `temperature_K` | `303.15` | positive number |
| `ensemble` | `npt` | `nvt`, `npt`, `npat`, `npgt` |
| `surface_tension` | `0` | only with `ensemble: npgt`, dyne/cm |
| `charmm_minimization` | `true` | extra CHARMM minimization during input generation |
| `multisite_calcium` | `false` | multi-site Ca²⁺ model; CHARMM force fields only, needs Ca²⁺ in `ions`, and limits engines to `gromacs`, `namd`, `openmm` |
| `charmm_p21` | `false` | P21 periodic boundary in the CHARMM inputs; CHARMM force fields only. On a protein–ligand bilayer tested in December 2026 it made CHARMM stop at step 6 (SHAKE error) |
| `charmm_domdec` | `false` | DOMDEC in the CHARMM inputs; CHARMM force fields only |
| `pme_grid` | `auto` | `auto` or three positive integers `[x, y, z]`, written into the CHARMM equilibration inputs; CHARMM force fields only |
| `amber` | see below | only with `force_field: amber` |

GROMACS is required because the final validation reads the GROMACS files. CHARMM inputs are always generated.

With `force_field: amber`, `amber` chooses the AMBER force fields offered by the page:

| Key | Default | Allowed |
|---|---|---|
| `protein` | `FF19SB` | `FF19SB`, `FF14SB`, `FF14SBonlysc` |
| `lipid` | `Lipid21` | `Lipid21`, `SLipids`, `Lipid17` |
| `water` | `OPC` with FF19SB, `TIP3P` otherwise | `OPC`, `TIP3P`, `TIP4PEW`, `TIP4PD` |
| `ligand` | `GAFF2` | `GAFF2`, `GAFF` (OpenFF needs SDF uploads and is refused) |
| `ligand_charge` | `bcc` | `bcc`, `abcg2`, `gas`, `mul` |
| `ion_12_6_4` | `false` | 12-6-4 ion parameters |

`hmr` then selects AMBER's own HMR option. `engines` must include `amber` (as well as `gromacs`): with AMBER force fields the website writes no CHARMM inputs, and step 6 is confirmed by the AMBER input files. AMBER allows only the engines `amber`, `gromacs`, `openmm`, `namd`, `genesis`, `tinker`, and with FF19SB not `namd` or `tinker`; WYF, multi-site Ca²⁺, P21, DOMDEC and an explicit PME grid are CHARMM options and are refused. The ligand is parameterized by GAFF/GAFF2 at step 6, so the CGenFF penalty review does not apply.

Options that this version does not set keep the website's defaults: the AMBER DNA, RNA and glycan force fields (these systems contain none), building without ions, and the options the website itself fixes or disables (X:Y ratio, single-lipid mode, weight-percent hydration).

Mistakes are reported locally, before anything is uploaded: a missing `size`, fractional counts, `length_A` with `counts`, an unsupported salt or engine, `simulation` or `placement` with `builder: api`, and so on.

### Command-line options

The same settings as flags, checked by the same rules as the YAML file:

```bash
molsysforge build --protein protein.pdb --ligand bound.sdf --name receptor-a \
  --builder web --size counts --upper POPE:POPG=177:76 --lower POPE:POPG=168:72 \
  --salt KCl --ion-placement distance --force-field c36m --engines gromacs,openmm --hmr --wyf --temperature 303.15
```

`--size length` takes ratios in `--upper`/`--lower` plus `--length`. Web-only options (and CaCl2/MgCl2) are refused without `--builder web`, and `--margin` is refused with it.

The step-2, step-3, step-4 and step-6 extras:

| Flag | YAML |
|---|---|
| `--salts KCl=0.15,CAL:CLA=0.002` | `ions.salts` (the first entry neutralizes; instead of `--salt`) |
| `--lipid-method insertion` | `membrane.method` |
| `--no-penetration-check` | `membrane.check_penetration: false` |
| `--force-field amber --amber-protein FF14SB --amber-lipid … --amber-water … --amber-ligand … --amber-ligand-charge … --amber-12-6-4` | `simulation.force_field`, `simulation.amber` |
| `--multisite-calcium`, `--charmm-p21`, `--charmm-domdec` | `simulation.multisite_calcium`, `charmm_p21`, `charmm_domdec` |
| `--pme-grid 96,96,100` | `simulation.pme_grid` |
| `--align vector --align-vector PROA:23,PROA:250`, `--align principal_axis` | `membrane.orientation.method`, `vector` (not with `--orientation`) |
| `--ppm-chains PROA,PROB` | `membrane.orientation.ppm_chains` |
| `--rotate-x`, `--rotate-y`, `--translate-z`, `--flip` | `membrane.orientation.rotate_x_deg`, `rotate_y_deg`, `translate_z_A`, `flip` |
| `--pore-water cylinder --pore-radius 8` | `membrane.orientation.pore_water`, `pore_radius_A` |
| `--box hexagonal` | `membrane.box` |
| `--nhydration 40` | `membrane.hydration_number` |
| `--xy-projection upper,lower` | `membrane.protein_projection` |
| `--lipid-areas CHL1=40` | `membrane.lipid_areas` |
| `--optimized-dag-charges`, `--optimized-tag-charges` | `membrane.optimized_dag_charges`, `optimized_tag_charges` |

In the [Python API](PYTHON-API.md) the same options are keywords, for example `salts=["KCl=0.15", "CAL:CLA=0.002"]`, `amber_protein="FF14SB"`, `pme_grid=[96, 96, 100]`.

## Running and recovery

```bash
molsysforge build system.yaml --dry-run      # local preparation and checks only
molsysforge build system.yaml --name receptor-a
molsysforge jobs status receptor-a
molsysforge jobs resume receptor-a
```

Upload and CGenFF parameterization are shared with the API builder. From step 2 on:

1. Each step's form is read from the page the website returned, and only the controls this version knows are changed. If the website adds or removes a control, the build stops with an error instead of guessing.
2. Each step is posted once. An intent file is written before the post, so the same step is never posted twice.
3. A step counts as done only when the files it writes are listed (for example `step4.3_ion.pdb` or `step5_assembly.psf`) and the page offers the next step's form. A page offering the next form is not enough on its own: the website renders it even for a step that never ran.
4. While a step runs, the website redirects requests about the job to a "limited" page, or shows the step's page with the message "The CHARMM-GUI process is still running". molsysforge keeps polling with GETs of the submitted step's page only. Known notices that do not stop the step (such as "insertion method can not be used. Replacement method will be used instead") are recorded in the task; any other error text stops the build.
5. If a post times out (step 6 regularly runs longer than the 900 s default, and so does Monte-Carlo ion placement), the step is not posted again: the same run keeps reading the step's page and continues once the files appear.
6. If the website answers a step with an error (for example "The number of lipid is too small"), the build stops with that message; resubmitting the same values would fail the same way.
7. With `size: length`, molsysforge first asks the page's size calculator ("Show the system info", which models nothing) for the lipid counts, as the browser does. If the website flags the result (for example "The lowerleaflet can have more lipids"), the build continues as a person confirming the prompt would, and the remark is kept in the task for review.
8. If the website clearly did not run a step (the job is idle and the step's files are missing), the attempt is kept as a `.refused-…` file and the task stops. Check that nothing else is running on the account, then run `jobs resume` to submit that step again.

Observed run times for a system of about 178,000 atoms: step 4 lipid build about 3.5 minutes, water and Monte-Carlo ions more than 90 minutes, step 5 about 1 minute, step 6 about 20 minutes.

## Results

After step 6 the website job itself is the build job: its archive is downloaded through the API, bound to the job ID and validated like an API build. Final validation also reads the archive to confirm the requested options: force field, WYF, engines and HMR (`input.config.dat`), time step, temperature and pressure coupling (`gromacs/step7_production.mdp`), ion placement (`step4.3_ion.inp`), every salt row with its concentration and the neutralizing row (`step2.2_ions_count.str`), the PME grid (the `ewald` lines of `step6.*_equilibration.inp`), P21 and DOMDEC keywords in the CHARMM inputs, multi-site Ca²⁺ (`CAM.itp` in the GROMACS topology; calcium is then named CAM), the AMBER choices (the `leaprc` files and Lipid21/OPC/12-6-4 entries of `input.config.dat`, the ligand charge method in the antechamber command of `comm.base.dat`) and, with `size: counts`, the exact lipid counts. The box type and water thickness are read from `step3_size.str`. Any difference fails validation. With AMBER force fields the GROMACS files use AMBER residue names, so lipids, water and ions are counted in the CHARMM assembly (`step5_assembly.pdb`), checked to hold as many water molecules and ions as the converted files. Options whose archive form has not been observed yet (P21, insertion, and the step-2 adjustments, hydration number, protein projection, lipid areas and DAG/TAG charges) are listed as `not_verified` with a review warning. The lipid penetration findings (`step4_lipid_pentest.out`) are a non-blocking review item.

## Accounts and job IDs

Each account runs at most three CHARMM-GUI tasks at once, whichever builder they use. The website and the API both grant access to a job by its ID alone, not by the account that created it. Treat job IDs like passwords: do not post them, and keep logs that contain them private.
