# User-level installation on Ubuntu 22.04+ and macOS

**English** | [中文](INSTALL.zh-CN.md)

The installer supports Python 3.10+ in ordinary Python/venv environments on Ubuntu 22.04+ and macOS. It does not call sudo/apt, change the system Python or ask for a CHARMM-GUI password. The first installation downloads project dependencies with pip, so it needs network access and enough disk space; the package is not a complete set of offline dependencies. If macOS has several Pythons, use `--python` below to select an interpreter that can create a venv; the system Python is not required.

## One-command installation

From the source directory or the unpacked release source directory:

```bash
bash install.sh
```

By default this installs to `~/.local/share/molsysforge/releases/<version-time-random-id>/venv` and creates the project's declared command entry points in `~/.local/bin`. Each run creates a new version directory and keeps old versions and failure records. Reinstallation only updates entry links that the installer recognizes and has marked, and never overwrites unknown files.

If the system reports that Python or venv is missing, you or an administrator must first install the matching system package, for example Ubuntu's `python3` and [`python3-venv`](https://packages.ubuntu.com/jammy/python3-venv); a custom Python may need the matching `python3.X-venv`. The installer gives a hint but does not install system packages itself. For installing RDKit with pip, see the [official installation guide](https://www.rdkit.org/docs/Install.html).

```bash
# Choose an interpreter (--python must come first) and locations; never interactive
bash install.sh --python /usr/bin/python3 \
  --prefix /path/to/user-software/molsysforge \
  --bin-dir /path/to/user-software/bin

# Show all options
bash install.sh --help
```

The same settings are available through `MOLSYSFORGE_PYTHON`, `MOLSYSFORGE_INSTALL_ROOT` and `MOLSYSFORGE_BIN_DIR`. Do not run the user-level installer with sudo. If the installation directory is not on PATH, run `~/.local/bin/molsysforge` directly, or add `~/.local/bin` in your own shell configuration.

```bash
~/.local/bin/molsysforge --version
~/.local/bin/molsysforge --help
```

For logging in to start modeling, configuring a separate protein PDB/ligand SDF, running and validation, see the [features and usage guide](FEATURES.md). For batch manifests see [batch modeling](BATCH.md), and for named tasks and recovery see [recovery](RECOVERY.md). The installer includes the chemistry dependencies but not GROMACS; `--grompp` needs GROMACS configured separately. It does not install a browser either.

## Installing from PyPI

