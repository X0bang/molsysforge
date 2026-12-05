# Features and usage

**English** | [简体中文](FEATURES.zh-CN.md)

This guide covers installation, login, building systems, task management and every option. The [README](../README.md) gives the overview.

This is an independent, experimental client, not official CHARMM-GUI software. Structure upload/parameterization uses the website's HTTP forms, and the membrane is built with the official Quick Bilayer API; website changes may require updates. The program does not dock, does not choose protonation states for you, and does not claim that its output is adequately equilibrated.

## Installation

Requires Ubuntu 22.04+ or macOS, Python 3.10+ and venv. The installer pulls in all dependencies.

```bash
git clone https://github.com/X0bang/molsysforge.git
cd molsysforge
bash install.sh
```

You can also download the source archive from [GitHub Releases](https://github.com/X0bang/molsysforge/releases), unpack it and run `bash install.sh`. If the command is not found, run `export PATH="$HOME/.local/bin:$PATH"`.

Clone the repository and install:

You can also download and unpack the release source archive, then run this in the unpacked directory:

```bash
bash install.sh
```

The same command also works directly in this project's source directory. Python 3.10+ and venv are required; if either is missing, the installer names the matching system package and never runs sudo/apt on its own. The first installation downloads dependencies, including RDKit, so it needs network access. The software is installed under your `~/.local`; the system Python is not changed, no virtual environment needs activating, and upgrades keep old versions.

```bash
# If ~/.local/bin is not on PATH yet, run this in the current terminal:
export PATH="$HOME/.local/bin:$PATH"

molsysforge doctor
molsysforge -h
```

A real non-root installation on Ubuntu 22.04 / Python 3.10 has been tested. For detailed installation, offline wheelhouses, custom directories and upgrades, see [docs/INSTALL.md](INSTALL.md). The installer does not install GROMACS, which is an optional local tool for input compilation checks; remote modeling does not depend on it.

The official command is lowercase `molsysforge`, not `C1i`. Do not distribute an entire development workspace as an installation package; release packages contain no user structures, accounts, tokens, cookies, past tasks or model archives.

### Updating

```bash
molsysforge update --check  # only check for a published version
molsysforge update          # verify the download and update; keeps old installations
```

Updates use only the latest official package on GitHub Releases and verify its SHA256. A failed update does not switch the command entry point, and login sessions and modeling data are never modified. If your older updater still uses the repository's `download` path, get the new source from Releases and run `bash install.sh` once, or run `git pull` in the source directory and reinstall. Automatic updates apply to isolated installations created by this project's installer; pip installations should be upgraded the way they were installed.

The project was previously named charmm-gui-cli. charmm-gui-cli 0.8.x is upgraded once with `bash install.sh` from the new source; the `charmm-gui-cli` command remains as an alias, existing logins, settings and tasks are carried over, and the former `CHARMMGUI_*`/`CHARMM_GUI_*` environment variables are still read. See [Upgrading from charmm-gui-cli](INSTALL.md#upgrading-from-charmm-gui-cli).

## Quick start

`molsysforge -h` shows the common workflow, `--help-all` lists advanced and compatibility commands, and `build -h` covers inputs and modeling parameters.

```bash
molsysforge doctor
molsysforge login

# The protein and ligand must share the coordinate frame of the bound pose
molsysforge build \
  --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf \
  --upper POPC=1 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
```

If you already have a complex PDB with trusted CONECT bond orders:

```bash
molsysforge build --complex complex.pdb \
  --ligand-resname LIG --accept-conect-bond-orders
```

Input preparation, upload, parameterization, membrane building, download and validation all run automatically. The program manages the login session and intermediate files.

## Login and session renewal

```bash
molsysforge login
```

Enter your email and password when prompted. The program establishes both the API and website sessions and saves them to `~/.config/molsysforge/`; credential files have mode 0600 and the password is not saved. The session keeps working from other directories. When it expires, run `login` again.

```bash
molsysforge account list
```

`account list` shows each saved account's login state and remaining validity from local files only, without printing credentials; a saved session may still have expired on the server. For advanced reuse of an official token, see [docs/ADVANCED.md](ADVANCED.md).

For long jobs, use `molsysforge login --remember`. The password is stored only in the system credential store, and when the token expires the program logs in again to both the API and the website. It does not resend modeling POSTs. On servers without a usable credential store, set `MOLSYSFORGE_PASSWORD_COMMAND` to a trusted command that prints the password on one line, then run `login --email EMAIL`. Neither the command nor the password is written to configuration, and a plain `login` does not remember the password. `doctor` shows the remaining JWT lifetime (decoded locally; server-side state is not checked). `logout` clears the selected local session and the corresponding remembered password; it does not delete tasks or revoke issued tokens. See [session renewal](ADVANCED.md#session-renewal-for-long-jobs).

Several CHARMM-GUI accounts, for example a personal and a group account or users of a shared HPC installation: `molsysforge account add lab` logs one in, `account list` shows all of them, `account use lab` switches, and `--account lab` uses one for a single command. Each task stays with the account that created it. See [multiple accounts](ADVANCED.md#multiple-accounts-and-hpc-deployment).

## Building a system

### A. Protein PDB + bound ligand SDF (recommended)

```bash
molsysforge build \
  --protein protein.pdb \
  --ligand bound-ligand.sdf \
  --upper POPC=1 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
```

Both files must share the **same bound-pose coordinate frame**. The ligand needs reliable bond orders and formal charges. SDF V2000 is supported, as are V3000 and mol2 whose chemical definition can be preserved; the latter two are normalized to V2000. Rounding of coordinate fields caused by the conversion is recorded, and the bound pose is not rotated, translated or optimized. By default, missing hydrogens are added according to the chemical definition; pH/tautomers are not predicted.

Multi-record files never default to the first record, and no conformation is selected by docking score. Look at the names and scores listed by the precheck, then select a record explicitly (starting from 1):

```bash
molsysforge check --protein protein.pdb --ligand poses.sdf --ligand-pose 2
molsysforge build --name receptor-a --protein protein.pdb --ligand poses.sdf --ligand-pose 2
```

mol2 atom types must be recognizable by RDKit; partial and formal charges are reported separately, and missing hydrogens inferred from ordinary valence also need review. Conversion does not support more than 999 atoms/bonds, query structures, isotopes, radicals, special bonds or enhanced stereo groups, and never silently drops such definitions. PDBQT can use Meeko's embedded SMILES/indices, or `--ligand-smiles` with an explicit serial mapping; without a mapping, complete CONECT records and a unique graph correspondence are required. `--ligand-pose N` selects its Nth pose and never selects by score. See [PDBQT chemical definitions](ADVANCED.md#pdbqt-chemical-definitions-and-bound-poses).

### B. An already bound complex PDB

If the PDB contains reliable CONECT bond orders and charge information:

```bash
molsysforge build \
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
molsysforge build \
  --protein protein.pdb --ligand ligand.pdb \
  --accept-conect-bond-orders
```

All three files together:

```bash
molsysforge build \
  --protein protein.pdb --ligand ligand.pdb \
  --complex bound-complex.pdb --ligand-resname LIG \
  --accept-conect-bond-orders
```

When `--complex` is given, the final bound coordinates come from the complex, not from the free conformation of the separate ligand. The protein input must match the protein identity and coordinates in the complex. Atom names, elements and connectivity of the separate ligand must correspond unambiguously; inconsistent files are not ignored.

If the PDB has a connectivity graph but no trusted bond orders, use `--ligand-smiles '...'` to define bond orders and charges. A unique mapping from the element/connectivity graph to the template is required. With no connectivity graph or with symmetric ambiguity, bonds are not guessed from distances and the first mapping is not chosen arbitrarily. For complex transfers with specified stereochemistry, use a bound SDF.

### D. Complex PDB + chemical SDF with explicit names

```bash
molsysforge build \
  --complex bound-complex.pdb --ligand chemical.sdf \
  --ligand-resname LIG
```

Here the coordinates come from the complex and the chemical definition from the SDF. The SDF must have a `PDB_ATOM_NAMES` property listing the corresponding PDB atom names in SDF atom order; names must be unique, and the atom set and elements must match (including explicit hydrogens). If the complex has no CONECT records, the explicitly supplied SDF chemical graph is used; if it has CONECT records, they must agree. Unmatched hydrogens, ambiguous mappings and unverified stereochemistry transfers are explicitly rejected.

If you cannot provide a reliable mapping, use the bound SDF of option A directly. The tool does not treat similar names as an established chemical correspondence.

### Ligand formats and bound poses

Ligands may be SDF V2000, or V3000/mol2/PDBQT when the chemical graph and explicit stereochemistry can be verifiably preserved (they are normalized to V2000, and coordinate rounding is recorded). PDBQT needs Meeko's embedded SMILES/indices, or `--ligand-smiles` with an explicit atom mapping/complete connectivity; bonds are never guessed from distances. For multi-record or multi-pose files you must choose explicitly, for example `--ligand-pose 2`. Numbering starts at 1, and nothing is selected by score. In YAML, write `input_options: {ligand_pose: 2}`. Partial charges in mol2/PDBQT are not formal charges, and the precheck asks you to review them. Original files are not rewritten; the selection, conversion, atom-name mapping and hashes are recorded in the input evidence.

### Lipids, termini and fragments

Lipid ratios can be written as `--upper POPC:POPE=7:3`. Names are first checked against a local catalog of common lipids. The catalog does not contain every lipid on the website; after checking an unusual name, use `--allow-unknown-lipids` (YAML: `membrane.allow_unknown_lipids: true`). For common names, see the [CHARMM-GUI lipid library](https://www.charmm-gui.org/?doc=archive&lib=lipid); not every API module supports every name.

Terminal patches can be set per chain, for example `--n-terminal A=GLYP,B=NTER`; segment names such as `PROA` also work. In YAML, use `preparation.terminals: {A: {n_terminal: GLYP}, B: {n_terminal: NTER}}`. Chains that are not listed use the common default.

Geometric backbone breaks are rejected by default. To explicitly accept separate fragments, add `--split-chain-breaks` to `check` / `build`, or set `input_options: {split_chain_breaks: true}`. Coordinates and a pre-split snapshot are kept, and missing segments are not filled in. Run `check` first to confirm the generated chains, then set the new ends with a selector such as `fragment:B=ACE`. Settings on the original chain apply only to the outer ends of its first/last fragments, and every end must pass source-topology and final-archive verification. This feature is experimental; see [fragment settings](ADVANCED.md#explicitly-separating-backbone-breaks).

### Input repair and rejection rules

Input preparation automatically repairs protein atom serials that can be safely renumbered, element columns that can be inferred, and blank chain IDs. Repairs are recorded in `check.json` and the preparation report, and original inputs are not modified. Duplicate serials involving ambiguous CONECT records still raise an error. Gly/Pro termini support `GLYP`/`PROP`; when the default `NTER` is unavailable, it is adjusted according to the options offered by the website and recorded.

Crystal waters are removed by default. MSE is converted to MET by default (Se→S, coordinates unchanged). Altlocs are resolved per residue by choosing the complete conformation with the highest occupancy and keeping the shared atoms. Repair records go into `check.json` and the `inputs/input-manifest.json` that is actually prepared; `check`, `build`, batch and sweep use the same rules.

```bash
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf --altloc B
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf --drop-hetero ZN
molsysforge build --protein protein.pdb --ligand bound-ligand.sdf --model 2 --drop-additives --name receptor-a
```

`--drop-hetero` takes residue names one at a time; wildcard removal is not supported. Metals/cofactors still need explicit handling: a failed precheck lists their positions, coordinating atoms or closest distances, and writes a `retained-components/` draft to the check directory. You must supply a reliable SDF, charges and parameters; the draft itself cannot be submitted. `--keep-mse` keeps the selenium, but the ordinary remote workflow rejects it; other modified residues are not converted automatically. Altlocs are chosen independently across residues, so check correlated conformations. Backbone C–N distances above 2.0 Å, unknown residues, elements unsupported by CGenFF, reserved-ligand-name conflicts and protein–ligand contacts below 2.2 Å are all blocked locally; LINK bonds/coordination need a dedicated workflow.

## Parameters and defaults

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

## Configuration files

You can also copy the [default configuration template](../examples/default-build.yaml) and edit the input paths, lipid ratios and other parameters:

```bash
cp examples/default-build.yaml system.yaml
# edit system.yaml, then run
molsysforge build system.yaml --name receptor-a
```

The configuration file must be passed explicitly and cannot be combined with structure/model options such as `--protein` and `--upper`. For the template, a complete parameter example, local checks and recovery steps, see the [configuration file tutorial](ADVANCED.md#building-with-a-yaml-configuration-file).

If you do not want to enter the membrane composition, salt concentration and other parameters each time, use the [default YAML template](../examples/default-build.yaml). Copy or download it to your own project directory as `system.yaml`, edit the `protein` and `ligand` paths and the modeling parameters, then run:

```bash
# Prepare locally only; continue the same task once it succeeds
molsysforge --lang en build system.yaml --name receptor-a --dry-run
molsysforge login
molsysforge jobs resume receptor-a
```

If you do not need a separate check, log in and run `molsysforge build system.yaml --name receptor-a` directly; choose one of the two. Relative structure paths are resolved against the YAML file's directory. An upper leaflet of POPC:POPE = 7:3 is written `upper: "POPC:POPE=7:3"`; the lower leaflet is configured separately.

After a task is created, resuming uses the saved configuration, and editing the original YAML does not change that task; use a new task name for another set of parameters. The configuration cannot be mixed with direct structure/model options, and run options such as `--name` and `--out` still go on the command line. The original 0.5.2 source package does not include this template, but it can be downloaded separately. For download locations, a complete configuration, parameter descriptions and recovery steps, see the [configuration file tutorial](ADVANCED.md#building-with-a-yaml-configuration-file).

## Precheck and recovery

We recommend naming the precheck and then continuing the same task:

```bash
# No login needed; creates ./receptor-a/ by default, or use --out DIR for the task directory
molsysforge check --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf
molsysforge jobs status receptor-a
molsysforge jobs report receptor-a
molsysforge preview receptor-a

molsysforge login
molsysforge build --from-check receptor-a \
  --upper POPC:POPE=7:3 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
molsysforge jobs watch receptor-a
```

`inputs/` keeps the upload files actually prepared, `check.json` and `previews/` can be viewed directly, the log is `run.log`, and check and request evidence is in the hidden `.charmm-gui/`. After a successful precheck, the locations of the original files no longer matter; `build --from-check NAME` or `--from-check /path/to/task` does not reconvert the chemical structure or add hydrogens again, and does not copy out another set of inputs. When moving, keep the whole task directory, then link the new location with `jobs relink`.

Input selection, ligand pose, hydrogen handling and the chain-break policy are fixed at precheck time. When continuing, pass only modeling parameters; do not mix in YAML, raw structures, `--hydrogens` or input-processing options, and the task name or output directory cannot be changed. The first `build --from-check` (even with `--dry-run`, or if the login check then fails) fixes the membrane, ion, terminus and other settings. The same settings can be retried; different settings need a new task. A direct `jobs resume NAME` fixes the default settings, so use `build --from-check` first if you need custom ones.

A failed or interrupted precheck keeps the named task and its diagnostics and is never silently redone or overwritten. After fixing the original files, precheck again with a new task name/directory; do not edit the sealed `inputs/` or hidden evidence directly. `jobs clean/restore` can recoverably tidy such tasks but does not turn a failed precheck into a submittable one. Before modeling, `jobs report` only reports the local check and previews show the input structure rather than the final model; `jobs export` is available only once the final model has been obtained.

Without `check --name`, the separate precheck directory is still used (default `charmm-gui-checks/<timestamp>/`); such a legacy precheck cannot be continued with `--from-check`. YAML, batch and sweep still use their own preparation/recovery workflows and do not yet support referencing a separate precheck as input.

Backbone breaks are blocked by default. To explicitly accept separate fragments, add `--split-chain-breaks` to a named `check`; a later `build --from-check` inherits it automatically, so do not pass it again. If you run a separate `check` and a direct `build`, both must declare it; configuration files use `input_options.split_chain_breaks: true`. Look at the generated chain identifiers first, then set the per-fragment termini; missing segments are not filled in. See [fragment settings](ADVANCED.md#explicitly-separating-backbone-breaks).

```bash
molsysforge build \
  --complex bound-complex.pdb --accept-conect-bond-orders --dry-run
molsysforge login
molsysforge build-resume
```

`--dry-run` does not upload and saves the prepared local task. A later resume submits that task without reprocessing the inputs.

If the login has expired, run `login`, then `build-resume`. If a write request has an uncertain response, the program keeps the submission intent and does not blindly resend it, to avoid creating duplicate tasks. Such cases may still need a manual check of the remote task; automatic recovery from every website error cannot be guaranteed.

### Precheck, then continue the same task

```bash
molsysforge check --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf
molsysforge build --from-check receptor-a \
  --upper POPC:POPE=7:3 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
molsysforge jobs watch receptor-a
```

A named precheck needs no login and saves the check results, previews and prepared inputs in `./receptor-a/`. The later build uses these files directly; it does not reprocess the original structures or create a second task. `check --out DIR` selects the task directory. `build --from-check` takes no structure files, input-processing options or other output location.

The first `build --from-check` (including `--dry-run`) fixes the modeling parameters, and the task can only be resumed with the same settings; to change them, create a new task. Running `jobs resume receptor-a` directly selects the default modeling parameters, so if you need custom lipids, salt or termini, run the `build --from-check` above first. See [precheck and recovery](#precheck-and-recovery).

A named precheck and the later build share one task directory. Standalone prechecks without `--name` keep their original behavior: they default to `charmm-gui-checks/<timestamp>/` and cannot be continued with `--from-check`. `check --open` opens the PNG previews.

`check` shows failure reasons, automatic repairs and items for structural review; `check --full` shows the full evidence. `--json`, `--lang` and `--foreground` can go before or after the subcommand. If the initial local preparation of a direct `build` fails, the task name is not taken; an explicitly named precheck keeps its failed directory and records so you can inspect the cause.

Common configuration and path errors name the specific file and how to recheck it locally, without echoing YAML content. The default baseline check suggested for direct-parameter errors does not stand in for your custom settings; after fixing the parameters, verify them with `build --dry-run`.

The precheck also lists the composition by model, TER, chain and segment, and flags nucleic acids, glycans and LINK connections so that they are not mistaken for protein or for ordinary removable ligands. Residue states explicitly given in the input are recorded in the preparation evidence; no pH is chosen automatically and original coordinates are unchanged. During a build, the corresponding atom types, charges and connectivity in the website's source PDB/PSF are verified before the membrane build is submitted, and the final assembly is verified again at acceptance. If a state cannot be matched uniquely to the server form or cannot be verified, the build stops and keeps the evidence; it does not fall back to submitting an ordinary residue.

### Network interruptions and submission reconciliation

Web modeling POSTs use a default read timeout of 900 seconds and log a heartbeat every 30 seconds while waiting; adjust this with `--post-timeout 1800`. The single-request GET timeout is unchanged, and short outages during modeling are retried with backoff for up to 20 minutes by default; `jobs status` shows network waits. Set `MOLSYSFORGE_GET_RETRY_SECONDS=600` for 10 minutes (range 0–1800; 0 uses short retries). Standalone queries still use short retries, and POSTs with an unknown outcome are never resent automatically.

While the website is compressing an archive, it is polled at 20–30 second intervals, then with increasing backoff, honoring longer server-provided waits. The terminal and `jobs watch` show byte-level download progress; failed responses stay in `.charmm-gui/downloads/` and do not clutter the task root. Conversion speedups are still in [equivalence validation](CONVERSION.md), and ordinary modeling does not disable the website's conversion.

```bash
molsysforge jobs reconcile receptor-a  # check the submission outcome with GET only
# Use only after confirming manually that the website did not receive the submission:
molsysforge jobs reconcile receptor-a --confirm-not-submitted
```

After reconciliation succeeds, run `jobs resume`. If the upload response lost the source job ID entirely, confirm it on the website first, then add `--source-jobid ID`. When the outcome cannot be determined, the intent is kept and the website link is shown; old intents are archived, not deleted.

### Moving a task

When you move a task, keep the whole directory (including the hidden `.charmm-gui/`). If the original location is missing, the program looks up the task by identity in the current directory and its subdirectories; other locations can be linked explicitly:

```bash
molsysforge jobs relink receptor-a /new/path/receptor-a
```

New tasks store relative paths internally; old records remain readable and are not migrated automatically. Multiple copies are never chosen automatically, and linking does not resubmit a task.

## Tasks and results

By default `build` automatically runs:

input checks/chemical conversion → hydrogen addition and merging → upload → CGenFF parameterization → PPM/bilayer building → download → topology, environment and relative-pose validation.

Progress is shown on stderr. Terminal stdout shows a readable summary, while pipes or `--json` produce machine-readable JSON. Results give the task, archive and full report locations. If GROMACS is installed, `grompp -maxwarn 0` runs automatically with the original minimization MDP; no MD is run. If it is not installed, the output clearly states that nothing was compiled.

```bash
# Most recent task; no need to remember intermediate paths
molsysforge jobs
molsysforge build-resume

# With several tasks, you can also name a task directory
molsysforge build-resume /path/to/run

# Runs in the background by default; view the log as needed
molsysforge build --name receptor-a --protein protein.pdb --ligand bound.sdf
molsysforge jobs watch receptor-a
```

Modeling runs in the background by default. A task only occupies `./<task-name>/` in the current directory, `--out DIR` can select another location, and the log is `run.log` in that directory. Follow it with `jobs watch NAME`; Ctrl-C only exits the viewer. Scripts and Slurm use `molsysforge --foreground build ...` to obtain the final exit code. Locations of old tasks are not migrated; `jobs` still finds them through the global index. The main results are:

- `charmm-gui.tgz`: the complete CHARMM-GUI model archive; only one copy is kept.
- `model/`: the extracted model and simulation inputs; only one copy is kept.
- `report.txt`: a directly readable acceptance result; detailed evidence is in `.charmm-gui/results/validation.json`.
- `inputs/`: the inputs actually used; `system-config.json` separates requested and applied parameters.

The program does not overwrite existing tasks or delete original structures. When the local preparation of a new task fails, only the staged content created by that run is withdrawn, and you can rebuild under the same name after fixing the problem; remote tasks, submission intents and unknown POSTs are not cleared because of this. The report cache verifies the archive, the actual model, inputs, configuration and compilation products. After an upgrade you can view historical reports with their original acceptance version; an explicit re-acceptance uses the current version.

The model is delivered as `model/` only after extraction is complete, so interruptions are recoverable. Modifying the model invalidates the old acceptance result. When the report of a new task is updated in place, user-edited `report.txt` and `README.txt` are first saved as `.user-edited` (numbered if necessary) before the reports are generated; these notes do not affect acceptance evidence. A modified model, `inputs/system-config.json` and existing separate exports are still not overwritten; keep your changes yourself or export to a new `--to` directory.

The wait loop has a default polling budget of 6 hours and a regular query interval of 30 seconds, adjustable with `--max-wait` and `--interval`. Synchronous POSTs, backoff and local acceptance are not hard-interrupted by this budget, and remote tasks are not canceled when it runs out; continue the same task with `jobs resume NAME`.

Exit code 0 of a background launch only means that it started; `jobs status NAME` shows the current state. In foreground mode, exit code 0 may also be a running state under `--no-wait`. A full completion shows `state: validated`; 2 means an error or failed validation, and 130 means an interruption or leaving the viewer.

`--wait/--no-wait` are retained compatibility options and no longer appear in the common help. They differ from `--foreground`: `--no-wait` advances only one round and may return while the membrane is still being built, after which an explicit resume is needed; it is not recommended as a substitute for the default background run. `--foreground` is suitable for scripts waiting for a final result only in the default waiting mode.

### Running in the background

`build`, `build-resume` and `jobs resume` run in the background by default. Local preparation and the login check happen in the foreground first; after launch, the task name, PID, log and viewing command are shown. Closing the terminal does not affect the task, and leaving `watch` does not stop modeling.

```bash
molsysforge jobs list
molsysforge jobs watch receptor-a   # Ctrl-C only exits the viewer
molsysforge jobs status receptor-a
molsysforge --foreground build system.yaml --name receptor-b
molsysforge --foreground jobs resume receptor-b  # scripts/Slurm: wait and return the final exit code
```

`jobs status/list` separates local processes from remote records. Without an active run lock, an old `running` stage is not treated as currently running; if the website was not queried, the remote stage is labeled "last recorded". Old error records are also classified as remote failure, local failure, paused or unknown submission. JSON keeps the original fields and adds `execution_summary` and the read-only `submission_evidence`; diagnostics do not modify submission intents or resend requests.

When a background process ends, macOS attempts a system notification, and Linux desktops use `notify-send` when available. Notifications contain no account or structure content. A missing notification service, a headless server or a failed notification does not affect the task result. On a server, follow progress with `jobs watch NAME` or `tail -f NAME/run.log`; email and webhooks are not supported yet.

### Task directory and results

A new task creates `./<task-name>/` in the directory where the command runs; `--out DIR` sets the full task directory. The archive and the extracted model are each stored once, downloaded and validated directly in that directory. There is no separate `charmm-gui-runs/<task-name>/`, and nothing is copied again on completion.

```text
receptor-a/
  charmm-gui.tgz       original website archive
  model/              extracted model and simulation inputs
  previews/           generated PNG previews; model coordinates are not copied
  report.txt          acceptance result
  inputs/             structures actually uploaded; system-config.json separates requested/applied
  run.log             full log; can be followed with tail -f
  README.txt
  .charmm-gui/        state, submission intents, snapshots, download receipts and hash evidence
```

The completion summary shows the task directory. Keep the whole directory: deleting the only archive or the internal evidence makes the acceptance report unverifiable. The global task index is stored separately in `~/.local/share/molsysforge/index/` (honoring `XDG_DATA_HOME`); login sessions remain in `~/.config/molsysforge/`. The index contains no account data or structure copies, and `jobs` can be queried from any directory. Old tasks are still read with their original layout and are not moved automatically.

```bash
molsysforge -h            # quick guide
molsysforge build -h      # input combinations and modeling parameters
molsysforge jobs          # tasks and result locations
molsysforge jobs status receptor-a
molsysforge jobs resume receptor-a
molsysforge jobs report receptor-a
molsysforge jobs report receptor-a --format text
molsysforge jobs report receptor-a --format html --out result.html
molsysforge build-resume  # continue the most recent task
```

The main outputs are `charmm-gui.tgz`, `model/` and `report.txt` in the task directory; the full JSON acceptance evidence is in `.charmm-gui/results/validation.json`. If GROMACS is detected, an input compilation check runs automatically. No MD is run.

The terminal and reports show requested settings and submission records separately; for example, an automatic fallback from NTER to GLYP is shown as `NTER → GLYP`. Unknown submission results or history-only records are labeled as such, and requested values are not presented as applied. `inputs/system-config.json` keeps the original requested/applied fields and adds a per-chain `parameter_summary`.

### Exporting and cleaning up

```bash
molsysforge jobs export receptor-a
molsysforge jobs export receptor-a --to ./my-model
```

For new tasks, `jobs export NAME` only updates the human-readable report and does not copy large files; only an explicit `--to` creates a separate copy of the results. An edited `report.txt` or `README.txt` is first saved as a `.user-edited` file before a new report is generated. Changes to the model and input configuration are not overwritten. For old tasks, `export` keeps its original separate-export behavior. `--to` names the directory itself, not its parent; directories of other tasks and independently exported files you have edited are not overwritten.

Exports of old tasks keep the original acceptance version in the report. They still verify the archive, inputs, parameters and compilation products, but this does not count as re-acceptance by the new version.

Tasks that fail acceptance can still deliver a diagnostic report; the report and terminal clearly show the failure and never mark it as passed. Tasks whose download and acceptance are unfinished cannot be exported. After a successful download, this run's `.download-*` and `.normalized-*` files are removed; export and download recovery also remove historical temporary copies whose bytes exactly match the verified archive. Failed or mismatched responses are kept for diagnosis, and no whole-directory cleanup is done.

For a local index entry you no longer need, `jobs forget NAME` shows the plan, and adding `--yes` after confirmation archives it; all task files are kept. Use `jobs relink NAME /path/to/NAME` to restore the registration. Indexes of running tasks or tasks with an unknown submission outcome cannot be cleaned. This command does not cancel website jobs or free the disk space used by models.

To tidy up the task directory as well, `jobs clean NAME` only previews by default; `--yes` moves the whole inactive task to `.charmm-gui-trash/<operation-id>/task/` alongside it, without copying or permanently deleting files. `jobs restore OPERATION_ID` previews the restore, and `--yes` performs it; `--to NEW_DIR --no-register` restores only the files when the original location or name is taken. Quarantine does not free disk space or cancel website jobs; active tasks, unknown submissions and members of unfinished batches are protected. For detailed limits, see [recovery](RECOVERY.md).

## Batches, sweeps and multi-component systems

For batch modeling, use the [manifest example](../examples/batch.yaml):

```bash
molsysforge batch batch.yaml --out runs/campaign --dry-run
molsysforge batch-resume runs/campaign --max-active 2
molsysforge batch-status runs/campaign
```

Each item is validated automatically, and the batch generates a JSON/CSV summary.

Batch manifests support the same v2 sectioned parameters as `build`; the old v1 format stays compatible. `batch --name series-a` and `sweep --name scan-a` name the container. A CLI dry-run is not registered in the global task list; it is registered only on an actual resume. On a TTY, batch/sweep/status/preview show summaries; pipes and `--json` keep machine output. After fixing a local input failure that was never submitted, use `batch-resume DIR --retry-failed-local`; items with partial directories or submission evidence are not rebuilt. See [batch workflow](BATCH.md).

Local prechecks, three-view PNGs, parameter sweeps and multi-component systems:

```bash
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf
molsysforge preview receptor-a
molsysforge sweep sweep.yaml --dry-run
molsysforge sweep-resume SCAN_DIR --max-active 2
molsysforge build --complex bound.pdb --components components.yaml
```

Sweeps use the [manifest example](../examples/sweep.yaml) and reuse verified preprocessing; the [multi-component manifest](../examples/components.yaml) is an experimental entry point. Minimization, equilibration and production simulation are never run locally.

Batches and sweeps are multi-task containers, placed by default in the current directory as `./<name>/` (or `./batch-…/` / `./sweep-…/` when unnamed), with the same single-directory layout inside each child task. Standalone `preview` output goes to `charmm-gui-previews/`. Batch scheduling runs in the foreground.

Each CHARMM-GUI account runs at most three tasks at once across all commands on this machine. The website itself refuses a fourth simultaneous project with "You cannot submit more than 3 CHARMM-GUI projects simultaneously". Further `build` or resume commands wait for a free slot; batch and sweep members wait in the queue as `waiting_account_slot`.

## Language and output

Chinese and English are supported; the default is English. The language is detected in the order `--lang` > `MOLSYSFORGE_LANG` > `LANGUAGE` (in colon-separated order) > `LC_ALL` > `LC_MESSAGES` > `LANG`. Chinese locales map to Chinese and other languages to English; empty values, `C` and `POSIX` (including `C.UTF-8`) are skipped and detection continues.

```bash
molsysforge --lang zh login
molsysforge --lang en build -h
molsysforge --json jobs status receptor-a

# Fix the language for this terminal without changing the system locale
export MOLSYSFORGE_LANG=zh  # Chinese; use en for English
# unset MOLSYSFORGE_LANG   # restore detection from the system locale
```

Global options can go before or after the subcommand. In an interactive terminal, login, check, build/build-resume, status, update and jobs list/status/resume show readable summaries; redirection, pipes, commands without a registered summary and `--json` keep JSON output. JSON field names, structure and error categories are not translated. `jobs report --format text/html` selects the report format explicitly. If the server locale is C or English, add `export MOLSYSFORGE_LANG=zh` to `~/.bashrc` and open a new terminal to use Chinese. Older English messages that have not been migrated are in [this list](I18N-TODO.md).

## Scientific scope and validation

This tool does not dock molecules, choose protonation states automatically or repair missing segments; ligands need a reliable chemical definition. Fixing a format is not fixing a chemical structure. Passing acceptance and GROMACS input compilation does not mean a system has been adequately minimized, equilibrated or run through production simulation. Users must review structures, force-field parameters and simulation settings, and changes to the website interface may require updates.

The underlying real tests built CrtW–β-carotene with POPC and 0.10 M KCl: 367489 atoms, 942 POPC, 78620 waters, 143 K⁺ and 144 Cl⁻. The ligand's 40 heavy atoms and full connectivity graph were preserved, the ligand RMSD after fitting the final protein was 0.308 Å, and GROMACS 2024.4 `grompp -maxwarn 0` passed. An old model with the wrong salt conditions was correctly rejected.

A repeat test building directly from the original complex has also been completed. Version 0.4.0 completed leaflet, parameter-score, CHARMM-log and GROMACS acceptance for two independent real archives, and recovery acceptance of a batch reusing two completed archives also passed. See the [test record](TESTING.md).

**Passing validation is not certification for production simulation.** The server's short minimization still gives bent-improper warnings and has not been shown to be adequately converged or equilibrated. This output uses HMR, a 4 fs production MDP and 303.15 K; these are not defaults this tool guarantees to keep. Review protonation, orientation, ligand parameters, mass repartitioning, constraints and the complete equilibration workflow. Reports always keep `scientific_correctness_verified: false`.

For evidence and compatibility fixes, see [RESEARCH.md](../RESEARCH.md). For the test record, file manifest and release acceptance, see [docs/TESTING.md](TESTING.md).

## Development

`commands/` holds subcommand handlers, `pipeline/` the modeling workflow, `remote/` website access, `chem/` structure normalization and chemistry checks, `store/` task, index, delivery and session management, `presentation/` terminal summaries and reports, and `locales/` bilingual text. Old top-level modules in the package remain only as compatibility import entry points. Release packages are published only on GitHub Releases; for version history, see the [CHANGELOG](../CHANGELOG.md).

```bash
python -m pip install '.[chem]'
MOLSYSFORGE_LANG=en python -m unittest discover -s tests -q
MOLSYSFORGE_LANG=zh python -m unittest discover -s tests -q
```

```bash
python -m pip install -e '.[chem]'
python -m unittest discover -s tests -v
python3 scripts/build_release.py --out dist/new-release
```

For YAML, official tokens, custom sessions, prepared job IDs and low-level diagnostics, see [docs/ADVANCED.md](ADVANCED.md). Release packages do not contain the private CrtW PDB, so integration tests that depend on it are explicitly skipped; tests on synthetic data still run.

For named tasks, error categories and recovery, see [recovery](RECOVERY.md); for multi-system manifests, concurrency and summaries, see [batch modeling](BATCH.md).

```text
molsysforge/   CLI, input chemistry, authentication, HTTP/API, task management, validation
tests/            offline regression tests
scripts/          user-level installation and allowlisted release builds
install.sh        one-command installation entry point
docs/             installation, advanced usage, completeness and testing guides (English and Chinese)
examples/         advanced YAML examples
README.md         main guide in English
README.zh-CN.md   main guide in Chinese
RESEARCH.md       interface research and evidence from real modeling
```

## Disclaimer and responsible use

This project is intended for research and teaching. It is experimental and is not official CHARMM-GUI software. Users must review modeling results independently. They are not medical, clinical or other professional advice and come with no guarantee of fitness for any particular purpose.

Users are responsible for having lawful permission to use accounts, input data and third-party services, and for complying with applicable law, research ethics and the terms of use of services such as CHARMM-GUI. Illegal use, unauthorized access, bypassing access restrictions, harming third-party rights, interfering with service operation and other abuse are not allowed. Users are solely responsible for their inputs, operations, use of results and any consequences; the authors and maintainers do not endorse or authorize any illegal or improper use.

This software is provided "as is", without warranty of any kind, express or implied. To the maximum extent permitted by applicable law, the authors and maintainers are not liable for any loss arising from the use of, or inability to use, this software, including data loss, incorrect results, service interruption and other damages.
