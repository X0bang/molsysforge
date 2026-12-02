# charmm-gui-cli

**English** | [中文](README.zh-CN.md)

Build membrane protein–ligand–lipid systems from the command line, without a browser or manual handling of intermediate files. This is an independent, experimental client. It is not official CHARMM-GUI software.

Built on CHARMM-GUI's official REST API; the steps the API does not expose are driven through the web interface. Batch and sweep submissions are throttled (`--max-active`, `--submit-interval`), and the tool performs the same actions a logged-in academic user would perform by hand.

> **Academic use only.** CHARMM-GUI is free for academic and governmental use and does not cover commercial use or collaboration with commercial entities — see [their license](https://www.charmm-gui.org/?doc=license_cgui). Please cite Jo, Kim, Iyer & Im (2008), [J. Comput. Chem. 29:1859–1865](https://doi.org/10.1002/jcc.20945).

## Installation

Requires Ubuntu 22.04+ or macOS, Python 3.10+ and venv. The installer pulls in all dependencies, including RDKit, and leaves the system Python unchanged.

```bash
git clone https://github.com/X0bang/charmm-gui-cli.git
cd charmm-gui-cli
bash install.sh
```

You can also download the source archive from [GitHub Releases](https://github.com/X0bang/charmm-gui-cli/releases), unpack it and run `bash install.sh`. If the command is not found, run `export PATH="$HOME/.local/bin:$PATH"`.

## Quick start

`charmm-gui-cli -h` shows the common workflow, `--help-all` lists advanced and compatibility commands, and `build -h` covers inputs and modeling parameters.

```bash
charmm-gui-cli doctor
charmm-gui-cli login

# The protein and ligand must share the coordinate frame of the bound pose
charmm-gui-cli build \
  --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf \
  --upper POPC=1 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
```

If you already have a complex PDB with trusted CONECT bond orders:

```bash
charmm-gui-cli build --complex complex.pdb \
  --ligand-resname LIG --accept-conect-bond-orders
```

Input preparation, upload, parameterization, membrane building, download and validation all run automatically. The program manages the login session and intermediate files.

## Login and session renewal

For long jobs, use `charmm-gui-cli login --remember`. The password is stored only in the system credential store, and when the token expires the program logs in again to both the API and the website. It does not resend modeling POSTs. On servers without a usable credential store, set `CHARMM_GUI_PASSWORD_COMMAND` to a trusted command that prints the password on one line, then run `login --email EMAIL`. Neither the command nor the password is written to configuration, and a plain `login` does not remember the password. `doctor` shows the remaining JWT lifetime (decoded locally; server-side state is not checked). `logout` clears the selected local session and the corresponding remembered password; it does not delete tasks or revoke issued tokens. See [session renewal](docs/ADVANCED.md#session-renewal-for-long-jobs).

Several CHARMM-GUI accounts, for example a personal and a group account or users of a shared HPC installation: `charmm-gui-cli account add lab` logs one in, `account list` shows all of them, `account use lab` switches, and `--account lab` uses one for a single command. Each task stays with the account that created it. See [multiple accounts](docs/ADVANCED.md#multiple-accounts-and-hpc-deployment).

## Updating

```bash
charmm-gui-cli update --check  # only check for a published version
charmm-gui-cli update          # verify the download and update; keeps old installations
```

Updates use only the latest official package on GitHub Releases and verify its SHA256. A failed update does not switch the command entry point, and login sessions and modeling data are never modified. If your older updater still uses the repository's `download` path, get the new source from Releases and run `bash install.sh` once, or run `git pull` in the source directory and reinstall. Automatic updates apply to isolated installations created by this project's installer; pip installations should be upgraded the way they were installed.

## Usage

### Ligand formats and bound poses

Ligands may be SDF V2000, or V3000/mol2/PDBQT when the chemical graph and explicit stereochemistry can be verifiably preserved (they are normalized to V2000, and coordinate rounding is recorded). PDBQT needs Meeko's embedded SMILES/indices, or `--ligand-smiles` with an explicit atom mapping/complete connectivity; bonds are never guessed from distances. For multi-record or multi-pose files you must choose explicitly, for example `--ligand-pose 2`. Numbering starts at 1, and nothing is selected by score. In YAML, write `input_options: {ligand_pose: 2}`. Partial charges in mol2/PDBQT are not formal charges, and the precheck asks you to review them. Original files are not rewritten; the selection, conversion, atom-name mapping and hashes are recorded in the input evidence.

### Lipids, termini and fragments

Lipid ratios can be written as `--upper POPC:POPE=7:3`. Names are first checked against a local catalog of common lipids. The catalog does not contain every lipid on the website; after checking an unusual name, use `--allow-unknown-lipids` (YAML: `membrane.allow_unknown_lipids: true`). For common names, see the [CHARMM-GUI lipid library](https://www.charmm-gui.org/?doc=archive&lib=lipid); not every API module supports every name.

Terminal patches can be set per chain, for example `--n-terminal A=GLYP,B=NTER`; segment names such as `PROA` also work. In YAML, use `preparation.terminals: {A: {n_terminal: GLYP}, B: {n_terminal: NTER}}`. Chains that are not listed use the common default.

Geometric backbone breaks are rejected by default. To explicitly accept separate fragments, add `--split-chain-breaks` to `check` / `build`, or set `input_options: {split_chain_breaks: true}`. Coordinates and a pre-split snapshot are kept, and missing segments are not filled in. Run `check` first to confirm the generated chains, then set the new ends with a selector such as `fragment:B=ACE`. Settings on the original chain apply only to the outer ends of its first/last fragments, and every end must pass source-topology and final-archive verification. This feature is experimental; see [fragment settings](docs/ADVANCED.md#explicitly-separating-backbone-breaks).

### Input repair and rejection rules

Input preparation automatically repairs protein atom serials that can be safely renumbered, element columns that can be inferred, and blank chain IDs. Repairs are recorded in `check.json` and the preparation report, and original inputs are not modified. Duplicate serials involving ambiguous CONECT records still raise an error. Gly/Pro termini support `GLYP`/`PROP`; when the default `NTER` is unavailable, it is adjusted according to the options offered by the website and recorded.

Crystal waters are removed by default. MSE is converted to MET by default (Se→S, coordinates unchanged). Altlocs are resolved per residue by choosing the complete conformation with the highest occupancy and keeping the shared atoms. Repair records go into `check.json` and the `inputs/input-manifest.json` that is actually prepared; `check`, `build`, batch and sweep use the same rules.

```bash
charmm-gui-cli check --protein protein.pdb --ligand bound-ligand.sdf --altloc B
charmm-gui-cli check --protein protein.pdb --ligand bound-ligand.sdf --drop-hetero ZN
charmm-gui-cli build --protein protein.pdb --ligand bound-ligand.sdf --model 2 --drop-additives --name receptor-a
```

`--drop-hetero` takes residue names one at a time; wildcard removal is not supported. Metals/cofactors still need explicit handling: a failed precheck lists their positions, coordinating atoms or closest distances, and writes a `retained-components/` draft to the check directory. You must supply a reliable SDF, charges and parameters; the draft itself cannot be submitted. `--keep-mse` keeps the selenium, but the ordinary remote workflow rejects it; other modified residues are not converted automatically. Altlocs are chosen independently across residues, so check correlated conformations. Backbone C–N distances above 2.0 Å, unknown residues, elements unsupported by CGenFF, reserved-ligand-name conflicts and protein–ligand contacts below 2.2 Å are all blocked locally; LINK bonds/coordination need a dedicated workflow.

### Using a YAML configuration file

You can also copy the [default configuration template](examples/default-build.yaml) and edit the input paths, lipid ratios and other parameters:

```bash
cp examples/default-build.yaml system.yaml
# edit system.yaml, then run
charmm-gui-cli build system.yaml --name receptor-a
```

The configuration file must be passed explicitly and cannot be combined with structure/model options such as `--protein` and `--upper`. For the template, a complete parameter example, local checks and recovery steps, see the [configuration file tutorial](docs/ADVANCED.md#building-with-a-yaml-configuration-file).

### Precheck, then continue the same task

```bash
charmm-gui-cli check --name receptor-a \
  --protein protein.pdb --ligand bound-ligand.sdf
charmm-gui-cli build --from-check receptor-a \
  --upper POPC:POPE=7:3 --lower POPC=1 \
  --salt KCl --salt-concentration 0.10
charmm-gui-cli jobs watch receptor-a
```

A named precheck needs no login and saves the check results, previews and prepared inputs in `./receptor-a/`. The later build uses these files directly; it does not reprocess the original structures or create a second task. `check --out DIR` selects the task directory. `build --from-check` takes no structure files, input-processing options or other output location.

The first `build --from-check` (including `--dry-run`) fixes the modeling parameters, and the task can only be resumed with the same settings; to change them, create a new task. Running `jobs resume receptor-a` directly selects the default modeling parameters, so if you need custom lipids, salt or termini, run the `build --from-check` above first. See [precheck and recovery](docs/USAGE.md#6-local-precheck-and-recovery).

A named precheck and the later build share one task directory. Standalone prechecks without `--name` keep their original behavior: they default to `charmm-gui-checks/<timestamp>/` and cannot be continued with `--from-check`. `check --open` opens the PNG previews.

`check` shows failure reasons, automatic repairs and items for structural review; `check --full` shows the full evidence. `--json`, `--lang` and `--foreground` can go before or after the subcommand. If the initial local preparation of a direct `build` fails, the task name is not taken; an explicitly named precheck keeps its failed directory and records so you can inspect the cause.

Common configuration and path errors name the specific file and how to recheck it locally, without echoing YAML content. The default baseline check suggested for direct-parameter errors does not stand in for your custom settings; after fixing the parameters, verify them with `build --dry-run`.

The precheck also lists the composition by model, TER, chain and segment, and flags nucleic acids, glycans and LINK connections so that they are not mistaken for protein or for ordinary removable ligands. Residue states explicitly given in the input are recorded in the preparation evidence; no pH is chosen automatically and original coordinates are unchanged. During a build, the corresponding atom types, charges and connectivity in the website's source PDB/PSF are verified before the membrane build is submitted, and the final assembly is verified again at acceptance. If a state cannot be matched uniquely to the server form or cannot be verified, the build stops and keeps the evidence; it does not fall back to submitting an ordinary residue.

### Running in the background

`build`, `build-resume` and `jobs resume` run in the background by default. Local preparation and the login check happen in the foreground first; after launch, the task name, PID, log and viewing command are shown. Closing the terminal does not affect the task, and leaving `watch` does not stop modeling.

```bash
charmm-gui-cli jobs list
charmm-gui-cli jobs watch receptor-a   # Ctrl-C only exits the viewer
charmm-gui-cli jobs status receptor-a
charmm-gui-cli --foreground build system.yaml --name receptor-b
charmm-gui-cli --foreground jobs resume receptor-b  # scripts/Slurm: wait and return the final exit code
```

`jobs status/list` separates local processes from remote records. Without an active run lock, an old `running` stage is not treated as currently running; if the website was not queried, the remote stage is labeled "last recorded". Old error records are also classified as remote failure, local failure, paused or unknown submission. JSON keeps the original fields and adds `execution_summary` and the read-only `submission_evidence`; diagnostics do not modify submission intents or resend requests.

When a background process ends, macOS attempts a system notification, and Linux desktops use `notify-send` when available. Notifications contain no account or structure content. A missing notification service, a headless server or a failed notification does not affect the task result. On a server, follow progress with `jobs watch NAME` or `tail -f NAME/run.log`; email and webhooks are not supported yet.

### Moving a task

When you move a task, keep the whole directory (including the hidden `.charmm-gui/`). If the original location is missing, the program looks up the task by identity in the current directory and its subdirectories; other locations can be linked explicitly:

```bash
charmm-gui-cli jobs relink receptor-a /new/path/receptor-a
```

New tasks store relative paths internally; old records remain readable and are not migrated automatically. Multiple copies are never chosen automatically, and linking does not resubmit a task.

### Network interruptions and submission reconciliation

Web modeling POSTs use a default read timeout of 900 seconds and log a heartbeat every 30 seconds while waiting; adjust this with `--post-timeout 1800`. The single-request GET timeout is unchanged, and short outages during modeling are retried with backoff for up to 20 minutes by default; `jobs status` shows network waits. Set `CHARMM_GUI_GET_RETRY_SECONDS=600` for 10 minutes (range 0–1800; 0 uses short retries). Standalone queries still use short retries, and POSTs with an unknown outcome are never resent automatically.

While the website is compressing an archive, it is polled at 20–30 second intervals, then with increasing backoff, honoring longer server-provided waits. The terminal and `jobs watch` show byte-level download progress; failed responses stay in `.charmm-gui/downloads/` and do not clutter the task root. Conversion speedups are still in [equivalence validation](docs/CONVERSION.md), and ordinary modeling does not disable the website's conversion.

```bash
charmm-gui-cli jobs reconcile receptor-a  # check the submission outcome with GET only
# Use only after confirming manually that the website did not receive the submission:
charmm-gui-cli jobs reconcile receptor-a --confirm-not-submitted
```

After reconciliation succeeds, run `jobs resume`. If the upload response lost the source job ID entirely, confirm it on the website first, then add `--source-jobid ID`. When the outcome cannot be determined, the intent is kept and the website link is shown; old intents are archived, not deleted.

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

The completion summary shows the task directory. Keep the whole directory: deleting the only archive or the internal evidence makes the acceptance report unverifiable. The global task index is stored separately in `~/.local/share/charmm-gui-cli/index/` (honoring `XDG_DATA_HOME`); login sessions remain in `~/.config/charmm-gui-cli/`. The index contains no account data or structure copies, and `jobs` can be queried from any directory. Old tasks are still read with their original layout and are not moved automatically.

```bash
charmm-gui-cli -h            # quick guide
charmm-gui-cli build -h      # input combinations and modeling parameters
charmm-gui-cli jobs          # tasks and result locations
charmm-gui-cli jobs status receptor-a
charmm-gui-cli jobs resume receptor-a
charmm-gui-cli jobs report receptor-a
charmm-gui-cli jobs report receptor-a --format text
charmm-gui-cli jobs report receptor-a --format html --out result.html
charmm-gui-cli build-resume  # continue the most recent task
```

The main outputs are `charmm-gui.tgz`, `model/` and `report.txt` in the task directory; the full JSON acceptance evidence is in `.charmm-gui/results/validation.json`. If GROMACS is detected, an input compilation check runs automatically. No MD is run.

The terminal and reports show requested settings and submission records separately; for example, an automatic fallback from NTER to GLYP is shown as `NTER → GLYP`. Unknown submission results or history-only records are labeled as such, and requested values are not presented as applied. `inputs/system-config.json` keeps the original requested/applied fields and adds a per-chain `parameter_summary`.

### Exporting and cleaning up

```bash
charmm-gui-cli jobs export receptor-a
charmm-gui-cli jobs export receptor-a --to ./my-model
```

For new tasks, `jobs export NAME` only updates the human-readable report and does not copy large files; only an explicit `--to` creates a separate copy of the results. An edited `report.txt` or `README.txt` is first saved as a `.user-edited` file before a new report is generated. Changes to the model and input configuration are not overwritten. For old tasks, `export` keeps its original separate-export behavior. `--to` names the directory itself, not its parent; directories of other tasks and independently exported files you have edited are not overwritten.

Exports of old tasks keep the original acceptance version in the report. They still verify the archive, inputs, parameters and compilation products, but this does not count as re-acceptance by the new version.

Tasks that fail acceptance can still deliver a diagnostic report; the report and terminal clearly show the failure and never mark it as passed. Tasks whose download and acceptance are unfinished cannot be exported. After a successful download, this run's `.download-*` and `.normalized-*` files are removed; export and download recovery also remove historical temporary copies whose bytes exactly match the verified archive. Failed or mismatched responses are kept for diagnosis, and no whole-directory cleanup is done.

For a local index entry you no longer need, `jobs forget NAME` shows the plan, and adding `--yes` after confirmation archives it; all task files are kept. Use `jobs relink NAME /path/to/NAME` to restore the registration. Indexes of running tasks or tasks with an unknown submission outcome cannot be cleaned. This command does not cancel website jobs or free the disk space used by models.

To tidy up the task directory as well, `jobs clean NAME` only previews by default; `--yes` moves the whole inactive task to `.charmm-gui-trash/<operation-id>/task/` alongside it, without copying or permanently deleting files. `jobs restore OPERATION_ID` previews the restore, and `--yes` performs it; `--to NEW_DIR --no-register` restores only the files when the original location or name is taken. Quarantine does not free disk space or cancel website jobs; active tasks, unknown submissions and members of unfinished batches are protected. For detailed limits, see [recovery](docs/RECOVERY.md).

### Batches, sweeps and multi-component systems

For batch modeling, use the [manifest example](examples/batch.yaml):

```bash
charmm-gui-cli batch batch.yaml --out runs/campaign --dry-run
charmm-gui-cli batch-resume runs/campaign --max-active 2
charmm-gui-cli batch-status runs/campaign
```

Each item is validated automatically, and the batch generates a JSON/CSV summary.

Batch manifests support the same v2 sectioned parameters as `build`; the old v1 format stays compatible. `batch --name series-a` and `sweep --name scan-a` name the container. A CLI dry-run is not registered in the global task list; it is registered only on an actual resume. On a TTY, batch/sweep/status/preview show summaries; pipes and `--json` keep machine output. After fixing a local input failure that was never submitted, use `batch-resume DIR --retry-failed-local`; items with partial directories or submission evidence are not rebuilt. See [batch workflow](docs/BATCH.md).

Local prechecks, three-view PNGs, parameter sweeps and multi-component systems:

```bash
charmm-gui-cli check --protein protein.pdb --ligand bound-ligand.sdf
charmm-gui-cli preview receptor-a
charmm-gui-cli sweep sweep.yaml --dry-run
charmm-gui-cli sweep-resume SCAN_DIR --max-active 2
charmm-gui-cli build --complex bound.pdb --components components.yaml
```

Sweeps use the [manifest example](examples/sweep.yaml) and reuse verified preprocessing; the [multi-component manifest](examples/components.yaml) is an experimental entry point. Minimization, equilibration and production simulation are never run locally.

Batches and sweeps are multi-task containers, placed by default in the current directory as `./<name>/` (or `./batch-…/` / `./sweep-…/` when unnamed), with the same single-directory layout inside each child task. Standalone `preview` output goes to `charmm-gui-previews/`. Batch scheduling runs in the foreground.

## Language and output

Chinese and English are supported; the default is English. The language is detected in the order `--lang` > `CHARMM_GUI_CLI_LANG` > `LANGUAGE` (in colon-separated order) > `LC_ALL` > `LC_MESSAGES` > `LANG`. Chinese locales map to Chinese and other languages to English; empty values, `C` and `POSIX` (including `C.UTF-8`) are skipped and detection continues.

```bash
charmm-gui-cli --lang zh login
charmm-gui-cli --lang en build -h
charmm-gui-cli --json jobs status receptor-a

# Fix the language for this terminal without changing the system locale
export CHARMM_GUI_CLI_LANG=zh  # Chinese; use en for English
# unset CHARMM_GUI_CLI_LANG   # restore detection from the system locale
```

Global options can go before or after the subcommand. In an interactive terminal, login, check, build/build-resume, status, update and jobs list/status/resume show readable summaries; redirection, pipes, commands without a registered summary and `--json` keep JSON output. JSON field names, structure and error categories are not translated. `jobs report --format text/html` selects the report format explicitly. If the server locale is C or English, add `export CHARMM_GUI_CLI_LANG=zh` to `~/.bashrc` and open a new terminal to use Chinese. Older English messages that have not been migrated are in [this list](docs/I18N-TODO.md).

## Scientific scope

This tool does not dock molecules, choose protonation states automatically or repair missing segments; ligands need a reliable chemical definition. Fixing a format is not fixing a chemical structure. Passing acceptance and GROMACS input compilation does not mean a system has been adequately minimized, equilibrated or run through production simulation. Users must review structures, force-field parameters and simulation settings, and changes to the website interface may require updates.

## Benchmark

Systems assembled by the CLI were compared with systems assembled manually through the CHARMM-GUI web interface from identical input, in seven registered pairs. Protein identity, placement and membrane environment agree within tolerance, with a Cα RMSD of 0.10–0.14 Å. System size follows the membrane input mode: the API takes a lateral margin rather than lipid counts, so the CLI systems are 3–17% larger at the same packing density. In all eight CLI systems the ligand reproduces the input bond graph and double-bond configuration, with a pose RMSD of 0.12–0.43 Å. Five builds from two accounts yield identical lipid counts and box dimensions. Interrupted tasks resumed without resubmission. Figures, tables and data are in [benchmark/README.md](benchmark/README.md).

## Documentation

Each guide under `docs/` has a Chinese version, linked at the top of the page.

| Document | Contents |
| --- | --- |
| [INSTALL](docs/INSTALL.md) | Installation, offline installation, upgrades, release builds |
| [USAGE](docs/USAGE.md) | Full user guide |
| [ADVANCED](docs/ADVANCED.md) | YAML configuration, fragments, session renewal, standalone validation |
| [BATCH](docs/BATCH.md) / [SWEEP](docs/SWEEP.md) | Batch modeling / parameter sweeps |
| [COMPONENTS](docs/COMPONENTS.md) | Multiple ligands and organic cofactors (experimental) |
| [PREVIEW](docs/PREVIEW.md) | Precheck, previews and reports |
| [RECOVERY](docs/RECOVERY.md) | Named tasks, error categories and recovery |
| [CONVERSION](docs/CONVERSION.md) | Simulation input conversion and equivalence validation |
| [TESTING](docs/TESTING.md) | Testing methods and acceptance boundaries |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Package boundaries |
| [RESEARCH](RESEARCH.md) / [CHANGELOG](CHANGELOG.md) | API research (Chinese) / version history (English) |

## Development

`commands/` holds subcommand handlers, `pipeline/` the modeling workflow, `remote/` website access, `chem/` structure normalization and chemistry checks, `store/` task, index, delivery and session management, `presentation/` terminal summaries and reports, and `locales/` bilingual text. Old top-level modules in the package remain only as compatibility import entry points. Release packages are published only on GitHub Releases; for version history, see the [CHANGELOG](CHANGELOG.md).

```bash
python -m pip install '.[chem]'
CHARMM_GUI_CLI_LANG=en python -m unittest discover -s tests -q
CHARMM_GUI_CLI_LANG=zh python -m unittest discover -s tests -q
```

## Disclaimer and responsible use

This project is intended for research and teaching. It is experimental and is not official CHARMM-GUI software. Users must review modeling results independently. They are not medical, clinical or other professional advice and come with no guarantee of fitness for any particular purpose.

Users are responsible for having lawful permission to use accounts, input data and third-party services, and for complying with applicable law, research ethics and the terms of use of services such as CHARMM-GUI. Illegal use, unauthorized access, bypassing access restrictions, harming third-party rights, interfering with service operation and other abuse are not allowed. Users are solely responsible for their inputs, operations, use of results and any consequences; the authors and maintainers do not endorse or authorize any illegal or improper use.

This software is provided "as is", without warranty of any kind, express or implied. To the maximum extent permitted by applicable law, the authors and maintainers are not liable for any loss arising from the use of, or inability to use, this software, including data loss, incorrect results, service interruption and other damages.

## License

[GPL-3.0-only](LICENSE). Copyright (c) 2026 X0bang.
