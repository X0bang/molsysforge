# Advanced configuration, authentication and recovery

**English** | [中文](ADVANCED.zh-CN.md)

Ordinary use only needs `login` and `build --protein ... --ligand ...`; see the [README](../README.md). This page is for users who need to keep YAML, an official token or an existing job ID.

## Requested settings and submission records

Modeling parameters are shown in the terminal, in `jobs report NAME --format text` (or `--format html --out report.html`) and in `report.txt` in the root directory. Lipid ratios show the share of each component; terminal settings show requested and recorded values per chain, with automatic adjustments shown as `NTER → GLYP`. The interface separately labels submissions with a response, unknown results, local-only records, adjustment-only records and missing/conflicting records; these labels do not trigger resubmission. Membrane parameters come from the saved API request plan, with the identities of the source task and the membrane task verified; actual counts in the coordinates remain in the system statistics section of the report.

The machine interface keeps the original requested/applied and raw form fields unchanged. The added `inputs/system-config.json.parameter_summary` (schema_version 1) uses stable English keys and status values such as `requested`, `submission.preparation.chains` and `submission.membrane`, which do not change with the display language. If a historical child task has only copied terminal values left and no accessible receipt, it shows "recorded terminal settings" and does not pass them off as a verified server response; this does not change its model acceptance result.

## PDBQT chemical definitions and bound poses

