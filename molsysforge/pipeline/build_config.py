"""Input-oriented configuration for the HTTP preparation + API build workflow."""

from pathlib import Path
from copy import deepcopy
import re
import shlex

import yaml

from molsysforge.store.auth import ToolError
from molsysforge.pipeline.config import UniqueLoader
from molsysforge.store.configuration import mapping, validate_config, bind_config_error, composition, number
from molsysforge.chem.pdb_normalization import N_TERMINALS, C_TERMINALS


def validate_preparation(raw, *, allow_fragments=False):
    prep = mapping(raw, ["n_terminal", "c_terminal", "orientation", "terminals"], "preparation")
    result = {"n_terminal": prep.get("n_terminal", "NTER"),
              "c_terminal": prep.get("c_terminal", "CTER"), "orientation": prep.get("orientation", "ppm")}
    chains = deepcopy(prep.get("terminals", {})) if isinstance(prep.get("terminals", {}), dict) else None
    if chains is None:
        raise ToolError(key="terminal.mapping_invalid", next_step="molsysforge build -h")
    def valid_selector(value):
        return isinstance(value, str) and bool(re.fullmatch(
            r"(?:[A-Za-z0-9_]{1,4}|fragment:[A-Za-z0-9])" if allow_fragments else r"[A-Za-z0-9_]{1,4}", value))
    for end, choices in (("n_terminal", N_TERMINALS), ("c_terminal", C_TERMINALS)):
        value = result[end]
        if isinstance(value, str) and "=" in value:
            for item in value.split(","):
                pair = item.split("=")
                if len(pair) != 2 or not valid_selector(pair[0]):
                    raise ToolError(key="terminal.mapping_invalid", next_step="molsysforge build -h")
                if pair[1] not in choices:
                    raise ToolError(key="terminal.patch_invalid", params={"end": "N" if end == "n_terminal" else "C",
                                    "choices": ", ".join(choices)}, next_step="molsysforge build -h")
                previous = chains.setdefault(pair[0], {})
                if not isinstance(previous, dict) or end in previous:
                    raise ToolError(key="terminal.mapping_invalid", next_step="molsysforge build -h")
                previous[end] = pair[1]
            result[end] = "NTER" if end == "n_terminal" else "CTER"
        elif not isinstance(value, str) or value not in choices:
            raise ToolError(key="terminal.patch_invalid", params={"end": "N" if end == "n_terminal" else "C",
                            "choices": ", ".join(choices)}, next_step="molsysforge build -h")
    for chain, patches in chains.items():
        if (not valid_selector(chain)
                or not isinstance(patches, dict) or not patches or set(patches) - {"n_terminal", "c_terminal"}):
            raise ToolError(key="terminal.mapping_invalid", next_step="molsysforge build -h")
        for end, value in patches.items():
            choices = N_TERMINALS if end == "n_terminal" else C_TERMINALS
            if not isinstance(value, str) or value not in choices:
                raise ToolError(key="terminal.patch_invalid", params={"end": "N" if end == "n_terminal" else "C",
                                "choices": ", ".join(choices)}, next_step="molsysforge build -h")
    if chains:
        result["terminals"] = chains
    return result


def validate_model_options(membrane, ions, preparation, *, ligand_resname="LIG", hydrogens="add_missing", allow_fragments=False,
                           builder="api", simulation=None):
    """Validate options before creating task directories or preparing structures.

    ``builder="web"`` applies the same membrane/ion/simulation rules as a
    ``builder: web`` YAML file and adds the normalized ``builder`` and ``simulation``.
    """
    if hydrogens not in ("preserve", "add_missing") or not re.fullmatch(r"[A-Z][A-Z0-9]{0,2}", str(ligand_resname)):
        raise ToolError(key="build.input_options_invalid", next_step="molsysforge build -h")
    if builder not in BUILDERS or builder == "api" and simulation is not None:
        raise ToolError(key="config.builder", next_step="molsysforge build -h")
    config = {"ligand_resname": ligand_resname, "membrane": membrane, "ions": ions,
              "preparation": validate_preparation(preparation, allow_fragments=allow_fragments)}
    if builder == "web":
        config["membrane"], config["ions"], config["simulation"] = validate_web_model(membrane, ions, simulation or {})
        config["builder"] = "web"
        return config
    normalized = api_config(config, None)
    config.update(membrane=normalized["membrane"], ions=normalized["ions"])
    return config


BUILDERS = ("api", "web")
WEB_ONLY = {"membrane": ("size", "length_A"), "ions": ("placement",)}


