# Website Membrane Builder (`builder: web`, experimental)

**English** | [中文](WEB-BUILDER.zh-CN.md)

By default molsysforge builds the membrane with the CHARMM-GUI Quick Bilayer API. With `builder: web`, it instead fills in Membrane Builder steps 2–6 on the website, the same forms you would use in a browser. This gives access to settings the API cannot set.

## Status

Experimental. What works and what does not yet:

- Works: steps 2–6 are submitted from a `version: 2` YAML file or from command-line options, each step once; the archive is downloaded and goes through the same final validation as an API build, plus a check that the website applied every requested option. Two full CLI runs passed in December 2026: lipid counts with KCl, CHARMM36m, HMR and WYF; and a box length with CaCl2, CHARMM36, 310 K and GROMACS + OpenMM.
- Not yet: [batch](BATCH.md), [sweep](SWEEP.md) and [component](COMPONENTS.md) builds always use the API. The NPAT and NPγT ensembles are submitted but their GROMACS pressure coupling is only reported for review, not checked.

## Why use it

| Setting | Quick Bilayer API (`builder: api`) | Website (`builder: web`) |
|---|---|---|
| Membrane size | lateral margin around the protein | lipid counts per leaflet, or ratios with an initial box length |
| Ion placement | not selectable | distance or Monte-Carlo |
| Force field | not selectable | CHARMM36m or CHARMM36 |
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

### `ions`

- `type`: KCl, NaCl, CaCl2 or MgCl2 (default KCl). `concentration_M` in mol/L (default 0.15). The system is always neutralized.
- `placement`: `distance` (website default) or `monte_carlo`. Monte-Carlo placement is much slower: on a system of about 178,000 atoms it ran for more than 90 minutes.

### `simulation` (step 6)

Options left out keep the website's defaults:

| Key | Default | Allowed |
|---|---|---|
| `force_field` | `c36m` | `c36m`, `c36` (AMBER is not offered) |
| `engines` | `[gromacs]` | must include `gromacs`; also `namd`, `amber`, `openmm`, `charmm_openmm`, `genesis`, `desmond`, `lammps`, `tinker` |
| `hmr` | `false` | `true` / `false`; with `true` the website's production inputs use a 4 fs step |
| `wyf` | `false` | `true` / `false` (WYF cation–π parameters) |
| `temperature_K` | `303.15` | positive number |
| `ensemble` | `npt` | `nvt`, `npt`, `npat`, `npgt` |
| `surface_tension` | `0` | only with `ensemble: npgt`, dyne/cm |
| `charmm_minimization` | `true` | extra CHARMM minimization during input generation |

GROMACS is required because the final validation reads the GROMACS files. CHARMM inputs are always generated.

Options that this version does not set keep the website's defaults: PPM rotation/translation adjustments, hexagonal boxes, single-lipid (homogeneous) mode, the AMBER force fields, multi-site Ca²⁺, P21, DOMDEC and an explicit PME grid.

Mistakes are reported locally, before anything is uploaded: a missing `size`, fractional counts, `length_A` with `counts`, an unsupported salt or engine, `simulation` or `placement` with `builder: api`, and so on.

### Command-line options

The same settings as flags, checked by the same rules as the YAML file:

```bash
molsysforge build --protein protein.pdb --ligand bound.sdf --name receptor-a \
  --builder web --size counts --upper POPE:POPG=177:76 --lower POPE:POPG=168:72 \
  --salt KCl --ion-placement distance --force-field c36m --engines gromacs,openmm --hmr --wyf --temperature 303.15
```

`--size length` takes ratios in `--upper`/`--lower` plus `--length`. Web-only options (and CaCl2/MgCl2) are refused without `--builder web`, and `--margin` is refused with it.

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

After step 6 the website job itself is the build job: its archive is downloaded through the API, bound to the job ID and validated like an API build. Final validation also reads the archive to confirm the requested options: force field, WYF, engines and HMR (`input.config.dat`), time step, temperature and pressure coupling (`gromacs/step7_production.mdp`), ion placement (`step4.3_ion.inp`) and, with `size: counts`, the exact lipid counts. Any difference fails validation.

## Accounts and job IDs

Each account runs at most three CHARMM-GUI tasks at once, whichever builder they use. The website and the API both grant access to a job by its ID alone, not by the account that created it. Treat job IDs like passwords: do not post them, and keep logs that contain them private.
