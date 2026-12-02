# charmm-gui-cli

**English** | [中文](USAGE.zh-CN.md)

Build **membrane protein–ligand–lipid systems** directly from raw structures, without a browser and without manually splitting structures, writing YAML or managing tokens and intermediate files.

This is an independent, experimental client, not official CHARMM-GUI software. Structure upload/parameterization uses the website's HTTP forms, and the membrane is built with the official Quick Bilayer API; website changes may require updates. The program does not dock, does not choose protonation states for you, and does not claim that its output is adequately equilibrated.

## 1. Installing on Ubuntu 22.04+ / macOS

Clone the repository and install:

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git
cd charmm-gui-cli
bash install.sh
```

You can also download and unpack the release source archive, then run this in the unpacked directory:

```bash
bash install.sh
```

The same command also works directly in this project's source directory. Python 3.10+ and venv are required; if either is missing, the installer names the matching system package and never runs sudo/apt on its own. The first installation downloads dependencies, including RDKit, so it needs network access. The software is installed under your `~/.local`; the system Python is not changed, no virtual environment needs activating, and upgrades keep old versions.

```bash
# If ~/.local/bin is not on PATH yet, run this in the current terminal:
export PATH="$HOME/.local/bin:$PATH"

charmm-gui-cli doctor
charmm-gui-cli -h
```

A real non-root installation on Ubuntu 22.04 / Python 3.10 has been tested. For detailed installation, offline wheelhouses, custom directories and upgrades, see [docs/INSTALL.md](INSTALL.md). The installer does not install GROMACS, which is an optional local tool for input compilation checks; remote modeling does not depend on it.

The official command is lowercase `charmm-gui-cli`, not `C1i`. Do not distribute an entire development workspace as an installation package; release packages contain no user structures, accounts, tokens, cookies, past tasks or model archives.

## 2. Logging in once

```bash
charmm-gui-cli login
```

Enter your email and password when prompted. The program establishes both the API and website sessions and saves them to `~/.config/charmm-gui-cli/`; credential files have mode 0600 and the password is not saved. The session keeps working from other directories. When it expires, run `login` again.

```bash
charmm-gui-cli auth
```

By default `auth` only inspects local state and does not print credentials. `web_session_saved` does not mean the server session is still valid. For advanced reuse of an official token, see [docs/ADVANCED.md](ADVANCED.md).

## 3. Building directly from raw structures

### A. Protein PDB + bound ligand SDF (recommended)

```bash
charmm-gui-cli build \
  --protein protein.pdb \
  --ligand bound-ligand.sdf \
  --upper POPC=1 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
```

Both files must share the **same bound-pose coordinate frame**. The ligand needs reliable bond orders and formal charges. SDF V2000 is supported, as are V3000 and mol2 whose chemical definition can be preserved; the latter two are normalized to V2000. Rounding of coordinate fields caused by the conversion is recorded, and the bound pose is not rotated, translated or optimized. By default, missing hydrogens are added according to the chemical definition; pH/tautomers are not predicted.

Multi-record files never default to the first record, and no conformation is selected by docking score. Look at the names and scores listed by the precheck, then select a record explicitly (starting from 1):

```bash
charmm-gui-cli check --protein protein.pdb --ligand poses.sdf --ligand-pose 2
charmm-gui-cli build --name receptor-a --protein protein.pdb --ligand poses.sdf --ligand-pose 2
```

mol2 atom types must be recognizable by RDKit; partial and formal charges are reported separately, and missing hydrogens inferred from ordinary valence also need review. Conversion does not support more than 999 atoms/bonds, query structures, isotopes, radicals, special bonds or enhanced stereo groups, and never silently drops such definitions. PDBQT can use Meeko's embedded SMILES/indices, or `--ligand-smiles` with an explicit serial mapping; without a mapping, complete CONECT records and a unique graph correspondence are required. `--ligand-pose N` selects its Nth pose and never selects by score. See [PDBQT chemical definitions](ADVANCED.md#pdbqt-chemical-definitions-and-bound-poses).

### B. An already bound complex PDB

If the PDB contains reliable CONECT bond orders and charge information:

```bash
charmm-gui-cli build \
  --complex bound-complex.pdb \
  --ligand-resname LIG \
  --accept-conect-bond-orders \
  --salt KCl --salt-concentration 0.10