def validate_web_model(membrane, ions, simulation):
    """Membrane, ion and step-6 options of the website Membrane Builder (``builder: web``).

    ``membrane.size`` must be explicit because it decides what the numbers in
    ``upper``/``lower`` mean: lipid counts per leaflet, or ratios scaled to
    ``length_A``. Unset simulation options keep the website's own defaults,
    except that GROMACS files are always requested for final validation.
    """
    from molsysforge.remote import membrane_steps as steps
    help_step = "molsysforge build -h"
    membrane = mapping(membrane, ["upper", "lower", "size", "length_A", "water_padding_A", "allow_unknown_lipids", "margin_A"], "membrane")
    if "margin_A" in membrane:
        raise ToolError(key="config.api_only", params={"name": "membrane.margin_A"}, next_step=help_step)
    allow_unknown = membrane.get("allow_unknown_lipids", False)
    if type(allow_unknown) is not bool:
        raise ToolError(key="config.unknown_lipid_flag", next_step=help_step)
    size = membrane.get("size")
    if size not in ("counts", "length"):
        raise ToolError(key="config.membrane_size", next_step=help_step)
    result = {"size": size, "upper": composition(membrane.get("upper"), allow_unknown=allow_unknown),
              "lower": composition(membrane.get("lower"), allow_unknown=allow_unknown),
              "water_padding_A": number(membrane.get("water_padding_A", 22.5), "water_padding_A", positive=True)}
    if allow_unknown:
        result["allow_unknown_lipids"] = True
    if size == "counts":
        if "length_A" in membrane:
            raise ToolError(key="config.length_required", next_step=help_step)
        for leaflet in ("upper", "lower"):
            for _, amount in steps.parse_composition(result[leaflet]):
                if not amount.is_integer():
                    raise ToolError(key="config.lipid_count_integer", params={"value": result[leaflet]}, next_step=help_step)
    else:
        if "length_A" not in membrane:
            raise ToolError(key="config.length_required", next_step=help_step)
        result["length_A"] = number(membrane["length_A"], "length_A", positive=True)
    ions = mapping(ions if ions is not None else {}, ["type", "concentration_M", "placement"], "ions")
    salt = ions.get("type", "KCl")
    if salt not in steps.SALTS:
        raise ToolError(key="config.web_salt", params={"choices": ", ".join(steps.SALTS)}, next_step=help_step)
    placement = ions.get("placement", "distance")
    if placement not in steps.ION_PLACEMENT:
        raise ToolError(key="config.ion_placement", next_step=help_step)
    ions = {"type": salt, "concentration_M": number(ions.get("concentration_M", 0.15), "concentration_M"),
            "placement": placement}
    simulation = mapping(simulation if simulation is not None else {},
                         ["force_field", "engines", "hmr", "wyf", "temperature_K", "ensemble", "surface_tension",
                          "charmm_minimization"], "simulation")

    def choice(name, value, choices):
        if not isinstance(value, str) or value not in choices:
            raise ToolError(key="config.simulation_value", params={"name": name, "choices": ", ".join(choices)},
                            next_step=help_step)
        return value

    def flag(name, default):
        value = simulation.get(name, default)
        if type(value) is not bool:
            raise ToolError(key="config.simulation_value", params={"name": name, "choices": "true, false"},
                            next_step=help_step)
        return value
    engines = simulation.get("engines", ["gromacs"])
    if not isinstance(engines, list) or len(set(map(str, engines))) != len(engines):
        raise ToolError(key="config.simulation_value", params={"name": "engines", "choices": ", ".join(steps.ENGINES)},
                        next_step=help_step)
    engines = [choice("engines", name, tuple(steps.ENGINES)) for name in engines]
    if "gromacs" not in engines:
        raise ToolError(key="config.engines_gromacs", next_step=help_step)
    result_simulation = {
        "force_field": choice("force_field", simulation.get("force_field", "c36m"), tuple(steps.FORCE_FIELDS)),
        "engines": engines, "hmr": flag("hmr", False), "wyf": flag("wyf", False),
        "temperature_K": number(simulation.get("temperature_K", 303.15), "temperature_K", positive=True),
        "ensemble": choice("ensemble", simulation.get("ensemble", "npt"), steps.ENSEMBLES),
        "charmm_minimization": flag("charmm_minimization", True)}
    if result_simulation["ensemble"] == "npgt":
        result_simulation["surface_tension"] = number(simulation.get("surface_tension", 0), "surface_tension")
    elif "surface_tension" in simulation:
        raise ToolError(key="config.simulation_value", params={"name": "surface_tension", "choices": "ensemble: npgt"},
                        next_step=help_step)
    return result, ions, result_simulation


def validate_terminal_residues(preparation, predictions):
    """Reject explicit Gly/Pro patches on the wrong residue before uploading."""
    terminals = preparation.get("terminals", {})
    matched = set()
    for entry in predictions:
        chain = entry["chain"]
        aliases = {name for name in (chain, chain[-1:]) if name in terminals}
        if len(aliases) > 1:
            raise ToolError(key="terminal.alias_conflict", params={"chain": chain}, next_step="molsysforge build -h")
        matched.update(aliases)
        key = chain if chain in terminals else chain[-1:]
        patch = terminals.get(key, {}).get("n_terminal", preparation["n_terminal"])
        residue = entry["first_resname"].upper()
        if patch in ("GLYP", "PROP") and residue != {"GLYP": "GLY", "PROP": "PRO"}[patch]:
            raise ToolError(key="terminal.residue_mismatch", params={"chain": chain, "residue": residue, "patch": patch},
                            next_step="molsysforge build -h")
    if predictions and set(terminals) - matched:
        raise ToolError(key="terminal.chain_missing_local", params={"chains": ", ".join(sorted(set(terminals) - matched))},
                        next_step="molsysforge build -h")