molsysforge is also published on [PyPI](https://pypi.org/project/molsysforge/). In a virtual environment you manage yourself:

```bash
python3 -m venv ~/molsysforge-venv && source ~/molsysforge-venv/bin/activate
pip install "molsysforge[chem]"        # add ,auth for keyring: "molsysforge[chem,auth]"
molsysforge --version
```

Without `[chem]` only the remote commands work; local structure preparation needs RDKit and the other chemistry packages. `molsysforge update` manages only installations made by `install.sh`; upgrade a pip installation with `pip install --upgrade "molsysforge[chem]"`.

## Offline installation

On a networked machine with the same OS, CPU architecture and Python version, prepare a directory of dependency wheels (including RDKit's dependencies) and copy it to the target machine. Then use:

```bash
bash install.sh --offline --wheelhouse /path/to/wheels
```

If dependencies are incomplete, pip fails and this installation directory is kept; a working command entry point is not switched. By default pip's index/proxy configuration is used; the installer does not change the configuration and does not write index credentials into release packages.

## Upgrades and old versions

Installations managed by this project's installer support:

```bash
molsysforge update --check
molsysforge update
molsysforge --lang en update
molsysforge --json update --check
```

The latest official release is looked up in this repository's GitHub Releases; the source package and SHA256SUMS of the matching tag are read and verified, then the user-level installer is called. An unreleased version on the main branch is not treated as an available update, and there is no automatic downgrade. Checksums come from HTTPS assets of the same release and are not independent digital signatures; you need to trust the repository and its release process. Updaters that still query the old download path must download the source from Releases and run `bash install.sh` once, or `git pull` and reinstall.

The installation root and command directory managed by this installer are detected automatically, including custom directories. Installations made in other ways are not modified automatically; upgrade them with the original pip/venv method, or explicitly create an isolated installation:

```bash
molsysforge update --prefix /path/to/user-software/molsysforge \
  --bin-dir /path/to/user-software/bin
```

Both path options must be given together; existing commands that cannot be recognized are not overwritten. The update downloads the GitHub source package and installs dependencies with the original pip configuration, so it needs network access, venv/ensurepip and enough disk space. An update lock prevents concurrent updates of the same installation root. A failure in verification, dependency installation or the health check does not switch the entry point; after an interruption, run the update again. Temporary downloads stay in `updates/` under the installation root, and old versions/failed installations stay in `releases/`. Login sessions, tasks and models are not read or rewritten, and no modeling task is resubmitted automatically.

For old versions without `update`, get the new source/source package first and run `bash install.sh` once. New source/source packages can also still be installed with that command directly. Old versions can be run directly through their `venv/bin/molsysforge`. The installer does not automatically delete or uninstall old installed versions. `jobs clean` only recoverably quarantines tasks; it does not clean installation directories or free disk space.

## Upgrading from charmm-gui-cli

molsysforge was previously named charmm-gui-cli. Installations of charmm-gui-cli 0.8.x cannot find the renamed repository with `update`, so upgrade once by hand:

```bash
git clone https://github.com/X0bang/molsysforge.git && cd molsysforge
bash install.sh
```

The installer and the first run of the new version carry the previous installation over:

- `~/.config/charmm-gui-cli` and `~/.local/share/charmm-gui-cli` (or `$XDG_DATA_HOME/charmm-gui-cli`) are renamed to `molsysforge`, and a symbolic link is left at each old path, so older installed releases, logins and the task index keep working. A directory that already exists under the new name is never replaced.
- Passwords remembered in the system credential store are found under their former entry and copied to the new one; the former entry is kept.
- Both `molsysforge` and `charmm-gui-cli` are installed as commands. Entry links created by the former installer are recognised and updated.
- Environment variables now start with `MOLSYSFORGE_` (for example `MOLSYSFORGE_TOKEN`, `MOLSYSFORGE_ACCOUNT`, `MOLSYSFORGE_LANG`). The former names (`CHARMMGUI_TOKEN`, `CHARMM_GUI_ACCOUNT`, `CHARMM_GUI_CLI_LANG` and the like) are still read when the new name is unset.

Later versions update with `molsysforge update` as usual.

## Building release packages

```bash
python3 scripts/build_release.py --out /path/to/new-release-directory
```

This outputs a standard `py3-none-any.whl`, a source `.tar.gz` and `SHA256SUMS`. The builder uses only the Python standard library, refuses to overwrite existing release files, keeps interrupted products, and does not use a temporary build process that cleans build directories. The source package uses an explicit allowlist containing only project Python source, the named documents/scripts/examples and test code; the wheel contains only the Python package and required installation metadata.

Tokens, cookies, runs, .venv, build, upstream clones, user test-dataset structures and arbitrary recursive directory contents are not included. The CrtW example needs test structures that the user keeps; users with a separate protein/SDF simply fill in their own paths. When adding a new deliverable document/example, update the allowlist in `scripts/build_release.py`. Before releasing, verify `SHA256SUMS` and check the file list.

The wheel's METADATA and the sdist's PKG-INFO carry the README as the long description, with repository-relative links rewritten to point at the release tag, plus keywords, classifiers and project URLs from `pyproject.toml`.

Pushing a tag `vX.Y.Z` runs `.github/workflows/release.yml`: it builds the packages, publishes the GitHub Release, then uploads the same verified files to PyPI through Trusted Publishing (the `pypi` environment; no token is stored). A published GitHub Release is never overwritten, and a re-run skips files already on PyPI.

## Platform validation scope

GitHub CI runs English and Chinese regression tests on the four combinations of Ubuntu 22.04 and macOS with Python 3.10 and 3.13, and verifies release packaging. Through 0.8.11 the test steps piped into `tee` without `pipefail`, so a passing CI run for those releases does not prove that the tests passed. For specific history, see the [CHANGELOG](../CHANGELOG.md). Python 3.14, every CPU architecture and every system Python installation method have not been accepted individually.

The public source package can run tests from a new directory; private structures are not distributed with it, and tests that depend on them are explicitly skipped. One-command installation of the source package, version/help/doctor checks across directories, and the wheel's file list, RECORD and SHA256 are all checked separately. See [testing and acceptance](TESTING.md).

CI and local installation checks do not access CHARMM-GUI modeling services and do not replace acceptance of real accounts, system credential stores, desktop notifications, remote modeling or scientific models. GROMACS is an optional external program; even if doctor finds it, that does not mean a model compilation or simulation has been run.