```

The program selects the ligand, splits protein/ligand, generates the chemical input and builds the model. There is no need to run `split` or create an SDF by hand first.

**`--accept-conect-bond-orders` explicitly confirms the source of the chemical information; it does not mean "ignore checks".** Ordinary PDBs often lack reliable bond orders, and coordinates alone cannot guarantee a correct chemical structure. Without trusted CONECT records, do not add this option just to pass the checks; supply the chemical definition in one of the ways below.

### C. Protein PDB + ligand PDB, optionally with a bound PDB

A ligand PDB with reliable CONECT records:

```bash
charmm-gui-cli build \
  --protein protein.pdb --ligand ligand.pdb \
  --accept-conect-bond-orders
```

All three files together:

```bash
charmm-gui-cli build \
  --protein protein.pdb --ligand ligand.pdb \
  --complex bound-complex.pdb --ligand-resname LIG \
  --accept-conect-bond-orders
```

When `--complex` is given, the final bound coordinates come from the complex, not from the free conformation of the separate ligand. The protein input must match the protein identity and coordinates in the complex. Atom names, elements and connectivity of the separate ligand must correspond unambiguously; inconsistent files are not ignored.

If the PDB has a connectivity graph but no trusted bond orders, use `--ligand-smiles '...'` to define bond orders and charges. A unique mapping from the element/connectivity graph to the template is required. With no connectivity graph or with symmetric ambiguity, bonds are not guessed from distances and the first mapping is not chosen arbitrarily. For complex transfers with specified stereochemistry, use a bound SDF.

### D. Complex PDB + chemical SDF with explicit names

```bash
charmm-gui-cli build \
  --complex bound-complex.pdb --ligand chemical.sdf \
  --ligand-resname LIG
