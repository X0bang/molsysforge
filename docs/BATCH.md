# Batch membrane protein–ligand modeling

**English** | [中文](BATCH.zh-CN.md)

Batch modeling reuses the single-system modeling and validation workflow. It does not dock molecules or determine pH automatically. Each protein/ligand must already have consistent bound coordinates, and ligands need explicit bond orders and charges. Default model settings are not scientific recommendations for arbitrary proteins. Example: [examples/batch.yaml](../examples/batch.yaml).

## Manifest and local precheck

```yaml
version: 2
name: membrane-series
defaults:
  ligand_hydrogens: add_missing
  preparation:
    orientation: ppm
    n_terminal: NTER
    c_terminal: CTER
  membrane:
    upper: POPC=1
    lower: POPC=1
    margin_A: 20
    water_padding_A: 22.5
  ions:
    type: KCl
    concentration_M: 0.10
jobs:
  - name: receptor-a
    protein: structures/a/protein.pdb
    ligand: structures/a/bound.sdf
  - name: receptor-b
    complex: structures/b/complex.pdb
    accept_conect_bond_orders: true
```

All relative structure paths are resolved against the manifest's directory. `defaults` apply first, and each `jobs` item overrides fields of the same name. Names must be unique: 1–64 ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit. Unknown fields, duplicate YAML keys, duplicate names, and strings posing as numbers or booleans are not accepted. A missing file or failed structural chemistry check in one item records `local_failed` but does not stop the other items from completing their local precheck.

The v2 `preparation`, `membrane`, `ions`, `ligand_hydrogens` and `input_options` match the v2 build configuration; each item only needs to override what changes, for example `ions: {concentration_M: 0.20}`. Per-chain `preparation.terminals` merge defaults with task overrides, and chains and ends that are not overridden keep the defaults. Select a ligand from a multi-record file explicitly with `input_options: {ligand_pose: 2}`. Old flat `version: 1` manifests can still be read and need no migration.

When v2 does not specify a hydrogen policy, it defaults to `preserve`, like the build YAML; set `ligand_hydrogens: add_missing` explicitly to add hydrogens. v1 keeps its original `add_missing` default.

Supported direct modeling fields: `protein`, `ligand`, `complex`, `ligand_resname`, `ligand_smiles`, `accept_conect_bond_orders`, `hydrogens`; parameters: `upper`, `lower`, `salt`, `salt_concentration`, `margin`, `water_padding`, `orientation`, `n_terminal`, `c_terminal`. Values are the same as in `build -h`; each item must provide `protein + ligand` or `complex`. Do not put passwords, tokens or cookies in the manifest.

The flat fields above belong to the v1 format; v2 uses the sectioned format shown earlier, and the two dialects are not mixed. `--name membrane-series` or the top-level YAML `name` sets the batch directory in the current directory; `--out DIR` takes precedence for the actual path. Unnamed runs generate a unique directory with a `batch-` or `sweep-` prefix from the configuration name; default batch containers are no longer created under `charmm-gui-runs/`.

```bash
# Prepare every member locally, without authentication or upload; the directory must not exist
molsysforge batch batch.yaml --out runs/batch-a --dry-run

# After login, advance the existing batch; by default at most one active job over the whole remote lifecycle
molsysforge login
molsysforge batch-resume runs/batch-a

# Limited active concurrency: at most two active systems, started at least 30 seconds apart
molsysforge batch-resume runs/batch-a --max-active 2 --submit-interval 30

# Advance one round and return; resume the same batch later
molsysforge batch-resume runs/batch-a --no-wait
```

A new batch without `--dry-run` also prepares all items locally before it starts authentication and upload. `--max-active` defaults to 1 and ranges from 1 to 3. The active count covers upload, ligand parameterization, membrane building, download and final validation; it is not the number of HTTP request threads. Actual HTTP operations run one at a time, with waits between rounds. `--submit-interval` defaults to 30 seconds, persists across resumes, and controls the interval between different systems first entering the upload workflow; it is not the interval between form POSTs or clone build requests within one system. Setting it to 0 only removes local throttling and does not mean that the service permits high-frequency requests; please follow the CHARMM-GUI service rules.

## Throughput and service use

`--max-active` raises the throughput of multiple systems; it does not shorten one system's membrane building or conversion steps. When remote resources are sufficient, several systems can overlap their waits; queueing, system size and ligand parameterization still affect the total time, which is not guaranteed to equal that of a single task.

