import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import sys

import yaml

from . import __version__
from molsysforge.remote.api import Client
from molsysforge.pipeline.artifacts import inspect_archive
from molsysforge.store.auth import ToolError, atomic_json, atomic_write, default_token_path, load_token, resolve_cookie_path, token_info
from molsysforge.pipeline.config import load_config, plan, validate_config
from molsysforge.pipeline import workflow
from molsysforge.locales.i18n import set_language, t
from .presentation.summaries import brief, precheck_summary, report_summary
from .presentation.arguments import JoinedOption, LocalizedParser, LocalizedHelpFormatter, LocalizedDescriptionFormatter, GuidedHelpFormatter, FullHelpAction


_JSON_OUTPUT = False


def emit(value, command=None, **context):
    from molsysforge.presentation.terminal_output import FORMATTERS
    formatter = FORMATTERS.get(command)
    if not _JSON_OUTPUT and sys.stdout.isatty() and formatter is not None:
        print(formatter(value, **context))
    else:
        # Preserve the exact original serialization for pipes and scripts.
        # Other encodings get JSON escapes, not an encoding failure.
        encoding = (getattr(sys.stdout, "encoding", None) or "utf-8").lower().replace("-", "")
        print(json.dumps(value, indent=2, ensure_ascii=encoding not in ("utf8", "utf8sig")))


def add_build_runtime_options(command):
    command.add_argument("--post-timeout", type=float, default=900, help=t("help.post_timeout"))
    command.add_argument("--cookies", type=Path, help=t('help.text.00'))
    waiting = command.add_mutually_exclusive_group()
    waiting.add_argument("--wait", dest="wait", action="store_true", help=argparse.SUPPRESS)
    waiting.add_argument("--no-wait", dest="wait", action="store_false", help=argparse.SUPPRESS)
    command.set_defaults(wait=True)
    command.add_argument("--interval", type=int, default=30, help=t("help.interval"))
    command.add_argument("--max-wait", type=int, default=21600, help=t("help.max_wait"))
    checking = command.add_mutually_exclusive_group()
    checking.add_argument("--grompp", action="store_true", help=t('help.text.03'))
    checking.add_argument("--no-grompp", action="store_true", help=t('help.text.04'))
    command.add_argument("--gmx", default="gmx", help=t('help.text.05'))
    command.add_argument("--no-preview", action="store_true", help=t('help.text.06'))