```

Here the coordinates come from the complex and the chemical definition from the SDF. The SDF must have a `PDB_ATOM_NAMES` property listing the corresponding PDB atom names in SDF atom order; names must be unique, and the atom set and elements must match (including explicit hydrogens). If the complex has no CONECT records, the explicitly supplied SDF chemical graph is used; if it has CONECT records, they must agree. Unmatched hydrogens, ambiguous mappings and unverified stereochemistry transfers are explicitly rejected.

If you cannot provide a reliable mapping, use the bound SDF of option A directly. The tool does not treat similar names as an established chemical correspondence.

## 4. Parameters and defaults

| Parameter | Default / meaning |
| --- | --- |
| `--upper` / `--lower` | `POPC=1`; `POPC:CHL1=3:1` also works. These are ratios, not exact molecule counts |
| `--salt` | `KCl`; automatic acceptance in direct mode supports KCl and NaCl |
| `--salt-concentration` | 0.15 mol/L |
| `--margin` | 20 Å, lateral membrane margin |
| `--water-padding` | 22.5 Å, water layer margin along Z |
| `--orientation` | `ppm`; `prepared` requires the input to have the correct membrane orientation already |
| `--n-terminal` / `--c-terminal` | NTER / CTER for all protein chains, or per chain as `A=GLYP,B=NTER`; repeated per-chain options are joined |
| `--hydrogens` | `add_missing`; use `preserve` to keep existing hydrogens |
| `--ligand-resname` | LIG; exactly one ligand residue must be selected explicitly |
| `--out` | Optional; a task directory is created automatically. If given, it must be a new directory |
| `--name` | Optional unique task name; use `jobs status/resume/report NAME` |
| `--foreground` | Wait for the local workflow and return its exit code; the default runs in the background, viewed with `jobs watch NAME` |
| `--interval` | Regular polling interval in seconds; default 30, minimum 10; backoff or a server Retry-After may lengthen it |
| `--max-wait` | Polling budget of the local wait loop in seconds; default 21600 (6 hours). It is not remote cancellation or a hard total timeout |
| `--dry-run` | Local preparation and checks only; no login or upload; can be resumed later |
| `--grompp` / `--no-grompp` | By default, compile if gmx is detected; the former requires compilation, the latter skips it |
| `--gmx` | Default `gmx`; can be the path of an executable |

These defaults are not scientific recommendations for arbitrary membrane proteins. Multiple ligands/organic cofactors use the experimental `--components` entry point; see [components](COMPONENTS.md). Covalent ligands, complex metal coordination, automatic repair of missing segments and automatic pH selection are not supported. By default, crystal waters are removed, altlocs are chosen by completeness and occupancy, MSE is converted to MET, and inferable elements and chain IDs are filled in conservatively. Repairs are recorded in the check and input evidence, and original files are unchanged. Multi-model files need an explicit selection; other metals, cofactors and unknown residues still need explicit handling.

Ligands that are too close or too far away are rejected, for example when a protein–ligand heavy-atom distance is below 2.2 Å or the whole ligand of a single-ligand input is more than 6 Å away. Below 0.8 Å is a severe overlap; within 2.2 Å may be a covalent connection or a coordinate error. The current workflow does not support covalent ligands.

Environment acceptance checks direct evidence of the requested lipid types, water, ion types and concentration. Version 0.4.0 additionally checks the final lipid types, counts and requested ratios of the upper and lower leaflets, using evidence from the size stream, packing heads, final coordinates and PSF; a discrete rounding deviation of one molecule per type is allowed. Phospholipids with an explicit P head group and CHL1/O3 are supported; missing reliable evidence, unknown head groups or a changed coordinate convention block acceptance. SMILES conversion also rejects isotopes, radicals and dative bonds, to avoid silently changing the chemical definition.

## 5. Automatic task management and results

By default `build` automatically runs:

input checks/chemical conversion → hydrogen addition and merging → upload → CGenFF parameterization → PPM/bilayer building → download → topology, environment and relative-pose validation.

Progress is shown on stderr. Terminal stdout shows a readable summary, while pipes or `--json` produce machine-readable JSON. Results give the task, archive and full report locations. If GROMACS is installed, `grompp -maxwarn 0` runs automatically with the original minimization MDP; no MD is run. If it is not installed, the output clearly states that nothing was compiled.

```bash
# Most recent task; no need to remember intermediate paths
charmm-gui-cli jobs
charmm-gui-cli build-resume

# With several tasks, you can also name a task directory
charmm-gui-cli build-resume /path/to/run

