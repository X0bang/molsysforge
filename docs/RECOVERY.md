# Named tasks and recovery

**English** | [中文](RECOVERY.zh-CN.md)

## Archiving local indexes you no longer need

```bash
charmm-gui-cli jobs forget receptor-a             # show the plan only; write nothing
charmm-gui-cli jobs forget receptor-a --yes       # archive the index after confirmation
charmm-gui-cli jobs relink receptor-a /path/to/receptor-a  # restore registration
```

`forget` only moves the name, history and latest records of one task to `forgotten/<operation-id>/` in each index directory, keeping original bytes, checksums and an operation record. It does not delete task directories, models, inputs, logs, submission intents, sessions or website jobs, and does not free the disk space used by models. The default and `--dry-run` are both read-only; only `--yes` acts. A running process, an unfinished modeling task, or an unknown or unreadable submission intent blocks the operation.

`jobs relink` can verify the original task identity from an unchanged index backup and restore the name registration; it also supports the new path after the whole task is moved. Nothing is overwritten if the name is taken by another task, the backup has been modified or the task identity does not match. Reports of the original task can still be viewed through an explicit path. The retained index backups are not structure copies and contain no session files.

Old unnamed tasks can have their index archived with `jobs forget /path/to/task --yes` and be added again with `jobs remember /path/to/task`; `remember` only restores the local index and does not call the modeling workflow. For named tasks, it restores registration under the same backup/identity rules and does not bypass name conflicts.

When the original location no longer exists and the directory cannot be found by identity, `jobs forget NAME --missing` explicitly shows an index-only archive plan; add `--yes` after confirming. For an old unnamed task, pass the original absolute path. This option cannot prove that a background process or website job has stopped. It only archives a registered index with a unique identity; it does not create the missing directory, cancel jobs or delete models. It is refused if the original location still exists, the index is corrupted, or the path corresponds to several historical task identities. If the retained task is found later, `jobs relink/remember` can still restore it.

## Reversible tidying of whole tasks

```bash
charmm-gui-cli jobs clean receptor-a                 # preview only; write nothing
charmm-gui-cli jobs clean receptor-a --yes           # move to a recoverable quarantine directory
charmm-gui-cli jobs restore OPERATION_ID                  # preview the restore only
charmm-gui-cli jobs restore OPERATION_ID --yes            # restore the original directory and re-register the index
charmm-gui-cli jobs restore OPERATION_ID --to ./restored-a --no-register --yes
```

By default `clean` uses `.charmm-gui-trash/<operation-id>/task/` next to the original task; `--trash-dir PARENT` selects a quarantine parent directory on the same file system. The archive, extracted model, inputs, reports, logs and internal evidence move as one directory; files are not copied and acceptance records are not rewritten. Task name/history indexes keep original-byte backups under the rules of `forget`. The global `index/clean-history/<operation-id>.json` and `restore.json` in the quarantine container keep location and identity records; the path of that `restore.json` can also be passed to `restore`.

Both commands only preview by default; only `--yes` moves anything, and `--dry-run` explicitly stays read-only. Quarantine is reversible tidying: it **does not free disk space** and has no permanent-delete option. It does not touch login sessions, cancel website jobs, or upload or resubmit models. Do not hand-edit recovery records; when moving or backing up the quarantine area, keep the records and the complete task directory.

Only single-directory tasks with a consistent UUID and relocatable path records are supported. Old layouts without an identity/path anchor can still use `jobs forget`, but ownership cannot be guessed to move them as a whole. Moving requires a same-file-system native "do not overwrite the target" operation; where it is unsupported, the command stops and does not fall back to copy-then-delete. Even an empty target directory is not overwritten. System/working directories, symbolic links, special files, nested mount points, active workers, unknown submissions, unfinished remote jobs and their active dependencies all block quarantine.

Individual members of a completed batch can be tidied. Members of a running batch/sweep cannot be moved, and an entire batch container is not a target of this command either. The batch keeps members' original paths and identities and finds the actual data through quarantine records; completed members are not rebuilt because their original location is empty. Bound preprocessing references are also located by source UUID and directory identity, and the original evidence continues to be verified.

Restore uses the original path by default and stops if the path exists or the original name belongs to another task. `--to NEW_DIR --no-register` restores only the files without overwriting another task's name; `jobs status/report` can then be run with an explicit path. A locally unregistered named preparation plan can also be re-registered under its existing identity with `jobs remember PATH`; a corrupted matching index backup is not bypassed this way.

An interruption can occur after the directory has moved but before the index is updated. First run the `jobs restore OPERATION_ID --dry-run` from the output; the program checks the location using the real directory's UUID, device and inode. After confirming, restore the original task without rebuilding. The pre-move intent and task files are also kept if the process is force-killed. If the recovery record is corrupted or the task identity does not match, stop and keep the data; do not edit records or replace models to bypass verification.

## Modeling and recovery commands