The software limits active systems to 1–3, with a default of 1. The website refuses a fourth simultaneous project on one account, and the software does not try to go around that. Start with 1, and if necessary test 2 on a small scale where account/service rules allow, keeping the default 30-second submission interval and honoring rate limits and `Retry-After`. The [API documentation](https://www.charmm-gui.org/?doc=api) and [FAQ](https://www.charmm-gui.org/?doc=faq) consulted so far give no uniform numeric concurrency limit; for higher throughput, confirm with the operators first, and do not bypass limits with multiple accounts or retries. The FAQ also says that remote jobs have a retention period, so download promptly and save the whole local task directory.

For the investigation into speeding up conversion of a single system, evidence thresholds and current limitations, see [conversion](CONVERSION.md).

## Recovery and failures

To explicitly accept backbone breaks, v2 can set `split_chain_breaks: true` in `defaults.input_options` or an item's `input_options`; old v1 uses the flat field of the same name. Child items inherit defaults before validation, for example splitting is enabled by default and one item specifies `preparation.n_terminal: "fragment:B=GLYP"`. A child item with splitting disabled cannot keep per-fragment selectors. Completed local preparation is sealed together with the pre-split snapshot and parameters; after an interruption, only matching results are continued, and missing or changed files are not silently overwritten or redone.

Each batch saves `batch.json`, and each item has the fixed path `jobs/<name>`. Global task names additionally carry a hash prefix of the batch directory to avoid conflicts between batches. Recovery verifies the byte hash of the original manifest and the normalized configuration; after changing the manifest (including comments), you cannot resume in place, so use a new batch directory. Prepared tasks are not recreated, and recorded remote submissions follow the single-system submission protection. A process lock prevents two schedulers from advancing the same batch at once.

An authentication/session failure pauses the whole batch; log in again, then resume. An uncertain submission or unknown remote state keeps an active slot and pauses. It cannot be bypassed by repeatedly starting new batches; inspect the original task first. Confirmed local failures, parameterization failures, remote errors and final validation failures are terminal for one item, and other items continue. `complete` means the queue is finished, not that all scientific validation passed; check each item's state. An item that needs inspection keeps its slot and is tried once per run while other started items continue. Any failure returns a nonzero exit code. Names that differ only by letter case are refused.

When temporary network retries of a GET are exhausted, the active slot is kept; single-round mode returns `waiting_network`, and waiting mode continues querying in later rounds within this run's time limit. The wait specified by the server's `Retry-After` is recorded as `next_retry_unix`, and restarting/resuming does not bypass it. Uncertain POSTs are not retried as temporary GETs. `--grompp` checks that local GROMACS exists before advancing remotely.

If the process is interrupted during local preparation, recovery creates only items that have not started. An item with a complete `inputs_ready` state and all preparation files is adopted as the original task and not created again. A half-finished item records a failure to be inspected and is not overwritten, or deleted and rebuilt.

For a local preparation failure that was never submitted and left no partial directory, fix the original input files, then explicitly run `batch-resume DIR --retry-failed-local` (`sweep-resume` for sweeps). Failures are recorded in `local_attempts`; retry is refused if there are partial files, a remote ID or evidence of an unknown submission, and nothing is deleted, overwritten or resent automatically. Changing the manifest itself still needs a new batch directory.

A CLI dry-run does not write the global task index or latest-run. The plan is saved in the batch directory and its child tasks are registered only when started with `batch-resume DIR`. The terminal uses one timeline for the batch: stages and website links are deduplicated, total time accumulates across rounds, and the end time stays fixed. The batch `run.log` and child task logs are plain text without terminal refresh control characters.

Conflicts over local naming/registration locks are also saved as a temporary state; once released, the complete inputs already generated are adopted, and the lock conflict is not marked as a permanent chemical failure.

## Read-only status and summaries

```bash
molsysforge batch-status runs/batch-a
molsysforge batch-status runs/batch-a --csv batch-summary.csv
molsysforge batch-status runs/batch-a --remote-check
```

During scheduling, `summary.json` and `summary.csv` in the batch directory are updated automatically, so there is no separate report path to manage; the summary also gives each item's `named_job`, which can be used with `jobs show` / `jobs resume`. By default `batch-status` and `sweep-status` only read local files, show an English or Chinese summary on a TTY, and stay JSON for pipes or `--json`; a separate CSV can be exported, and their own reports are not updated. `--remote-check` sends only API GETs for your own recorded job IDs and does not advance steps, download or change batch state; `status: null` from the source-task API cannot be treated as failure or completion. CSV output escapes leading formula characters and contains no credentials. Each item's final archive and validation report are in its task directory, and the report includes environment and bound-pose checks. Passing validation does not replace energy minimization, equilibration and scientific review.

Batch scheduling has passed tests with local synthetic structures and a mock transport, and within one batch recovered and validated the existing archives of two real tasks, both with successful GROMACS compilation; no additional batch jobs were submitted to CHARMM-GUI. For test scope, see the [acceptance record](TESTING.md).