def parser():
    from molsysforge.locales.helptext import OVERVIEW, BUILD_GUIDE
    root = LocalizedParser(prog="molsysforge", description=OVERVIEW,
                           formatter_class=GuidedHelpFormatter)
    root.add_argument("--help-all", action=FullHelpAction, nargs=0, default=argparse.SUPPRESS, help=t("help.all"))
    root.add_argument("--version", action="version", version=__version__, help=t("help.version"))
    root.add_argument("--lang", choices=("zh", "en"), help=t("help.lang"))
    root.add_argument("--json", action="store_true", help=t("help.json"))
    root.add_argument("--foreground", action="store_true", help=t("help.foreground"))
    root.add_argument("--token-file", type=Path, help=t('help.text.07'))
    root.add_argument("--account", help=t("help.account"))
    commands = root.add_subparsers(dest="command", required=True, metavar=t("help.command"))
    commands.common_commands = True
    updater = commands.add_parser("update", help=t("update.help"))
    updater.add_argument("--check", action="store_true", help=t("update.check_help"))
    updater.add_argument("--prefix", type=Path, help=t("update.prefix_help"))
    updater.add_argument("--bin-dir", type=Path, help=t("update.bin_help"))
    login = commands.add_parser("login", help=t('help.text.08'))
    login.add_argument("--email")
    login.add_argument("--save-to", type=Path, help=t('help.text.09'))
    login.add_argument("--web", action="store_true", help=argparse.SUPPRESS)
    login.add_argument("--cookies", type=Path, help=t('help.text.10'))
    login.add_argument("--remember", action="store_true", help=t("session.remember_help"))
    account = commands.add_parser("account", help=t("help.account_command"), description=t("help.account_description"))
    account_commands = account.add_subparsers(dest="account_command", required=True, metavar=t("help.command"))
    account_add = account_commands.add_parser("add", help=t("help.account_add"))
    account_add.add_argument("name", help=t("help.account_name"))
    account_add.add_argument("--email")
    account_add.add_argument("--remember", action="store_true", help=t("session.remember_help"))
    account_commands.add_parser("list", help=t("help.account_list"))
    account_use = account_commands.add_parser("use", help=t("help.account_use"))
    account_use.add_argument("name", help=t("help.account_name"))
    account_remove = account_commands.add_parser("remove", help=t("help.account_remove"))
    account_remove.add_argument("name", help=t("help.account_name"))
    logout = commands.add_parser("logout", help=t("session.logout_help"))
    logout.add_argument("--cookies", type=Path, help=t("help.text.10"))
    web_login = commands.add_parser("web-login", help=t('help.text.11'))
    web_login.add_argument("--email")
    web_login.add_argument("--cookies", type=Path, help=t('help.text.12'))
    web_inspect = commands.add_parser("web-inspect", help=t('help.text.13'))
    web_inspect.add_argument("--doc", required=True)
    web_inspect.add_argument("--out", type=Path, required=True)
    web_inspect.add_argument("--cookies", type=Path)
    web_upload = commands.add_parser("web-upload", help=t('help.text.14'))
    web_upload.add_argument("pdb", type=Path)
    web_upload.add_argument("--out", type=Path, required=True)
    web_upload.add_argument("--project", choices=("membrane_bilayer", "pdbreader"), default="membrane_bilayer")
    web_upload.add_argument("--cookies", type=Path)
    web_step = commands.add_parser("web-step", help=t('help.text.15'))
    web_step.add_argument("snapshot", type=Path)
    web_step.add_argument("--out", type=Path, required=True)
    web_step.add_argument("--set", dest="fields", action="append", default=[], metavar="NAME=VALUE")
    web_step.add_argument("--file", dest="files", action="append", default=[], metavar="NAME=PATH")
    web_step.add_argument("--cookies", type=Path)
    auth = commands.add_parser("auth", help=t('help.text.16'))
    auth.add_argument("--check", action="store_true", help=t('help.text.17'))
    auth.add_argument("--jobid", help=t('help.text.18'))
    check = commands.add_parser("plan", help=t('help.text.19'))
    check.add_argument("config", type=Path)
    prepare = commands.add_parser("prepare", help=t('help.text.20'))
    prepare.add_argument("pdb", type=Path)
    prepare.add_argument("--ligand", action="append", required=True)
    prepare.add_argument("--out", required=True, type=Path)
    inputs = commands.add_parser("inputs", help=t('help.text.21'))
    inputs.add_argument("--protein", type=Path, required=True)
    inputs.add_argument("--ligand", type=Path, required=True)
    inputs.add_argument("--out", type=Path, required=True)
    inputs.add_argument("--ligand-resname", default="LIG")
    inputs.add_argument("--hydrogens", choices=("preserve", "add_missing"), default="preserve")
    inputs.add_argument('--split-chain-breaks', action=argparse.BooleanOptionalAction, default=None,
                        help=t('help.input_split_breaks'))
    split = commands.add_parser("split", help=t('help.text.22'))
    split.add_argument("pdb", type=Path)
    split.add_argument("--ligand", default="LIG", help=t('help.text.23'))
    split.add_argument("--out", type=Path, required=True)
    split.add_argument("--accept-conect-bond-orders", action="store_true", required=True)
    jobs = commands.add_parser("jobs", help=t('help.text.24'))
    job_commands = jobs.add_subparsers(dest="jobs_command")
    job_commands.add_parser("list", help=t('help.text.25'))
    job_forget = job_commands.add_parser("forget", help=t("cleanup.forget_help"))
    job_forget.add_argument("target", help=t('help.text.27'))
    job_forget.add_argument("--missing", action="store_true", help=t("cleanup.missing_help"))
    confirmation = job_forget.add_mutually_exclusive_group()
    confirmation.add_argument("--yes", action="store_true", help=t("cleanup.yes_help"))
    confirmation.add_argument("--dry-run", action="store_true", help=t("cleanup.dry_run_help"))
    job_remember = job_commands.add_parser("remember", help=t("cleanup.remember_help"))
    job_remember.add_argument("path", type=Path, help=t("help.relink_path"))
    job_clean = job_commands.add_parser('clean', help=t('quarantine.clean_help'))
    job_clean.add_argument('target', help=t('help.text.27'))
    job_clean.add_argument('--trash-dir', type=Path, help=t('quarantine.trash_help'))
    confirm_clean = job_clean.add_mutually_exclusive_group()
    confirm_clean.add_argument('--yes', action='store_true', help=t('quarantine.yes_help'))
    confirm_clean.add_argument('--dry-run', action='store_true', help=t('cleanup.dry_run_help'))
    job_restore = job_commands.add_parser('restore', help=t('quarantine.restore_help'))
    job_restore.add_argument('operation', help=t('quarantine.operation_help'))
    job_restore.add_argument('--to', type=Path, help=t('quarantine.to_help'))
    job_restore.add_argument('--no-register', action='store_true', help=t('quarantine.no_register_help'))
    confirm_restore = job_restore.add_mutually_exclusive_group()
    confirm_restore.add_argument('--yes', action='store_true', help=t('quarantine.yes_help'))
    confirm_restore.add_argument('--dry-run', action='store_true', help=t('cleanup.dry_run_help'))
    job_relink = job_commands.add_parser("relink", help=t("help.relink"))
    job_relink.add_argument("target", help=t("help.relink_name"))
    job_relink.add_argument("path", type=Path, help=t("help.relink_path"))
    job_watch = job_commands.add_parser("watch", help=t("help.watch"))
    job_watch.add_argument("target")
    job_export = job_commands.add_parser("export", help=t("help.export"))
    job_export.add_argument("target", help=t('help.text.27'))
    job_export.add_argument("--to", type=Path, help=t("help.export_to"))
    job_reconcile = job_commands.add_parser("reconcile", help=t("help.reconcile"))
    job_reconcile.add_argument("target")
    job_reconcile.add_argument("--confirm-not-submitted", action="store_true", help=t("help.confirm_not_submitted"))
    job_reconcile.add_argument("--source-jobid", help=t("help.source_jobid"))
    job_reconcile.add_argument("--cookies", type=Path)
    job_status = job_commands.add_parser("status", aliases=("show",), help=t('help.text.26'))
    job_status.add_argument("target", help=t('help.text.27'))
    job_status.add_argument("--remote-check", action="store_true", help=t('help.text.28'))
    job_report = job_commands.add_parser("report", help=t('help.text.29'))
    job_report.add_argument("target", help=t('help.text.27'))
    job_report.add_argument("--full", action="store_true", help=t('help.text.30'))
    job_report.add_argument("--format", choices=("json", "text", "html"), default="json",
                            help=t('help.text.31'))
    job_report.add_argument("--out", type=Path, help=t('help.text.32'))
    job_resume = job_commands.add_parser("resume", help=t('help.text.33'))
    job_resume.add_argument("target", help=t('help.text.27'))
    add_build_runtime_options(job_resume)
    job_attach = job_commands.add_parser("attach", help=t('help.text.34'))
    job_attach.add_argument("target", help=t('help.text.27'))
    job_attach.add_argument("--jobid", required=True)
    doctor = commands.add_parser("doctor", help=t('help.text.35'))
    doctor.add_argument("--gmx", default="gmx")
    commands.add_parser("mcp", help=t("help.mcp"))
    build = commands.add_parser("build", help=t('help.text.36'),
                                epilog=BUILD_GUIDE, formatter_class=LocalizedDescriptionFormatter)
    build.add_argument("config", nargs="?", type=Path, help=t('help.text.37'))
    structures = build.add_argument_group(t("help.input_group"))
    structures.add_argument("--protein", type=Path, help=t('help.text.38'))
    structures.add_argument('--from-check', help=t('check_task.from_help'))
    structures.add_argument("--ligand", type=Path, help=t('help.text.39'))
    structures.add_argument("--complex", dest="complex_pdb", type=Path, help=t('help.text.40'))
    structures.add_argument("--components", type=Path, help=t('help.text.41'))
    structures.add_argument("--ligand-resname", help=t('help.text.42'))
    structures.add_argument("--ligand-smiles", help=t('help.text.43'))
    structures.add_argument("--accept-conect-bond-orders", action="store_true", help=t('help.text.44'))
    structures.add_argument("--hydrogens", choices=("add_missing", "preserve"), help=t('help.text.45'))
    def add_input_selection(command):
        command.add_argument("--altloc", help=t("help.input_altloc"))
        command.add_argument("--drop-hetero", action=JoinedOption, help=t("help.input_drop"))
        command.add_argument("--keep-mse", action="store_true", default=None, help=t("help.input_mse"))
        command.add_argument("--drop-additives", action="store_true", default=None, help=t("help.input_additives"))
        command.add_argument("--model", type=int, help=t("help.input_model"))
        command.add_argument("--ligand-pose", type=int, help=t("help.ligand_pose"))
        command.add_argument("--split-chain-breaks", action=argparse.BooleanOptionalAction, default=None,
                             help=t("help.input_split_breaks"))
    add_input_selection(structures)
    model = build.add_argument_group(t("help.model_group"))
    model.add_argument("--upper", help=t('help.text.46'))
    model.add_argument("--lower", help=t('help.text.47'))
    model.add_argument("--allow-unknown-lipids", action="store_true", default=None, help=t("help.unknown_lipids"))
    model.add_argument("--salt", choices=("KCl", "NaCl", "CaCl2", "MgCl2"), help=t('help.salt_builders'))
    model.add_argument("--salt-concentration", type=float, help=t('help.text.49'))
    model.add_argument("--margin", type=float, help=t('help.text.50'))
    model.add_argument("--water-padding", type=float, help=t('help.text.51'))
    model.add_argument("--orientation", choices=("ppm", "prepared"), help=t('help.text.52'))
    from molsysforge.chem.pdb_normalization import N_TERMINALS, C_TERMINALS
    model.add_argument("--n-terminal", action=JoinedOption, help=t('help.n_terminal_mapping'))
    model.add_argument("--c-terminal", action=JoinedOption, help=t('help.c_terminal_mapping'))
    build.add_argument("--out", type=Path, help=t('help.text.55'))
    build.add_argument("--name", help=t('help.text.56'))
    build.add_argument("--dry-run", action="store_true", help=t('help.text.57'))
    build_resume = commands.add_parser("build-resume", help=t('help.text.58'))
    build_resume.add_argument("directory", nargs="?", type=Path, help=t('help.text.59'))
    for command in (build, build_resume):
        add_build_runtime_options(command)
    # Registered last so that abbreviations and their hints prefer the long-standing options.
    web = build.add_argument_group(t("help.web_group"))
    web.add_argument("--builder", choices=("api", "web"), help=t("help.builder"))
    web.add_argument("--size", choices=("counts", "length"), help=t("help.web_size"))
    web.add_argument("--length", type=float, help=t("help.web_length"))
    web.add_argument("--align", choices=("principal_axis", "vector"), help=t("help.web_align"))
    web.add_argument("--align-vector", help=t("help.web_align_vector"))
    web.add_argument("--ppm-chains", help=t("help.web_ppm_chains"))
    web.add_argument("--rotate-x", type=float, help=t("help.web_rotate_x"))
    web.add_argument("--rotate-y", type=float, help=t("help.web_rotate_y"))
    web.add_argument("--translate-z", type=float, help=t("help.web_translate_z"))
    web.add_argument("--flip", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_flip"))
    web.add_argument("--pore-water", choices=("protein", "cylinder"), help=t("help.web_pore_water"))
    web.add_argument("--pore-radius", type=float, help=t("help.web_pore_radius"))
    web.add_argument("--box", choices=("rectangular", "hexagonal"), help=t("help.web_box"))
    web.add_argument("--nhydration", dest="hydration_number", type=int, help=t("help.web_hydration_number"))
    web.add_argument("--xy-projection", dest="protein_projection", help=t("help.web_protein_projection"))
    web.add_argument("--optimized-dag-charges", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_optimized_dag"))
    web.add_argument("--optimized-tag-charges", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_optimized_tag"))
    web.add_argument("--lipid-areas", help=t("help.web_lipid_areas"))
    web.add_argument("--ion-placement", choices=("distance", "monte_carlo"), help=t("help.web_ion_placement"))
    web.add_argument("--salts", help=t("help.web_salts"))
    web.add_argument("--lipid-method", choices=("replacement", "insertion"), help=t("help.web_lipid_method"))
    web.add_argument("--force-field", choices=("c36m", "c36", "amber"), help=t("help.web_force_field"))
    web.add_argument("--amber-protein", choices=("FF19SB", "FF14SB", "FF14SBonlysc"), help=t("help.web_amber_protein"))
    web.add_argument("--amber-lipid", choices=("Lipid21", "SLipids", "Lipid17"), help=t("help.web_amber_lipid"))
    web.add_argument("--amber-water", choices=("OPC", "TIP3P", "TIP4PEW", "TIP4PD"), help=t("help.web_amber_water"))
    web.add_argument("--amber-ligand", choices=("GAFF2", "GAFF"), help=t("help.web_amber_ligand"))
    web.add_argument("--amber-ligand-charge", choices=("bcc", "abcg2", "gas", "mul"), help=t("help.web_amber_ligand_charge"))
    web.add_argument("--amber-12-6-4", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_amber_12_6_4"))
    web.add_argument("--multisite-calcium", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_multisite_calcium"))
    web.add_argument("--charmm-p21", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_charmm_p21"))
    web.add_argument("--charmm-domdec", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_charmm_domdec"))
    web.add_argument("--pme-grid", help=t("help.web_pme_grid"))
    web.add_argument("--engines", help=t("help.web_engines"))
    web.add_argument("--hmr", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_hmr"))
    web.add_argument("--wyf", action=argparse.BooleanOptionalAction, default=None, help=t("help.web_wyf"))
    web.add_argument("--temperature", type=float, help=t("help.web_temperature"))
    web.add_argument("--ensemble", choices=("nvt", "npt", "npat", "npgt"), help=t("help.web_ensemble"))
    web.add_argument("--surface-tension", type=float, help=t("help.web_surface_tension"))
    batch = commands.add_parser("batch", help=t('help.text.60'), epilog=t("help.queue_guide", start="batch", resume="batch-resume", status="batch-status"), formatter_class=LocalizedDescriptionFormatter)
    batch.add_argument("config", type=Path)
    batch.add_argument("--name", help=t("help.queue_name"))
    batch.add_argument("--out", type=Path, help=t('help.text.61'))
    batch.add_argument("--dry-run", action="store_true", help=t('help.text.62'))
    batch_resume = commands.add_parser("batch-resume", help=t('help.text.63'), epilog=t("help.queue_guide", start="batch", resume="batch-resume", status="batch-status"), formatter_class=LocalizedDescriptionFormatter)
    batch_resume.add_argument("directory", type=Path)
    batch_resume.add_argument("--retry-failed-local", action="store_true", help=t("help.queue_retry"))
    for command in (batch, batch_resume):
        add_build_runtime_options(command)
        command.add_argument("--max-active", type=int, default=1, help=t('help.text.90'))
        command.add_argument("--submit-interval", type=int, default=30, help=t('help.text.91'))
    batch_status = commands.add_parser("batch-status", help=t('help.text.64'))
    batch_status.add_argument("directory", type=Path)
    batch_status.add_argument("--remote-check", action="store_true")
    batch_status.add_argument("--csv", type=Path, help=t('help.text.65'))
    sweep = commands.add_parser("sweep", help=t('help.text.66'), epilog=t("help.queue_guide", start="sweep", resume="sweep-resume", status="sweep-status"), formatter_class=LocalizedDescriptionFormatter)
    sweep.add_argument("config", type=Path)
    sweep.add_argument("--name", help=t("help.queue_name"))
    sweep.add_argument("--out", type=Path)
    sweep.add_argument("--dry-run", action="store_true", help=t('help.text.67'))
    sweep_resume = commands.add_parser("sweep-resume", help=t('help.text.68'), epilog=t("help.queue_guide", start="sweep", resume="sweep-resume", status="sweep-status"), formatter_class=LocalizedDescriptionFormatter)
    sweep_resume.add_argument("directory", type=Path)
    sweep_resume.add_argument("--retry-failed-local", action="store_true", help=t("help.queue_retry"))
    for command in (sweep, sweep_resume):
        add_build_runtime_options(command)
        command.add_argument("--max-active", type=int, default=1, help=t('help.text.92'))
        command.add_argument("--submit-interval", type=int, default=30, help=t('help.text.91'))
    sweep_status = commands.add_parser("sweep-status", help=t('help.text.69'))
    sweep_status.add_argument("directory", type=Path)
    sweep_status.add_argument("--remote-check", action="store_true")
    sweep_status.add_argument("--csv", type=Path)
    precheck = commands.add_parser("check", help=t('help.text.70'), description=t("help.check_guide"), formatter_class=LocalizedDescriptionFormatter)
    for name in ("protein", "ligand", "complex", "components"):
        precheck.add_argument("--" + name, dest="complex_pdb" if name == "complex" else name, type=Path,
                              help=t({"protein": "help.text.38", "ligand": "help.text.39", "complex": "help.text.40", "components": "help.text.41"}[name]))
    precheck.add_argument("--ligand-resname", default="LIG", help=t('help.text.42'))
    precheck.add_argument("--ligand-smiles", help=t('help.text.43'))
    precheck.add_argument("--accept-conect-bond-orders", action="store_true", help=t('help.text.44'))
    precheck.add_argument("--hydrogens", choices=("preserve", "add_missing"), default="add_missing", help=t('help.text.45'))
    add_input_selection(precheck)
    precheck.add_argument("--out", type=Path, help=t('help.text.71'))
    precheck.add_argument('--name', help=t('check_task.name_help'))
    precheck.add_argument("--no-preview", action="store_true", help=t('help.text.06'))
    precheck.add_argument("--open", action="store_true", help=t("help.open_preview"))
    precheck.add_argument("--full", action="store_true", help=t('help.text.72'))
    preview = commands.add_parser("preview", help=t('help.text.73'))
    preview.add_argument("target", help=t('help.text.74'))
    preview.add_argument("--out", type=Path, help=t('help.text.75'))
    preview.add_argument("--ligand", action="append", help=t('help.text.76'))
    preview.add_argument("--width", type=int, default=1400, help=t('help.text.77'))
    preview.add_argument("--view", action="append", choices=("side", "top", "ligand"))
    validate = commands.add_parser("validate", help=t('help.text.78'))
    validate.add_argument("system", type=Path)
    validate.add_argument("--input-manifest", type=Path, required=True)
    validate.add_argument("--build-config", type=Path, help=t('help.text.79'))
    validate.add_argument("--reference-pdb", type=Path, help=t('help.text.80'))
    validate.add_argument("--out", type=Path, required=True, help=t('help.text.81'))
    validate.add_argument("--grompp", action="store_true")
    validate.add_argument("--gmx", default="gmx")
    run = commands.add_parser("run", help=t('help.text.82'))
    run.add_argument("config", type=Path)
    run.add_argument("--out", required=True, type=Path)
    resume = commands.add_parser("resume", help=t('help.text.83'))
    resume.add_argument("directory", type=Path)
    for command in (run, resume):
        command.add_argument("--wait", action="store_true", help=t("help.legacy_wait"))
        command.add_argument("--interval", type=int, default=30, help=t("help.interval"))
        command.add_argument("--max-wait", type=int, default=21600, help=t("help.max_wait"))
        command.add_argument("--pdb-member", help=t('help.text.94'))
    status = commands.add_parser("status", help=t('help.text.84'))
    status.add_argument("jobid")
    status.add_argument("--diagnostic", action="store_true", help=t('help.text.85'))
    attach = commands.add_parser("attach", help=t('help.text.86'))
    attach.add_argument("directory", type=Path)
    attach.add_argument("--jobid", required=True)
    download = commands.add_parser("download", help=t('help.text.87'))
    download.add_argument("jobid")
    download.add_argument("--out", type=Path, required=True)
    inspect = commands.add_parser("inspect", help=t('help.text.88'))
    inspect.add_argument("archive", type=Path)
    inspect.add_argument("--ligand", action="append", required=True, help=t('help.text.89'))
    inspect.add_argument("--pdb-member")
    return root


def dispatch(args):
    from importlib import import_module
    handlers = {
        'update': 'update',
        'check': 'check',
        'preview': 'preview',
        'sweep': 'sweep',
        'sweep-resume': 'sweep_resume',
        'sweep-status': 'sweep_status',
        'doctor': 'doctor',
        'mcp': 'mcp',
        'jobs': 'jobs',
        'batch': 'batch',
        'batch-resume': 'batch_resume',
        'batch-status': 'batch_status',
        'inputs': 'inputs',
        'split': 'split',
        'build': 'build',
        'build-resume': 'build_resume',
        'validate': 'validate',
        'web-login': 'web_login',
        'web-inspect': 'web_inspect',
        'web-upload': 'web_upload',
        'web-step': 'web_step',
        'prepare': 'prepare',
        'login': 'login',
        'account': 'account',
        'logout': 'logout',
        'plan': 'plan',
        'inspect': 'inspect',
        'auth': 'auth',
        'status': 'status',
        'download': 'download',
        'attach': 'attach',
        'run': 'run',
        'resume': 'resume',
    }
    module = import_module(".commands." + handlers[args.command], __package__)
    return module.execute(args)




def _emit_error(error):
    """With --json, a failure is also a JSON object on stdout: {"error": {message, message_key, category, next_step, ...}}."""
    if _JSON_OUTPUT:
        emit({"error": {**error.as_dict(), "localized_message": error.localized()}})


def _safe(text):
    """Paths in diagnostics cannot send terminal control sequences."""
    return "".join(char if char.isprintable() or char in "\n\t" else "?" for char in str(text))


def run():
    """Console entry point: carry over pre-rename settings, then run main."""
    from .store.legacy import adopt_environment, migrate_directories
    adopt_environment()
    migrate_directories()
    return main()


def main(argv=None):
    global _JSON_OUTPUT
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    set_language()
    if not (sys.argv[1:] if argv is None else argv):
        parser().print_help()
        return 0
    bootstrap = LocalizedParser(prog="molsysforge", add_help=False, allow_abbrev=False)
    bootstrap.add_argument("--lang")
    early, _ = bootstrap.parse_known_args(sys.argv[1:] if argv is None else argv)
    if early.lang in ("zh", "en"):
        set_language(early.lang)
    args = parser().parse_args(argv)
    _JSON_OUTPUT = args.json
    try:
        from .store.auth import apply_account
        apply_account(args)
        code = dispatch(args)
        sys.stdout.flush()
        return code
    except ToolError as exc:
        print(_safe(t("cli.error", message=exc.localized())), file=sys.stderr)
        if getattr(exc, "next_step", None):
            print(_safe(t("cli.next", action=exc.next_step)), file=sys.stderr)
        _emit_error(exc)
        return 2
    except BrokenPipeError:
        # The reader closed stdout; the operation itself did not fail.
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError, AttributeError):
            pass
        return 141
    except UnicodeDecodeError:
        print(t("cli.error", message=t("cli.text_encoding")), file=sys.stderr)
        return 2
    except OSError as error:
        from molsysforge.store.diagnostics import filesystem_error
        diagnostic = filesystem_error(error)
        print(t("cli.error", message=diagnostic.localized()), file=sys.stderr)
        print(t("cli.next", action=diagnostic.next_step), file=sys.stderr)
        _emit_error(diagnostic)
        return 2
    except EOFError:
        if args.command in ("login", "web-login"):
            print(t("login.input_cancelled"), file=sys.stderr)
        else:
            print(t("cli.interrupted"), file=sys.stderr)
        return 130
    except KeyboardInterrupt as interrupted:
        from molsysforge.store.auth import recovery_guidance
        if args.command == 'check':
            import shlex
            directory = getattr(interrupted, 'check_directory', None)
            print(t('check_task.interrupted'), file=sys.stderr)
            print(t('cli.next', action=shlex.join(['ls', '-la', directory]) if directory else 'molsysforge check --help'), file=sys.stderr)
            return 130
        if args.command == 'jobs' and getattr(args, 'jobs_command', None) in ('clean', 'restore'):
            import shlex
            operation = getattr(interrupted, 'cleanup_operation', None) or getattr(args, 'operation', None)
            action = shlex.join(['molsysforge', 'jobs', 'restore', str(operation), '--dry-run']) if operation else 'molsysforge jobs restore -h'
            print(t('quarantine.interrupted'), file=sys.stderr)
            print(t('cli.next', action=action), file=sys.stderr)
            return 130
        if args.command == 'jobs' and getattr(args, 'jobs_command', None) == 'forget':
            import shlex
            print(t('cleanup.interrupted', command=shlex.join(['molsysforge','jobs','forget',args.target,
                  *(['--missing'] if getattr(args,'missing',False) else []),'--dry-run'])), file=sys.stderr)
            return 130
        print(t("update.interrupted") if args.command == "update" else t("cli.interrupted") + recovery_guidance("interrupted"), file=sys.stderr)
        return 130