# Runs in the background by default; view the log as needed
charmm-gui-cli build --name receptor-a --protein protein.pdb --ligand bound.sdf
charmm-gui-cli jobs watch receptor-a
```

Modeling runs in the background by default. A task only occupies `./<task-name>/` in the current directory, `--out DIR` can select another location, and the log is `run.log` in that directory. Follow it with `jobs watch NAME`; Ctrl-C only exits the viewer. Scripts and Slurm use `charmm-gui-cli --foreground build ...` to obtain the final exit code. Locations of old tasks are not migrated; `jobs` still finds them through the global index. The main results are:

- `charmm-gui.tgz`: the complete CHARMM-GUI model archive; only one copy is kept.
- `model/`: the extracted model and simulation inputs; only one copy is kept.
- `report.txt`: a directly readable acceptance result; detailed evidence is in `.charmm-gui/results/validation.json`.
- `inputs/`: the inputs actually used; `system-config.json` separates requested and applied parameters.

The program does not overwrite existing tasks or delete original structures. When the local preparation of a new task fails, only the staged content created by that run is withdrawn, and you can rebuild under the same name after fixing the problem; remote tasks, submission intents and unknown POSTs are not cleared because of this. The report cache verifies the archive, the actual model, inputs, configuration and compilation products. After an upgrade you can view historical reports with their original acceptance version; an explicit re-acceptance uses the current version.

The model is delivered as `model/` only after extraction is complete, so interruptions are recoverable. Modifying the model invalidates the old acceptance result. When the report of a new task is updated in place, user-edited `report.txt` and `README.txt` are first saved as `.user-edited` (numbered if necessary) before the reports are generated; these notes do not affect acceptance evidence. A modified model, `inputs/system-config.json` and existing separate exports are still not overwritten; keep your changes yourself or export to a new `--to` directory.

The wait loop has a default polling budget of 6 hours and a regular query interval of 30 seconds, adjustable with `--max-wait` and `--interval`. Synchronous POSTs, backoff and local acceptance are not hard-interrupted by this budget, and remote tasks are not canceled when it runs out; continue the same task with `jobs resume NAME`.

Exit code 0 of a background launch only means that it started; `jobs status NAME` shows the current state. In foreground mode, exit code 0 may also be a running state under `--no-wait`. A full completion shows `state: validated`; 2 means an error or failed validation, and 130 means an interruption or leaving the viewer.

`--wait/--no-wait` are retained compatibility options and no longer appear in the common help. They differ from `--foreground`: `--no-wait` advances only one round and may return while the membrane is still being built, after which an explicit resume is needed; it is not recommended as a substitute for the default background run. `--foreground` is suitable for scripts waiting for a final result only in the default waiting mode.

## 6. Local precheck and recovery

We recommend naming the precheck and then continuing the same task:

```bash
# No login needed; creates ./receptor-a/ by default, or use --out DIR for the task directory
charmm-gui-cli check --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf
charmm-gui-cli jobs status receptor-a
charmm-gui-cli jobs report receptor-a
charmm-gui-cli preview receptor-a

charmm-gui-cli login
charmm-gui-cli build --from-check receptor-a \
  --upper POPC:POPE=7:3 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
charmm-gui-cli jobs watch receptor-a
```

`inputs/` keeps the upload files actually prepared, `check.json` and `previews/` can be viewed directly, the log is `run.log`, and check and request evidence is in the hidden `.charmm-gui/`. After a successful precheck, the locations of the original files no longer matter; `build --from-check NAME` or `--from-check /path/to/task` does not reconvert the chemical structure or add hydrogens again, and does not copy out another set of inputs. When moving, keep the whole task directory, then link the new location with `jobs relink`.

Input selection, ligand pose, hydrogen handling and the chain-break policy are fixed at precheck time. When continuing, pass only modeling parameters; do not mix in YAML, raw structures, `--hydrogens` or input-processing options, and the task name or output directory cannot be changed. The first `build --from-check` (even with `--dry-run`, or if the login check then fails) fixes the membrane, ion, terminus and other settings. The same settings can be retried; different settings need a new task. A direct `jobs resume NAME` fixes the default settings, so use `build --from-check` first if you need custom ones.

A failed or interrupted precheck keeps the named task and its diagnostics and is never silently redone or overwritten. After fixing the original files, precheck again with a new task name/directory; do not edit the sealed `inputs/` or hidden evidence directly. `jobs clean/restore` can recoverably tidy such tasks but does not turn a failed precheck into a submittable one. Before modeling, `jobs report` only reports the local check and previews show the input structure rather than the final model; `jobs export` is available only once the final model has been obtained.

Without `check --name`, the separate precheck directory is still used (default `charmm-gui-checks/<timestamp>/`); such a legacy precheck cannot be continued with `--from-check`. YAML, batch and sweep still use their own preparation/recovery workflows and do not yet support referencing a separate precheck as input.

Backbone breaks are blocked by default. To explicitly accept separate fragments, add `--split-chain-breaks` to a named `check`; a later `build --from-check` inherits it automatically, so do not pass it again. If you run a separate `check` and a direct `build`, both must declare it; configuration files use `input_options.split_chain_breaks: true`. Look at the generated chain identifiers first, then set the per-fragment termini; missing segments are not filled in. See [fragment settings](ADVANCED.md#explicitly-separating-backbone-breaks).

```bash
charmm-gui-cli build \
  --complex bound-complex.pdb --accept-conect-bond-orders --dry-run
