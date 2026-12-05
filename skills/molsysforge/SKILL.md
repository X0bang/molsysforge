---
name: molsysforge
description: Build membrane protein–ligand systems through CHARMM-GUI with the molsysforge CLI, and check, track, resume and read the validation of those builds. Use for preparing a protein–ligand complex in a lipid bilayer, checking PDB/SDF inputs for CHARMM-GUI, choosing membrane, ion, force-field or engine settings, or recovering a molsysforge task. Not for running the simulation.
---

# molsysforge

## Rules

- Never log in for the user. On `No API token found` or `category: authentication`, ask the user to run `molsysforge login`.
- Never start a new build to retry. Continue with `molsysforge jobs resume NAME`; settle an unknown submission with `molsysforge jobs reconcile NAME`.
- `jobs clean`, `jobs forget`, `jobs restore` only plan; pass `--yes` only with the user's approval.

## Calling

If the molsysforge MCP tools are available (`molsysforge mcp`), use them: `check_inputs`, `start_build`, `task_status`, `task_report`, `list_tasks`, `resume_task`, `reconcile_task`, `check_installation`. Their arguments are the CLI options below with `_` for `-`; they return the same JSON.

Otherwise run `molsysforge --json --lang en COMMAND ...`: stdout is one JSON object. Exit code 0 = success (for `build`: the background worker started), 2 = error or failed validation, 130 = interrupted. On error the JSON is `{"error": {...}}`; follow its `next_step`. `COMMAND -h` lists all options.

## Workflow

```bash
# 1. Check inputs (no login, no upload). The ligand SDF must be in its bound pose.
molsysforge --json check --protein protein.pdb --ligand bound.sdf --no-preview

# 2. Build; returns at once while a background worker runs (20 min to hours).
molsysforge --json build --name receptor-a --protein protein.pdb --ligand bound.sdf \
  --upper POPE:POPG=7:3 --lower POPE:POPG=7:3 --salt KCl --salt-concentration 0.15
#    or: molsysforge --json build system.yaml --name receptor-a

# 3. Follow
molsysforge --json jobs status receptor-a

# 4. Result
molsysforge jobs report receptor-a        # JSON; --full for all evidence
```

- `--builder web` uses the website's Membrane Builder forms: lipid counts or box length, ion placement and several salts, CHARMM36/AMBER, HMR off, temperature, ensemble, engines, orientation and box options. See `docs/WEB-BUILDER.md` and `examples/web-build.yaml`. The default API builder fixes HMR on, 4 fs, 303.15 K and sizes the membrane by a lateral margin.
- In `jobs status`: `execution_summary.local_running` (worker running), `state` (`validated` = finished and passed), `execution_summary.next_step`, `submission_evidence.unknown` (`true` → `jobs reconcile`).
- In `jobs report`: `passed`, and `review_required` with its warnings; report both to the user.
- Results in `./receptor-a/`: `model/` (simulation inputs), `report.txt`, `charmm-gui.tgz`, `inputs/system-config.json` (requested vs applied settings).
- `--foreground` blocks until the end and returns the final exit code. Python: `molsysforge.client.Client` (`docs/PYTHON-API.md`).