You can directly use ligand PDBQT files in which [Meeko](https://meeko.readthedocs.io/en/develop/export_usage.html) kept `REMARK SMILES`, `REMARK SMILES IDX` and `REMARK H PARENT` for existing hydrogens:

```bash
molsysforge check --protein protein.pdb --ligand docked.pdbqt --ligand-pose 2
molsysforge build --protein protein.pdb --ligand docked.pdbqt --ligand-pose 2 --name receptor-a
```

With only one pose, `--ligand-pose` is unnecessary; with several MODELs you must choose explicitly, and scores are only displayed. Coordinates of the original file, existing hydrogens and heavy atoms are not changed. Missing hydrogens temporarily recovered during conversion are not written directly to the result; `--hydrogens preserve/add_missing` finally decides whether hydrogens are added according to the defined valence. Charges and chirality/E/Z come from the SMILES and are not inferred from partial charges, distances or docking scores. Explicit declarations are stored in intermediate files through an SDF chemical definition with atom indices, and are verified when reread and when hydrogens are added.

PDBQT files without Meeko metadata can use an atom-mapped SMILES: map numbers correspond to PDBQT ATOM/HETATM serials and must cover every atom that has coordinates (including existing hydrogens). For example, methanol with only the two heavy atoms serial 1 and 2 uses `'[CH3:1][OH:2]'`; if serial 3 is the hydroxyl hydrogen, use `'[CH3:1][O:2][H:3]'`. These only illustrate the format; you must provide your own ligand's chemical definition. An ordinary unmapped SMILES can be used only if the file has complete CONECT records, the heavy-atom graph correspondence is unique, and the parents of existing hydrogens are explicit; symmetric mappings are not chosen arbitrarily.

Conversion is refused if the coordinates of an explicit stereocenter are mirrored, if E/Z contradicts the declaration, or if the remaining geometry after removing nonpolar hydrogens is nearly planar and cannot be verified reliably. Chirality errors name the original PDBQT serial. Check the original structure and chemical definition; do not just change labels to pass the check.

Atom map numbers in the internal SDF are used only for correspondence and are not chemical priorities. [RDKit's legacy stereo perception takes map numbers into account](https://github.com/rdkit/rdkit/issues/1368), so this program verifies R/S and E/Z on a copy without maps and then maps back to the actual atoms by the original numbers; the original graph, coordinates and mapping are unchanged. Real stereo inversions and pseudo-stereo declarations produced only by numbering are still rejected. If existing hydrogens with coordinates are essential for verification, export a PDBQT that keeps them from a trusted source, or use a reliable bound-pose SDF directly; checks are not relaxed by fabricating coordinates or deleting stereo declarations.

Version 2 YAML can use `ligand: docked.pdbqt` and `ligand_smiles: 'your actual mapped SMILES'`, with the pose still selected in `input_options: {ligand_pose: 2}`; batch/sweep use the same rules. Multi-component ligands, flexible receptors, metals/pseudo-atoms, wrong mappings and incompatible explicit stereo declarations are rejected. If the chemical definition does not match the coordinates, it is not converted to another microstate to continue.

The standard installer installs the chemistry dependencies (including Meeko 0.8, gemmi and scipy). If a minimal manual installation lacks a dependency, the installation command for the program's current Python environment is shown. Conversion evidence records backend versions, partial charges, atom serial/name mappings, hashes of the original file/selected pose, and coordinate rounding.

## Building with a YAML configuration file

Write structure paths, membrane composition, salt concentration and other parameters in `system.yaml`, and pass it to `build` after each change. There is no need to write tokens, job IDs or intermediate files by hand; use `version: 2` when starting from a local protein and ligand.

### 1. Get the template and prepare inputs

Put the protein PDB and the bound-pose ligand SDF in your own new project directory. If you start from the latest repository source, copy the [default template](../examples/default-build.yaml) to the project directory as `system.yaml`.

The original 0.5.2 release source package does not contain this later template; users who only installed the program or use that source package can download it separately. Run the following command in your own project directory, and first make sure there is no configuration with the same name, to avoid overwriting it:

```bash
curl -fL https://raw.githubusercontent.com/X0bang/molsysforge/main/examples/default-build.yaml \
  -o system.yaml
```

Recommended layout:

```text
my-model/
├── system.yaml
├── protein.pdb
└── bound-ligand.sdf
```

Both structures must already share the same bound-pose coordinate frame. The ligand needs trusted bond orders and formal charges; SDF V2000, or V3000 or mol2 whose chemical definition can be preserved, may be used. For multi-record files, select the second record explicitly in the configuration with `input_options: {ligand_pose: 2}`; numbering starts at 1, and nothing is selected by score automatically. mol2 partial charges cannot replace formal charges, so review the conversion report. A configuration file cannot replace docking or a chemical definition. The program does not look for a default configuration; the file must be passed explicitly.

### 2. Edit system.yaml

The default template has pure POPC in both leaflets and 0.15 M KCl. Below is a complete example changed to **POPC:POPE = 7:3 in the upper leaflet, pure POPC in the lower leaflet and 0.10 M KCl**:

```yaml
version: 2
protein: protein.pdb
ligand: bound-ligand.sdf
ligand_resname: LIG
ligand_hydrogens: add_missing
preparation:
  n_terminal: NTER
  c_terminal: CTER
  orientation: ppm
membrane:
  upper: "POPC:POPE=7:3"
  lower: "POPC=1"
  margin_A: 20
  water_padding_A: 22.5
ions:
  type: KCl
  concentration_M: 0.10
```

Input selection options can be added to the same version 2 configuration; the corresponding direct CLI parameters cannot be mixed with a configuration file:

```yaml
input_options:
  altloc: highest       # or A/B; must be a complete conformation
  drop_hetero: [ZN]     # only when explicitly not kept, one residue name at a time
  drop_additives: false
  keep_mse: false       # default MSE→MET; true needs a dedicated parameter workflow
  model: 1             # only to select from a multi-model file, starting from 1
```

In batch v2, put these options in `defaults.input_options` or in a member's `input_options`; old v1 can put them directly in defaults/members. Sweep uses `inputs`. Crystal waters are removed by default and original files are unchanged; actual inputs and repair records are in the task's `inputs/`. When the precheck meets metals or cofactors, `retained-components/components.yaml` in the check directory marks the chemical definitions to complete; it is not a parameter file that can be run directly. Metal coordination and modified-residue patches still need a dedicated workflow, and merely changing the draft's `trusted` to `true` is not enough.

### Explicitly separating backbone breaks

Backbone breaks with a C–N distance above 2.0 Å between adjacent residues are rejected by default, even when residue numbers are consecutive. If you really want to treat these positions as separate fragments, select the experimental entry point explicitly:

```bash
molsysforge check --protein protein.pdb --ligand bound-ligand.sdf --split-chain-breaks
molsysforge build --protein protein.pdb --ligand bound-ligand.sdf --split-chain-breaks --name fragments-a
```

In YAML it is written as follows; do not pass both a direct input switch and a build configuration file:

```yaml
input_options:
  split_chain_breaks: true
preparation:
  n_terminal: NTER
  c_terminal: CTER
  terminals:
    A: {n_terminal: ACE}             # outermost N-terminus of original chain A
    "fragment:B": {c_terminal: CT2} # C-terminus of generated fragment B; run check first to see chain names
```

An original-chain/segment selector sets only the outer N/C ends of that chain's first and last fragments. New ends inherit the global settings, and `fragment:CHAIN` can override each end. Generated chain IDs depend on the chains already used by protein/components and are not guaranteed to be B. If there are no actual fragments, the selector is not unique, or GLYP/PROP does not match the first residue, the build is rejected locally. `--no-split-chain-breaks` explicitly keeps the default rejection.

The program does not fill in missing structure, connect ends that are far apart or generate chemical patches locally. `inputs/fragment-source.pdb` keeps the pre-split complex with the final numbering, and `complex.pdb` is what is actually uploaded; atom identities, coordinates, retained explicit connections and state mappings take part in sealing. Unknown residues, metals, LINK covalent bonds/coordination and conflicting explicit peptide bonds are not let through. Splitting changes end chemistry, so researchers must review the termini and the plausibility of the structure.

Before the membrane is built, the successfully submitted terminal fields and the actual PDB/PSF/protein RTF of the same source task are verified; after download, the source and final assembly are verified again. The report separately records original-chain requests, per-fragment submissions and actual verification. ILE `CD1→CD` is mapped only if the corresponding CHARMM template, atom type/charge/mass and complete connectivity all match. Replacement of the terminal oxygen explicitly requested by CT2/CT3 is also recorded separately; arbitrary missing heavy atoms are not treated as acceptable repairs.

Batches/sweeps use the same switch and identity: batch v2 uses `defaults.input_options.split_chain_breaks: true`, and old v1 and sweep inputs use `split_chain_breaks: true`. When local preparation completes, a hidden `local-input-seal.json` is saved; after an interruption, only complete results whose inputs, snapshots and parameters all match are continued, without re-preparing or rebuilding the seal afterwards. Changed or corrupted caches are kept as is, with a prompt to recheck the original inputs; use a new task directory if re-preparation is needed. `--retry-failed-local` is still only for local failures that left no partial task directory and does not overwrite these caches automatically. The source topology of a new real three-fragment case has passed verification, while final acceptance of the remote fragment system is still in progress; passing the source stage is not called a complete modeling pass.

If the protein PDB already contains a ligand and a separate SDF/mol2 is also supplied, the program checks whether heavy atoms correspond one to one in the original coordinate frame (RMSD < 0.5 Å, no fitting). This is only a possible duplicate of the bound pose; it does not prove that chemical identity, bond orders or charges agree, and nothing is deleted automatically. Once you have confirmed that you want the separate ligand definition, you can explicitly use `--drop-hetero LIG`. If a residue with the same name has other binding sites that do not match, the hint explains the scope of the bulk removal and no longer suggests removal by name directly. Comparison has a computational limit; on reaching it, the original component rejection is kept and undetermined components are not treated as safe.

Misaligned-column PDBs report the original line number and field instead of a false duplicate atom serial. Fixed columns follow the [wwPDB coordinate format](https://www.wwpdb.org/documentation/file-format-content/format33/sect9.html); CHARMM four-character residue names and the supported missing-column repairs still work. Insertion codes are kept independently, and unused numbers do not imply a missing sequence. With an explicit `--model N`, only the selected model needs to be parseable; failures in the raw inventory of unselected models are written to `check.json` and do not block a valid model.

[Hybrid-36 numbering](https://cci.lbl.gov/hybrid_36/) and mmCIF are not currently read; anything beyond traditional PDB column widths is explicitly rejected and not truncated to another number. Use a structure editor to split or explicitly renumber, keeping coordinates, number correspondence and LINK/SSBOND/CONECT information, then run the actual `check` command given in the hint.

`check` lists the residue composition and the first and last numbers in the coordinates by model, TER block, chain ID and segid; first and last numbers do not mean the sequence is continuous or complete. The JSON `protein_inventory.structure_inventory` keeps all entries, and the terminal shows at most 20. The same inventory is stored in the `input-manifest.json` of the inputs actually prepared; `build --dry-run` also shows the chain composition. The program does not automatically delete fusion domains, antibody or nanobody chains, and does not guess identity from chain length. Molecule/fragment names in [COMPND](https://www.wwpdb.org/documentation/file-format-content/format33/sect2.html#COMPND) are displayed only as the input file's self-description, without sequence identification.

Common nucleic-acid residues mixed into the input are explicitly rejected; they are not uploaded as amino acids and peptide gaps are not computed for them. Sugars are only hinted as candidates from a local residue-name table, which is not a complete chemical component dictionary; for example, the name [NAG](https://files.rcsb.org/ligands/view/NAG.cif) alone does not prove glycosylation was modeled correctly. If [LINK](https://www.wwpdb.org/documentation/file-format-content/format33/sect6.html#LINK) records exist, their endpoints are listed; glycosylation, covalent connections across components and coordination need a dedicated topology workflow. Merely deleting sugars or LINK records does not prove that the remaining system is suitable for non-covalent modeling.

When a single-ligand input contains several ligands of the same name, the identities of the first 10 binding sites are listed; instances separated by TER are not merged. If the component configuration cannot distinguish instances with the same identity in several TER blocks, it is also rejected; set unique identifiers and keep the number correspondence. Remote acceptance still does not support several copies of a ligand with the same name; choose the target complex explicitly rather than taking the first one. The precheck summary shows the formal charge of each defined ligand and prompts you to check the expected protonation state. `add_missing` keeps the defined charge and only adds hydrogens by valence; it does not choose a pH or infer the charge of the protein/whole system.

Local protein-state handling records the states declared in the input and does not predict pH. The [official FAQ](https://www.charmm-gui.org/?doc=faq) requires Amber's HID/HIE/HIP to use the CHARMM names HSD/HSE/HSP. In the [protein topology](https://www.charmm-gui.org/?doc=open_toppar&filename=top_all36_prot.rtf), ASPP, GLUP and LSN are patches, not independent residue templates. The uploaded base residues of ASH/GLH/LYN are therefore written as ASP/GLU/LYS, and the target patch is recorded separately in `input_normalization.protein_state_intent`. Original files and coordinates are unchanged; if explicit hydrogens of LYN need renaming, each is recorded and none is silently added or removed. Explicit hydrogens that conflict with the declared state are rejected.

CYX records a DISU candidate only if the SG–SG distance is 1.8–2.3 Å and the pairing is unique; ordinary CYS is not changed into a disulfide merely because it is close. Missing SG, element mismatches, multiple pairings or conflicts with SSBOND are rejected. State requests take part in the preprocessing-reuse identity, to avoid mixing ASP and ASH that have the same coordinates.

The build checks chains, residue numbers and available patches against the saved PDB Reader form and a literal JSON catalog; it does not execute web JavaScript or guess renumbering relationships. Preselected protonation/disulfide rows that can be verified are kept; conflicts or dynamic defaults that cannot be determined are rejected. Repeated fields actually submitted are recorded item by item in the intent. HSD/HSE/HSP, ASPP, GLUP, LSN, CYM and explicit DISU must all pass checks of the actual atom types, charges and hydrogen connections of the corresponding state; looking only at residue names or total charge is not enough, because terminal patches may change the residue's total charge.

Before the membrane build is submitted, only GET is used to obtain and verify `step1_pdbreader.pdb/.psf` of the same source task, binding the input seal, pages, POST receipts and actual file hashes to `.charmm-gui/preparation/protein-state-proof.json`. Interrupted GETs can continue, and completed POSTs are not resent; historical uploads without a seal cannot be proven afterwards. After download, the source structure in the archive and `step5_assembly.pdb/.psf` must also be checked. Preprocessing reuse must include the evidence; after a child task completes acceptance it keeps its own state verification and does not depend on the source task staying mounted. This remote path is wired into the build workflow and covered by local/mock HTTP regressions, but real acceptance of a new website task is still pending; if verification is impossible, the build stops and a request record is not treated as an applied state.

| Field | How to set it |
| --- | --- |
| `protein` / `ligand` | Your own file paths; relative paths are based on the YAML file's directory, and absolute paths also work |
| `ligand_resname` | Residue name after ligand preparation; 1–3 uppercase letters/digits starting with a letter, such as `LIG` |
| `ligand_hydrogens` | `add_missing` adds hydrogens according to the existing chemical definition; `preserve` does not add hydrogens; neither predicts pH |
| `preparation.n_terminal` / `c_terminal` | N-/C-terminal patches; review them against the actual protein construct |
| `preparation.orientation` | `ppm` handles membrane orientation; `prepared` requires the input to have the correct orientation already |
| `membrane.upper` / `lower` | Upper/lower leaflet of the model; write mixed membranes as `"POPC:POPE=7:3"` with ASCII colons and positive ratios |
| `membrane.margin_A` / `water_padding_A` | Lateral margin and water layer margin along Z, in Å |
| `ions.type` / `concentration_M` | For example `KCl`, `NaCl`; concentration in mol/L |

Indent with spaces, not tabs. Lipid ratios are relative molecule ratios, not total molecule numbers; final integer counts may be rounded. Upper/lower leaflets do not automatically equal the biological outer/inner leaflet, so check the protein's orientation. Model defaults are not scientific recommendations. Do not put emails, passwords, tokens or cookies in YAML.

### 3. Prepare and check locally, then continue modeling

```bash
# Local preparation and checks only; no login or upload
molsysforge --lang en build system.yaml --name receptor-a --dry-run

# After the previous step succeeds, log in and continue the same task
molsysforge login
molsysforge --lang en jobs resume receptor-a
```

`--dry-run` creates and saves a task; it does not merely show the parameters. Resuming uses the task's saved configuration and does not reread an original YAML that was changed later. To test another set of parameters, edit the configuration first, then create a task with a new name (for example `receptor-b`); do not delete or hand-edit intermediate files, and do not force new parameters onto a submitted task.

If you do not need a separate check, log in and run directly:

```bash
molsysforge login
molsysforge --lang en build system.yaml --name receptor-a
```

Choose one of these two ways to start. Once `receptor-a` has been created, use resume. By default a background process waits, downloads and validates, and the terminal returns launch information immediately; `jobs watch receptor-a` follows the log. Scripts or Slurm use `molsysforge --foreground build ...` to wait for the final exit code. The retained compatibility options `--wait/--no-wait` no longer appear in the common help: `--no-wait` advances only one round, must be resumed afterwards and cannot replace background running. Queue scheduling for `batch/sweep` still runs in the foreground; after Ctrl-C, continue with the corresponding `batch-resume/sweep-resume`.

### 4. View progress and results, and recover from interruptions

```bash
molsysforge jobs status receptor-a
molsysforge jobs watch receptor-a
molsysforge jobs resume receptor-a
molsysforge jobs report receptor-a --format text
molsysforge jobs report receptor-a --format html --out receptor-a.html
```

The HTML output file must not exist yet. After a network interruption or Ctrl-C, resume the original task rather than building again. If the submission outcome is reported as unknown, check the remote task first instead of blindly resending. Only `validated` means automatic acceptance is complete; "Done" on the website does not mean downloaded, validated, equilibrated or suitable for production simulation.

### 5. Supported scope and common issues

The output directory can be omitted and is then assigned automatically; you can also use `--out` to name a task directory that does not exist yet. Run options such as `--name`, `--out`, `--no-wait`, `--grompp` and `--no-grompp` go on the command line, not in YAML fields. The global options `--lang`, `--json` and `--foreground` can go before or after the subcommand.

Do not mix YAML with direct structure/modeling parameters such as `--protein`, `--ligand`, `--upper`, `--lower` and `--salt`; this is an error. To adjust parameters, edit the YAML; unsupported fields, duplicate fields, missing files and illegal values also raise errors.

The current `version: 2` YAML supports the separate protein PDB plus ligand entry point and does not support moving every CLI option into the configuration; complex selection, SMILES for anything but a `.pdbqt` ligand (`ligand_smiles`), `--components` multi-component systems and the like need the corresponding direct entry point/component manifest. For batches or parameter sweeps, use the [batch manifest](BATCH.md) and the [sweep manifest](SWEEP.md). To build the membrane through the website Membrane Builder instead of the Quick Bilayer API (lipid counts, ion placement, force field, HMR and other step-6 options), set `builder: web`; see [Website Membrane Builder](WEB-BUILDER.md) (experimental).

Version 1 `plan/run/resume` is only for source tasks that have completed PDB Reader/CGenFF; it cannot upload local structures and should not be confused with version 2 `build/build-resume`. Version 1's `ligand_parameters_ready` is a user statement, not evidence that remote preparation succeeded.

## Official tokens and custom login locations

### Session renewal for long jobs

By default `login` saves only the token and cookie, not the password. If background tasks, batches or sweeps should continue automatically after expiry, first explicitly enable one of these methods:

```bash
molsysforge login --remember
```

The password is stored in the system credential store. Built-in system backends such as the macOS Keychain and Linux Secret Service/KWallet are accepted, with no fallback to plaintext or self-encrypted files. The credential store must be available and unlocked. The full installer includes the `auth` dependency; when installing from source with pip only, run `python -m pip install '.[auth]'`. For backends and interfaces, see the [official keyring documentation](https://keyring.readthedocs.io/en/latest/).

When there is no graphical interface or the system credential store is unavailable, you can use a command from your own trusted secret manager:

```bash
export MOLSYSFORGE_PASSWORD_COMMAND='/absolute/path/to/password-helper'
molsysforge login --email your-email@example.org
```

The command should print only a single-line UTF-8 password to stdout and exit with code 0; at most 4096 bytes, with a 30-second timeout. It does not go through an implicit shell, gets no interactive stdin, and the command, stdout and stderr are not recorded; do not hard-code the password in the command arguments. If you need a pipeline, implement it in a helper script you control. The environment variable must be kept in the actual environment of the worker/Slurm job; the helper command itself is trusted and maintained by the user.

You must complete one `login` first to establish the account record; setting only the password command does not guess the account from an old token. The environment variable `MOLSYSFORGE_TOKEN` still takes precedence over the default file and is not renewed automatically; a custom token file uses only the cookie and credential store bound to its account record. Paired files are saved only after both the API and website confirm the login. The original session format and 0600 mode are unchanged, and the added account record contains no password or command. If the cookie, account or files are changed externally, automatic use stops and a new login is required.

Renewal happens during prechecks known not to have been submitted, or during read-only requests. A modeling POST that has been sent and fails still keeps an uncertain submission record and is not resent automatically. Several processes share one renewal through a session lock; failures have a short cooldown. `jobs reconcile` does not log in automatically and still only performs remote GETs; if expired, run `login` separately first. The old `web-login` cannot overwrite a paired session; use the full `login`, or specify a separate cookie file explicitly.

```bash
molsysforge doctor
molsysforge logout
molsysforge --token-file /path/to/account.token logout
```

`doctor` only reads the local JWT lifetime and does not access the credential store or the server; with less than two hours left, a reminder is shown when modeling starts. `logout` clears only the selected token, cookie, account record and the corresponding remembered password. Lock files and non-secret failure-cooldown records may remain; models/logs/task indexes are untouched, and server-side tokens are not revoked. If deletion from the system credential store fails, an error is reported explicitly instead of falsely claiming a successful logout; unlock it and retry. If `MOLSYSFORGE_TOKEN` is set, you must also run `unset MOLSYSFORGE_TOKEN` yourself.

### Multiple accounts and HPC deployment

Several CHARMM-GUI accounts can be kept on one machine, for example a personal and a group account, each with its own login. If you only have one account, nothing changes: `login` and `logout` work as before, on the account named `default`.

```bash
molsysforge account add lab          # add an account named "lab" (asks for email and password)
molsysforge account list             # all accounts, login state and how long each login stays valid
molsysforge account use lab          # switch: later commands use "lab"
molsysforge account use default      # switch back to your own account
molsysforge --account lab build ...  # use "lab" for this one command, without switching
molsysforge account remove lab       # log out "lab" and remove its login files
```

`account list` shows a shortened email, whether the login is still valid, and how long it remains valid (about 12 hours after `login`; with `--remember` it is renewed automatically). `login` and `logout` act on the current account. `account add NAME --remember` keeps that account's password in the system credential store, separately for each account.

`--account` can go before or after the subcommand. In job scripts, set `MOLSYSFORGE_ACCOUNT=lab`. The order is: `--account` or `--token-file` on the command line, then `MOLSYSFORGE_ACCOUNT`, then `MOLSYSFORGE_TOKEN`, then the account chosen with `account use`. `--account` cannot be combined with `--token-file` or `login --save-to`, and if both `MOLSYSFORGE_ACCOUNT` and `MOLSYSFORGE_TOKEN` are set the command stops instead of guessing the account. Account names use 1–64 ASCII letters, digits, dots, underscores or hyphens. Logins are kept under `~/.config/molsysforge/accounts/NAME/`, created with mode 0700.

A task records which account first used it, as a hash of the account identifier in `account.json` in the task directory, with no email, token or cookie. CHARMM-GUI jobs are visible only to the account that created them, so resuming a task with another account stops locally before any request and names the original account. A background task keeps the account it was started with, even if you switch with `account use` afterwards. Each account follows `--max-active` and `--submit-interval` on its own; the program does not spread one queue across accounts. Use another person's account only with their permission: let them run `account add` and type their own password, and run `account remove` when you no longer need it.

On a shared HPC installation, each user keeps accounts under their own home directory, and a group account can be one more account. Submit from a node that can reach www.charmm-gui.org (often the login node); compute nodes without outbound network cannot log in or download. Log in and run jobs through the same network path and proxy: the website may not accept a session created through a different route.

### Official JWTs and custom session paths

An official JWT can be used with the same Bearer protocol but is not equivalent to a website cookie. Building from raw structures needs both sessions for the same account, which the default `login` handles automatically.

```bash
molsysforge login --save-to /path/to/account.token
molsysforge --token-file /path/to/account.token build system.yaml
```

By default the cookie is written to `session.cookies.json` in the token's directory; `--cookies` overrides this. If you already have an official token:

```bash
molsysforge web-login --cookies /path/to/account.cookies.json
molsysforge --token-file ~/.charmmgui_token build system.yaml \
  --cookies /path/to/account.cookies.json
```

`--token-file` can go before or after the subcommand. Credential precedence is: explicit file or `--account` → `MOLSYSFORGE_ACCOUNT` → `MOLSYSFORGE_TOKEN` environment variable → account chosen with `account use` (otherwise the global session) → legacy `session.token` in the current directory → `~/.charmmgui_token`. If the selected credential is invalid, the account is not switched silently. An environment-variable token is paired with the global cookie by default, and the user must ensure they belong to the same account; if you cannot confirm this, use explicit paths or the default `login`.

```bash
molsysforge auth --check --jobid 1234567890
molsysforge status 1234567890 --diagnostic
```

By default `auth` only parses the local JWT format/lifetime and does not verify the signature; `--check` needs a real job ID and verifies availability with read-only remote access. A newly uploaded task with `status=null` does not mean preparation is complete.

## Standalone validation or adding a GROMACS check

Ordinary `build/build-resume` already validates automatically, so there is no need to find intermediate paths. If you install GROMACS later, add a compilation check to the task:

```bash
molsysforge build-resume /path/to/run --grompp --gmx /path/to/gmx
```

When importing an archive independently, use the low-level command:

```bash
molsysforge validate /path/to/charmm-gui.tgz \
  --input-manifest /path/to/run/inputs/input-manifest.json \
  --build-config system.yaml \
  --reference-pdb /path/to/run/inputs/complex.pdb \
  --out /path/to/new-validation --grompp --gmx gmx
```

The `--build-config` of this standalone command still requires the original protein/ligand paths to be accessible. The final validation of an automatic build uses the inputs and configuration saved in the task, so the user does not need to rebuild the YAML. It fails if concentration evidence cannot be found or parameters do not match. The pose check compares the ligand after a rigid-body fit of protein Cα atoms, with default thresholds of 1 Å for the protein and 2 Å for the ligand; the ligand is not fitted independently, and periodic boundaries are not unwrapped automatically.

## Conservative recovery from uncertain submissions

A network interruption after a write request has been sent does not necessarily mean that the server did not create a task. The program keeps the intent, does not resend automatically, and does not allow the intent to be deleted to force a retry. If, after checking the website's job records, you have determined the API membrane job ID:

```bash
molsysforge attach /path/to/run/bilayer --jobid 2345678901
molsysforge build-resume /path/to/run
```

`attach` can only bind an API membrane submission whose ID has not been recorded; it cannot recover an original upload with an unknown ID. Successful access also does not prove that the ID belongs to the original request, so it must be checked manually. The normal workflow needs no browser; abnormal identities/page changes may need manual handling.

`web-inspect/web-upload/web-step` are diagnostic entry points for HTTP forms, not a stable official REST API. Do not publish HTML snapshots, session files or an entire run directory.