```bash
charmm-gui-cli build --name receptor-a --protein protein.pdb --ligand bound.sdf
charmm-gui-cli jobs
charmm-gui-cli jobs watch receptor-a
charmm-gui-cli jobs status receptor-a
charmm-gui-cli jobs status receptor-a --remote-check
charmm-gui-cli jobs resume receptor-a
charmm-gui-cli jobs report receptor-a
```

Task names are 1–128 ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit. One name can only point to one task; creating a new task with an existing name is refused, with a hint to resume the original task. Directory paths and the old `build-resume` still work. The name index is stored in the XDG data directory, and login sessions are stored separately; you can resume directly after changing the working directory.

## Moving a task directory

Keep the whole single-directory task, including the archive, `model/`, `inputs/` and the hidden `.charmm-gui/`; do not move the directory while a worker is running. New tasks save internal file paths relative to the task root, and status queries resolve them to the current location. Absolute paths in old single-directory records are read compatibly from their original embedded location, without rewriting original download receipts, input hashes or acceptance credentials.

When the original directory cannot be found by name, the program searches the current directory and its subdirectories by `task_id`; an old name index without a UUID must match the original name, path and registration time, and nothing is guessed from names. The search does not enter models, inputs, virtual environments, hidden directories or symbolic links. If it reaches its limit or finds several copies, you must specify the directory explicitly. Read-only queries do not modify the index.

```bash
charmm-gui-cli jobs status ./new-location/receptor-a
charmm-gui-cli jobs relink receptor-a /new/location/receptor-a
charmm-gui-cli jobs report receptor-a
charmm-gui-cli jobs export receptor-a --to ./exported
charmm-gui-cli --foreground jobs resume receptor-a
```

`relink` only changes the task index; it does not move models or resend submissions. Mismatched identities, running tasks, and copies whose original directory still exists are refused. The source of reused preprocessing is also found again by UUID, and original snapshots, submission intents and input hashes continue to be verified; any change in evidence still blocks reuse. Local recovery of a completed task uses the existing archive and model and needs no rebuild.

By default `jobs status` reads only local records and shows the stage, error category, next step and final result location. `--remote-check` only reads the latest remote state of an existing membrane job. A remote refusal shows a sanitized error summary, with the next step pointing to a local status query of the same task rather than repeating the failed remote query. `jobs report` reads the trusted final report by name; `--full` prints the complete JSON. Invalid evidence lists the missing or changed archive, inputs, model, parameters or compilation products, then suggests resuming the same task to check again.

### Separating local execution from remote stages

Read-only queries do not rewrite the retained `state`, `execution_state`, error category or historical recovery records. The added `execution_summary` provides local diagnostics: verified as passed, clear remote failure, local failure, paused, submission awaiting reconciliation, awaiting acceptance, not running locally or ready. No active process lock does not mean the remote job has stopped; without `--remote-check`, the website stage last recorded is shown. If only the word `validated` is present without valid acceptance evidence, it is not shown as passed.

If an old version recorded a `remote_failure` as a local failure, the terminal corrects the display based on the explicit error category, and the original JSON value is kept. A failed HTTP, authentication or network request does not by itself prove that the remote model failed. New errors of an active worker are kept; errors from before the current launch, and old interruption records without timestamps that conflict with an active worker, do not override the current running state. A stale lock without an end time shows "time since last launch" and is not passed off as actual run time. For tasks without a registered name, commands use the actual directory and do not treat an embedded name as a usable index.

`submission_evidence` reads a bounded set of known web/API submission records and outputs states and paths, without printing forms, credentials or response bodies. A process that is waiting for a POST and still holds the lock is shown as running. If the local process of an unconfirmed record has stopped, or the record is explicitly `submission_unknown`, a hint to reconcile first is shown. Corrupted, symbolic-link or unreadable records are conservatively shown as needing inspection, with a concrete path inspection command. This diagnostic does not execute reconcile, link tasks, retire intents or perform any POST.

Some early flat directories keep selection/parameterization intents as `submitting` even after a successful response. Only when the local records already have the same source ID, a distinct and consistent membrane ID, a preparation-complete snapshot and a later membrane state is this historical format listed separately in `historical_receipts`, and no "unknown submission" judgment is added because of it. Original fields are not rewritten. It does not apply if lineage or a snapshot is missing, or if there is any explicit `submission_unknown` or other uncertain intent, nor does it apply to modern single-directory tasks.

## Errors and handling

