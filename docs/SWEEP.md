# Parameter sweeps and preprocessing reuse

**English** | [中文](SWEEP.zh-CN.md)

A parameter sweep generates several membrane compositions, salt concentrations and box sizes for the same bound structure. It reuses PDB Reader/CGenFF preprocessing that has been proven complete; each system still creates an independent membrane job with `clone_job=true`, has its own archive and validation result, and does not modify the original source task.

## Manifest

```yaml
version: 1
inputs:
  protein: structures/protein.pdb
  ligand: structures/bound.sdf
  hydrogens: add_missing
  orientation: ppm
defaults:
  upper: POPC=1
  lower: POPC=1
  salt: KCl
  water_padding: 22.5
axes:
  salt_concentration: [0.10, 0.15]
  margin: [20, 25]
```

This manifest generates 4 conditions named `scan-0001` to `scan-0004`. Axis names are sorted, then a Cartesian product is expanded in the order of values in the manifest, so repeated runs expand stably. Relative paths are based on the manifest's directory. At most 256 conditions are allowed at once; duplicate axis values, unknown fields, empty axes and illegal values are rejected.

Only `upper`, `lower`, `salt`, `salt_concentration`, `margin` and `water_padding` may vary as axes. Protein, ligand, atomic coordinates, bond orders/charges, hydrogen policy, ligand residue name, N/C termini and orientation all belong to the fixed preprocessing identity and cannot be sweep axes. `inputs` supports the direct structure input fields of a single system, as well as `complex` and reliable chemical definition options; `defaults` accepts only the membrane/salt/size fields above. The example settings are not scientific recommendations. This feature does not dock or predict pH.

The current sweep/reuse interface supports only a single ligand chemical definition. Multi-component systems or multiple chemical groups still use the independent build workflow, and the whole preprocessing cannot be reused with only the first ligand's fingerprint. When multi-component metadata is detected, reuse is explicitly refused and other groups are not ignored.

To explicitly accept backbone separation, write `split_chain_breaks: true` in `inputs`; per-fragment patches can be written as `n_terminal: "fragment:B=GLYP"` or a terminals mapping, with chain names checked first using `check --split-chain-breaks`. The splitting policy, actual fragment plan, pre-split files and terminal requests are all fixed inputs, not sweep axes; reuse must also bind the same-source PDB/PSF/RTF and submission evidence. When it is not enabled, chain breaks are still rejected.

## CLI workflow

```bash
# Expand and prepare all inputs without credentials or remote requests
charmm-gui-cli sweep sweep.yaml --out runs/scan-a --dry-run

# After login, advance the original sweep; scheduling limits follow batch
charmm-gui-cli login
charmm-gui-cli sweep-resume runs/scan-a --max-active 2 --submit-interval 30

# Underlying batch and per-item results
charmm-gui-cli sweep-status runs/scan-a
```

The sweep directory keeps `sweep.json`, `expanded-batch.json` and `batch/`. By default all local prechecks complete first; for each preprocessing identity, one source task that has not failed is selected, and other items wait for it to finish preprocessing before binding its source ID. Limits cover the whole remote lifecycle; binding a shared source ID does not itself mean that the child system has been submitted. A child item that has started uploading or already has a submission intent is never rebound.

`--name salt-series` creates a named sweep directory in the current directory; `--out DIR` overrides the path. Without a name, the directory prefix is `sweep-<config-name>-`, not `batch-`. A CLI dry-run only saves a local plan and does not register in the global task list; registration happens only on an actual resume. On a TTY, sweep/status outputs are bilingual summaries, while `--json` and pipes keep machine output. After fixing a local input failure that was never submitted and left no partial directory, you can explicitly run `sweep-resume DIR --retry-failed-local`; remote or unknown submissions are outside this retry scope.

In-place recovery is refused after the manifest or the saved expansion changes. Recovery does not overwrite, delete or rebuild existing tasks, and failure and interruption records are kept. When a server task is invalid or access is refused, it does not automatically fall back to uploading again, to avoid implicitly creating additional tasks.

## Evidence thresholds for reuse

Before the first upload, `preparation-seal.json` is saved with content SHA-256 hashes of the actual protein, ligand and complex files, fingerprints of the ligand's atom/bond-order/formal-charge graph, and explicit hydrogen, terminus, orientation and other settings. Fingerprints do not include the output directory or the input-manifest that contains absolute paths, so the same structure in different subdirectories can match.

The source task must satisfy all of the following: the upload credential record corresponds to the current source ID and fixed input paths; the chain-selection and ligand-parameterization POST records fully agree with the original pages and configuration and have responses; the completion page contains PDB, PSF and ligand RTF/PRM links for the same task and has clearly entered step 2 of membrane building. A job ID, the API's `status: null`, or general "complete" text alone is not enough.

Child tasks save the source certificate and identity fingerprint; source evidence and child contents are verified again before each first clone. The source task completing its membrane build later does not invalidate the certificate, but modifying structures, preprocessing settings, saved POSTs or the completion page blocks reuse.

Old tasks without evidence sealed before upload cannot be signed afterwards or declared reusable from current files alone. The optional `source_run: /path/to/original-run` accepts only a local source directory with complete evidence, not a bare job ID. Existing real modeling tasks without a seal can still be viewed, downloaded and validated normally; they just cannot be used in this strict reuse workflow.

Ordinary batch manifests can also explicitly set the top-level `reuse_preparation: true`; it is off by default. When enabled, items are grouped by preprocessing identity and each group selects its source independently; different proteins/ligands are not mixed.

## Module integration contract

`expand(path)` returns a stable batch manifest offline; `prepare(path, directory)` prepares and seals all members locally; `read(directory)` verifies the original manifest and expanded files, then resumes.

`seal_preparation(run)` must be called before the first upload while holding that run's lock; an existing seal is only verified and not re-signed. `certify_source(run)` verifies a source task read-only; `bind_source(child, source)` binds only an unsubmitted `inputs_ready` child task and writes `full-run.json.reused_preparation`, `source_job_id` and `state=prepared_reused`, without fabricating any upload HTML.

When the full modeling workflow encounters `reused_preparation`, it should call `reuse_api_config(child, manifest)` before any web operation, then reuse the existing intent/clone protection of `workflow.start`. If `bilayer/run.json` already exists, continue the original task; do not clone again. A failed binding must raise an error and cannot fall back to web upload. `validate_reuse(child, manifest)` returns the verified original source ID and supports integration tests.

Each batch scheduling round calls `bind_ready_sources(batch_directory, manifest)` before counting active items, and skips the `reuse_waiting` items it marks. A child task bound to a shared source but without its own bilayer submission record does not occupy a remote active slot; it occupies a slot only once cloning actually starts.

Evidence judgments and scheduling for this feature have tests with offline synthetic structures and simulated server records. A real single-ligand sweep over two salt concentrations has been completed: one web preprocessing source, two independent API clones, with 0.10 / 0.15 M KCl both passing final coordinate, pose, leaflet, ion, log and GROMACS compilation acceptance. Waiting for archive preparation and recovery across processes used the original tasks without repeated uploads; for specific results and scientific review items, see the [test record](TESTING.md). Passing does not mean equilibrated or suitable for production simulation.
