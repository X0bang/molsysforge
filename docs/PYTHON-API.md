# Python API (`molsysforge.client`, experimental)

**English** | [中文](PYTHON-API.zh-CN.md)

`molsysforge.client` runs the same builds as the command line from Python scripts and notebooks. It is a thin layer: each call is parsed by the CLI's own option definitions and goes through the same entry points, so option names, defaults, validation and safeguards are identical. Builds still need a saved login (`molsysforge login` or `molsysforge account add NAME`).

The API is experimental; names may change before 1.0.

## Example

```python
from molsysforge.client import Client

client = Client(account="lab")          # or Client(token_file="..."), or Client() for the current account

report = client.check(protein="protein.pdb", ligand="bound.sdf")   # local only
print(report["passed"])

task = client.build(
    protein="protein.pdb", ligand="bound.sdf", name="receptor-a",
    builder="web", size="counts", upper="POPE:POPG=177:76", lower="POPE:POPG=168:72",
    salt="KCl", hmr=True, wyf=True,
)
status = task.wait(poll=60)              # returns when the background worker stops
if status["execution_summary"]["outcome"] == "passed":
    validation = task.report()
    print(task.archive)
```

A YAML file works too: `client.build("system.yaml", name="receptor-a")`.

## Options

Keyword options are the command's long options with `-` replaced by `_`: `salt_concentration=0.1` is `--salt-concentration 0.1`, `ion_placement="monte_carlo"` is `--ion-placement monte_carlo`. `complex=` is accepted for `--complex`.

- On/off options take `True` or `False` (`hmr=False` is `--no-hmr`); flags such as `accept_conect_bond_orders` take `True`.
- Lists are joined with commas: `engines=["gromacs", "openmm"]`.
- `None` leaves an option out.

An unknown keyword raises `TypeError`, and a value the CLI would reject (for example `salt="LiCl"`) raises `ValueError` with the CLI's message. Both happen before anything is created.

## Functions

| Call | Command line | Returns |
|---|---|---|
| `Client.check(**options, name=None, out=None)` | `molsysforge check` | the full check report |
| `Client.build(config=None, *, name, out, wait=False, dry_run=False, **options)` | `molsysforge build` | a `Task` |
| `Client.task(name_or_directory)` | | a `Task` |
| `Client.tasks()` | `jobs list` | list of task records |
| `Task.status(remote_check=False)` | `jobs status` | status dictionary |
| `Task.resume(wait=False, **options)` | `jobs resume` | result dictionary |
| `Task.wait(poll=60, timeout=None)` | `jobs watch` | final status |
| `Task.report()` | `jobs report --format json --full` | validation report |
| `Task.archive` | | path of `charmm-gui.tgz`, or `None` |

`build(wait=False)` (the default) runs the local checks, starts the background worker and returns at once, like the CLI. `wait=True` runs in the current process and returns after final validation; a build can take an hour or more. `Task.wait` raises `TimeoutError` after `timeout` seconds; the task keeps running.

## Errors

Failures raise `molsysforge.client.Error`, the CLI's error type. It carries `key` and `category` (stable, untranslated), the message in the selected language (`Client(language="en")`) and `next_step`, the command that resolves it:

```python
from molsysforge.client import Client, Error

try:
    task = Client().build(protein="protein.pdb", ligand="bound.sdf", hmr=True)
except Error as error:
    print(error.key, error.next_step)    # config.web_only  molsysforge build -h
```

## Safety

Everything the CLI guarantees holds here: inputs are sealed before upload, each account runs at most three tasks, a modeling request whose outcome is unknown is never sent again (`Task.resume` only continues the recorded task), and results are validated before they are reported as passed. Do not run two processes against the same task; the task lock refuses the second.