| Category | What to do |
| --- | --- |
| authentication | For an ordinary session, run `login`, then resume the original task; sessions explicitly configured with `login --remember` or `CHARMM_GUI_PASSWORD_COMMAND` can renew automatically as a pair, without resending modeling POSTs |
| access_denied | Confirm that the logged-in account owns the task, switch to the correct account and resume |
| transient_network / transient_http | GETs during modeling wait with backoff for up to 20 minutes by default; standalone queries try at most three times and record a recoverable error when exhausted |
| transport_error | Non-transient errors such as TLS/proxy problems enter `paused_network`; fix them and explicitly resume the same batch. Certificate verification is not disabled and there is no automatic retry loop |
| rate_limited | Honor the server's Retry-After; modeling GETs wait in segments within the wait window, and beyond it control returns to the scheduler, with the batch saving the earliest retry time |
| archive_preparing | The website is compressing the archive on demand; wait until the recorded retry time and resume the original task. Only the download is retried, without rebuilding |
| component_classification | The website recognized a non-covalent component as an engineered protein residue; keep the original source task, check TER and classification, and do not fabricate fields or re-upload the old intent |
| wait_timeout | The remote job still exists; resume the original task later |
| interrupted | The task, stage and error history are kept; resume the same task |
| remote_failure | A confirmed server-side failure; check the specific stage and server products |
| submission_unknown | A write request has an uncertain result; reconcile the existing task first, with no automatic resend |
| archive_provenance | The archive does not match the task ID/download receipt/recorded hash; keep the file and inspect it, without overwriting the receipt or rebuilding automatically |

Automatic retries apply only to read-only GETs. Upload and modeling POSTs always keep submission intents; a network failure, authentication response or Ctrl-C cannot prove that the server created no task. An authentication problem may also come with `submission_unknown`, in which case the original task must still be reconciled after logging in.

`CHARMM_GUI_GET_RETRY_SECONDS` sets the wait window of modeling GETs (0–1800 seconds, default 1200; 0 uses the original short retries). The single-read timeout is unchanged, and TLS certificate errors and 401/403 do not enter long retries. Each wait is at most 30 seconds, `run.log` records the waiting stage and heartbeats, and `jobs status` shows the waiting time; when the network recovers, the waiting marker is cleared and the original step continues.

Notes added to `report.txt` or `README.txt` are not acceptance evidence; on regeneration they are first saved as `.user-edited` (repeated notes use numbered backups). If the only `model/` is missing, recovery extracts the original archive again and validates it; modified models or input configurations are not overwritten.

The website may report `done` before the archive has been generated; the first download triggers compression and the state becomes `compressing`. The program shows this as `archive_preparing` and keeps the original response and task ID. It first queries at 20–30 second intervals, then backs off gradually to 120 seconds, honoring a longer Retry-After or recorded waiting time. `--wait` waits within the time limit; a single-round run prompts you to resume later. During compression, batch tasks still occupy an active slot and no replacement task is created. Other unknown text, HTML or corrupted archives are still rejected.

If an uncertain Quick Bilayer submission actually created a job, link its **new membrane** job ID:

```bash
charmm-gui-cli jobs attach receptor-a --jobid YOUR_EXISTING_BUILD_ID
charmm-gui-cli jobs resume receptor-a
```

Before linking, the ID is verified read-only to be accessible, and using the preprocessing source ID as the membrane ID is refused. This recovers only a Quick Bilayer submission. Unknown results of the initial upload, selection or parameterization forms still require inspecting the retained response and intent, and this command cannot be used to skip preprocessing arbitrarily.

Web preparation intents are reconciled with GET only by `charmm-gui-cli jobs reconcile receptor-a`. Once it confirms that a later step has been entered, it saves a snapshot; then run `jobs resume`. If the original step is still there, add `--confirm-not-submitted` only after manually confirming that it really was not submitted; the record is archived and kept, and no POST is sent automatically. If the upload response lost the ID, add `--source-jobid ID` to explicitly link a manually checked task; an ID that differs from one already recorded is refused. When the outcome cannot be determined, check through the displayed website link; the intent stays unchanged.

Since 0.6.0, recovery runs in the background by default; for a synchronous exit code, run `charmm-gui-cli --foreground jobs resume receptor-a`. Stale locks are reused on restart, an active operating-system lock prevents duplicate launches, and lock files and logs are kept.

## Offline acceptance and evidence

With a complete archive, local recovery and validation need no usable session. If the process is interrupted after the download completes but before the parent task's state is synchronized, the program completes the synchronization from the existing membrane record and archive, then checks the products.

Acceptance covers coordinate/topology consistency, ligand graphs and relative poses, salt type and concentration, per-leaflet lipid composition, CGenFF penalties and the CHARMM completion log. Short-minimization warnings and parameter scores are presented as review items, and `review_required` is recorded separately from the pass status of checks; no local MD is run.

Each archive keeps an immutable `download-receipt.json` that binds the membrane ID, SHA256 and the official `charmm-gui-ID` root directory. The lineage of the preprocessing source, the full workflow and the bilayer must agree. A changed hash of a downloaded archive must not be silently recomputed and overwritten, and an archive from another task cannot be substituted. For an old download, receipt migration is allowed only if the originally recorded hash and the task root agree; a local file without these two pieces of evidence cannot be automatically marked as the task's final model.

The cache binds the task lineage, download receipt, archive, inputs, configuration, tool version, GROMACS executable identity, and compilation log/TPR contents. Changed evidence or missing products trigger re-validation; mismatched ownership stops explicitly, and batch status uses the same rules. Recovery events, old reports, failed downloads and old installations are all kept.