charmm-gui-cli login
charmm-gui-cli build-resume
```

`--dry-run` does not upload and saves the prepared local task. A later resume submits that task without reprocessing the inputs.

If the login has expired, run `login`, then `build-resume`. If a write request has an uncertain response, the program keeps the submission intent and does not blindly resend it, to avoid creating duplicate tasks. Such cases may still need a manual check of the remote task; automatic recovery from every website error cannot be guaranteed.

## Building with a configuration file

If you do not want to enter the membrane composition, salt concentration and other parameters each time, use the [default YAML template](../examples/default-build.yaml). Copy or download it to your own project directory as `system.yaml`, edit the `protein` and `ligand` paths and the modeling parameters, then run:

```bash
# Prepare locally only; continue the same task once it succeeds
charmm-gui-cli --lang en build system.yaml --name receptor-a --dry-run
charmm-gui-cli login
charmm-gui-cli jobs resume receptor-a
```

If you do not need a separate check, log in and run `charmm-gui-cli build system.yaml --name receptor-a` directly; choose one of the two. Relative structure paths are resolved against the YAML file's directory. An upper leaflet of POPC:POPE = 7:3 is written `upper: "POPC:POPE=7:3"`; the lower leaflet is configured separately.

After a task is created, resuming uses the saved configuration, and editing the original YAML does not change that task; use a new task name for another set of parameters. The configuration cannot be mixed with direct structure/model options, and run options such as `--name` and `--out` still go on the command line. The original 0.5.2 source package does not include this template, but it can be downloaded separately. For download locations, a complete configuration, parameter descriptions and recovery steps, see the [configuration file tutorial](ADVANCED.md#building-with-a-yaml-configuration-file).

## 7. Scientific validation scope and completed tests

The underlying real tests built CrtW–β-carotene with POPC and 0.10 M KCl: 367489 atoms, 942 POPC, 78620 waters, 143 K⁺ and 144 Cl⁻. The ligand's 40 heavy atoms and full connectivity graph were preserved, the ligand RMSD after fitting the final protein was 0.308 Å, and GROMACS 2024.4 `grompp -maxwarn 0` passed. An old model with the wrong salt conditions was correctly rejected.

A repeat test building directly from the original complex has also been completed. Version 0.4.0 completed leaflet, parameter-score, CHARMM-log and GROMACS acceptance for two independent real archives, and recovery acceptance of a batch reusing two completed archives also passed. See the [test record](TESTING.md).

**Passing validation is not certification for production simulation.** The server's short minimization still gives bent-improper warnings and has not been shown to be adequately converged or equilibrated. This output uses HMR, a 4 fs production MDP and 303.15 K; these are not defaults this tool guarantees to keep. Review protonation, orientation, ligand parameters, mass repartitioning, constraints and the complete equilibration workflow. Reports always keep `scientific_correctness_verified: false`.

For evidence and compatibility fixes, see [RESEARCH.md](../RESEARCH.md). For the test record, file manifest and release acceptance, see [docs/TESTING.md](TESTING.md).

## 8. Developers and advanced usage

```bash
python -m pip install -e '.[chem]'
python -m unittest discover -s tests -v
python3 scripts/build_release.py --out dist/new-release
```

For YAML, official tokens, custom sessions, prepared job IDs and low-level diagnostics, see [docs/ADVANCED.md](ADVANCED.md). Release packages do not contain the private CrtW PDB, so integration tests that depend on it are explicitly skipped; tests on synthetic data still run.

For named tasks, error categories and recovery, see [recovery](RECOVERY.md); for multi-system manifests, concurrency and summaries, see [batch modeling](BATCH.md).

```text
charmm_gui_cli/   CLI, input chemistry, authentication, HTTP/API, task management, validation
tests/            offline regression tests
scripts/          user-level installation and allowlisted release builds
install.sh        one-command installation entry point
docs/             installation, advanced usage, completeness and testing guides (English and Chinese)
examples/         advanced YAML examples
README.md         main guide in English
README.zh-CN.md   main guide in Chinese
RESEARCH.md       interface research and evidence from real modeling
```