def load_build_config(path):
    try:
        return _load_build_config(path)
    except ToolError as error:
        bind_config_error(error, path)
        raise


def _load_build_config(path):
    path = Path(path).expanduser()
    context = {"path": str(path), "cwd": str(Path.cwd())}
    try:
        from ..store.paths import decode
        raw = decode(path, yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader))
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        raise ToolError("Invalid build YAML.", key="config.yaml", params={
            "path": str(path), "line": mark.line + 1 if mark else 1,
            "column": mark.column + 1 if mark else 1}) from None
    except UnicodeError:
        raise ToolError("Invalid build YAML.", key="config.encoding", params={"path": str(path)}) from None
    except FileNotFoundError:
        raise ToolError(key="config.missing", params=context, next_step="curl -fL https://raw.githubusercontent.com/X0bang/molsysforge/main/examples/default-build.yaml -o default-build.yaml") from None
    except PermissionError:
        raise ToolError(key="config.permission", params=context, next_step=shlex.join(["ls", "-ld", str(path.absolute()), str(path.absolute().parent)])) from None
    except IsADirectoryError:
        raise ToolError(key="config.directory", params=context, next_step=shlex.join(["ls", "-l", str(path.absolute())])) from None
    except OSError:
        raise ToolError(key="config.unreadable", params=context, next_step=shlex.join(["ls", "-ld", str(path.absolute())])) from None
    raw = mapping(raw, ["version", "protein", "ligand", "ligand_resname", "ligand_hydrogens", "ligand_smiles",
                        "preparation", "membrane", "ions", "input_options", "builder", "simulation"], "build configuration")
    if type(raw.get("version")) is not int or raw["version"] != 2:
        raise ToolError(key="config.version_two")
    result = dict(raw)
    if 'ligand_smiles' in raw and (not isinstance(raw['ligand_smiles'], str) or not raw['ligand_smiles'].strip()):
        raise ToolError(key='input.pdbqt_definition', next_step='molsysforge build -h')
    if "input_options" in raw:
        from ..chem.residues import validate_input_options
        result["input_options"] = validate_input_options(raw["input_options"])
    for key in ("protein", "ligand"):
        value = raw.get(key)
        if not isinstance(value, str) or not value:
            raise ToolError(key="config.source_required", params={"name": key})
        result[key] = str((path.parent / value).resolve())
        if not Path(result[key]).is_file():
            raise ToolError(f"The configured {key} file does not exist.", key="config.source_missing",
                            params={"name": key, "path": result[key]})
    if 'ligand_smiles' in result and Path(result['ligand']).suffix.lower() != '.pdbqt':
        raise ToolError(key='input.ligand_competing_definition', next_step='molsysforge build -h')
    result["ligand_resname"] = raw.get("ligand_resname", "LIG")
    if (not isinstance(result["ligand_resname"], str)
            or not re.fullmatch(r"[A-Z][A-Z0-9]{0,2}", result["ligand_resname"])):
        raise ToolError(key="config.ligand_resname")
    result["ligand_hydrogens"] = raw.get("ligand_hydrogens", "preserve")
    if not isinstance(result["ligand_hydrogens"], str) or result["ligand_hydrogens"] not in ("preserve", "add_missing"):
        raise ToolError(key="config.ligand_hydrogens")
    result["preparation"] = validate_preparation(raw.get("preparation", {}),
        allow_fragments=result.get("input_options", {}).get("split_chain_breaks", False))
    builder = raw.get("builder", "api")
    if builder not in BUILDERS:
        raise ToolError(key="config.builder", next_step="molsysforge build -h")
    if builder == "web":
        result["builder"] = "web"
        result["membrane"], result["ions"], result["simulation"] = validate_web_model(
            raw.get("membrane"), raw.get("ions"), raw.get("simulation"))
        return result
    for section, names in WEB_ONLY.items():
        for name in names:
            if isinstance(raw.get(section), dict) and name in raw[section]:
                raise ToolError(key="config.web_only", params={"name": f"{section}.{name}"}, next_step="molsysforge build -h")
    if "simulation" in raw:
        raise ToolError(key="config.web_only", params={"name": "simulation"}, next_step="molsysforge build -h")
    # Reuse the tested membrane/ion validators without treating a dummy job as
    # evidence of remote preparation. A real ID is supplied only after step 3.
    normalized = api_config(result, None)
    result["membrane"], result["ions"] = normalized["membrane"], normalized["ions"]
    return result


def api_config(config, source_job_id, input_pdb=None, *, existing=False):
    return validate_config({
        "version": 1, "source_job_id": source_job_id, "input_pdb": input_pdb,
        "expected_ligands": [config["ligand_resname"]],
        "preparation": {"ligand_parameters_ready": source_job_id is not None,
                        "orientation": config["preparation"]["orientation"]},
        "membrane": config.get("membrane"), "ions": config.get("ions", {}),
    }, existing=existing)
