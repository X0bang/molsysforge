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
        config["membrane"], config["ions"], config["simulation"] = validate_web_model(
            membrane, ions, simulation or {}, config["preparation"]["orientation"])
        config["builder"] = "web"
        return config
    normalized = api_config(config, None)
    config.update(membrane=normalized["membrane"], ions=normalized["ions"])
    return config


BUILDERS = ("api", "web")
WEB_ONLY = {"membrane": ("size", "length_A", "method", "check_penetration", "orientation", "box", "hydration_number",
                         "protein_projection", "optimized_dag_charges", "optimized_tag_charges", "lipid_areas"),
            "ions": ("placement", "salts")}


def _web_ions(raw, help_step):
    """ions of builder: web: one basic salt (type, concentration_M) or several rows (salts)."""
    from molsysforge.chem.ions import CATALOG, SIMPLE_SALTS
    from molsysforge.remote import membrane_steps as steps
    ions = mapping(raw if raw is not None else {}, ["type", "concentration_M", "placement", "salts"], "ions")
    placement = ions.get("placement", "distance")
    if placement not in steps.ION_PLACEMENT:
        raise ToolError(key="config.ion_placement", next_step=help_step)
    if "salts" not in ions:
        salt = ions.get("type", "KCl")
        if salt not in SIMPLE_SALTS:
            raise ToolError(key="config.web_salt", params={"choices": ", ".join(SIMPLE_SALTS)}, next_step=help_step)
        return {"type": salt, "concentration_M": number(ions.get("concentration_M", 0.15), "concentration_M"),
                "placement": placement}
    if "type" in ions or "concentration_M" in ions:
        raise ToolError(key="config.web_salts_conflict", next_step=help_step)
    if not isinstance(ions["salts"], list) or not ions["salts"]:
        raise ToolError(key="config.salt_row", params={"index": 1}, next_step=help_step)
    rows, seen = [], set()
    for index, raw_row in enumerate(ions["salts"], 1):
        row = mapping(raw_row, ["type", "cation", "anion", "concentration_M", "neutralizing"], f"ions.salts[{index}]")
        if "type" in row:
            if "cation" in row or "anion" in row or row["type"] not in SIMPLE_SALTS:
                raise ToolError(key="config.salt_row", params={"index": index}, next_step=help_step)
            cation, anion = SIMPLE_SALTS[row["type"]]
        else:
            cation, anion = row.get("cation"), row.get("anion")
            for name, sign in ((cation, 1), (anion, -1)):
                if not isinstance(name, str) or CATALOG.get(name, 0) * sign <= 0:
                    raise ToolError(key="config.salt_cation" if sign > 0 else "config.salt_anion",
                                    params={"index": index, "name": str(name)}, next_step=help_step)
        if "concentration_M" not in row:
            raise ToolError(key="config.salt_row", params={"index": index}, next_step=help_step)
        neutralizing = row.get("neutralizing", False)
        if type(neutralizing) is not bool:
            raise ToolError(key="config.web_flag", params={"name": f"ions.salts[{index}].neutralizing"}, next_step=help_step)
        if (cation, anion) in seen:
            raise ToolError(key="config.salt_duplicate", params={"salt": f"{cation}:{anion}"}, next_step=help_step)
        seen.add((cation, anion))
        rows.append({"cation": cation, "anion": anion, "neutralizing": neutralizing,
                     "concentration_M": number(row["concentration_M"], "concentration_M")})
    marked = [row for row in rows if row["neutralizing"]]
    if len(marked) > 1:
        raise ToolError(key="config.salt_neutralizing", next_step=help_step)
    if not marked:
        rows[0]["neutralizing"] = True  # the website neutralizes with the first row by default
    return {"placement": placement, "salts": rows}


def _web_membrane_extras(raw, result, help_step):
    """Step-2 orientation details and step-3 size options of builder: web (recorded only when set)."""
    from molsysforge.remote import membrane_steps as steps
    extras = {}
    if "orientation" in raw:
        extras["orientation"] = _web_orientation(raw["orientation"], help_step)
    box = raw.get("box", "rectangular")
    if box not in steps.BOX_TYPES:
        raise ToolError(key="config.web_choice", params={"name": "membrane.box", "choices": ", ".join(steps.BOX_TYPES)},
                        next_step=help_step)
    if box != "rectangular":
        extras["box"] = box
    if "hydration_number" in raw:
        if "water_padding_A" in raw:
            raise ToolError(key="config.water_conflict", next_step=help_step)
        value = raw["hydration_number"]
        if type(value) is not int or value < 10:
            raise ToolError(key="config.hydration_number", next_step=help_step)
        extras["hydration_number"] = value
        result.pop("water_padding_A")  # Z is set by the hydration number instead
    projection = raw.get("protein_projection", [])
    if (not isinstance(projection, list) or len(set(map(str, projection))) != len(projection)
            or any(side not in ("upper", "lower") for side in projection)):
        raise ToolError(key="config.web_choice", params={"name": "membrane.protein_projection", "choices": "[upper, lower]"},
                        next_step=help_step)
    if projection:
        extras["protein_projection"] = [side for side in ("upper", "lower") if side in projection]
    for name in ("optimized_dag_charges", "optimized_tag_charges"):
        value = raw.get(name, False)
        if type(value) is not bool:
            raise ToolError(key="config.web_flag", params={"name": "membrane." + name}, next_step=help_step)
        if value:
            extras[name] = True
    areas = raw.get("lipid_areas", {})
    names = {name for leaflet in ("upper", "lower") for name, _ in steps.parse_composition(result[leaflet])}
    if not isinstance(areas, dict):
        raise ToolError(key="config.lipid_area", params={"name": "?"}, next_step=help_step)
    clean = {}
    for name, value in areas.items():
        if name not in names or isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < 1000:
            raise ToolError(key="config.lipid_area", params={"name": str(name)}, next_step=help_step)
        clean[name] = value
    if clean:
        extras["lipid_areas"] = dict(sorted(clean.items()))
    return extras


def _web_orientation(raw, help_step):
    """membrane.orientation: the step-2 alignment method and positioning adjustments."""
    from molsysforge.remote import membrane_steps as steps
    raw = mapping(raw, ["method", "vector", "ppm_chains", "rotate_x_deg", "rotate_y_deg", "translate_z_A", "flip",
                        "pore_water", "pore_radius_A"], "membrane.orientation")
    result = {}
    method = raw.get("method")
    if method is not None:
        if method not in steps.ALIGN_METHODS:
            raise ToolError(key="config.web_choice", params={"name": "membrane.orientation.method",
                            "choices": ", ".join(steps.ALIGN_METHODS)}, next_step=help_step)
        result["method"] = method
    vector = raw.get("vector")
    if (vector is None) != (method != "vector"):
        raise ToolError(key="config.align_vector", next_step=help_step)
    if vector is not None:
        residues = []
        for item in vector if isinstance(vector, list) and len(vector) == 2 else [None]:
            match = re.fullmatch(r"([A-Za-z0-9]{1,4}):(-?\d+[A-Za-z]?)", str(item)) if isinstance(item, str) else None
            if not match:
                raise ToolError(key="config.align_vector", next_step=help_step)
            residues.append(f"{match[1]}:{match[2]}")
        if residues[0] == residues[1]:
            raise ToolError(key="config.align_vector", next_step=help_step)
        result["vector"] = residues
    chains = raw.get("ppm_chains")
    if chains is not None:
        if (not isinstance(chains, list) or not chains or len(set(map(str, chains))) != len(chains)
                or any(not isinstance(chain, str) or not re.fullmatch(r"[A-Za-z0-9]{1,4}", chain) for chain in chains)):
            raise ToolError(key="config.web_choice", params={"name": "membrane.orientation.ppm_chains",
                            "choices": "[PROA, ...]"}, next_step=help_step)
        if method is not None:
            raise ToolError(key="config.ppm_chains_method", next_step=help_step)
        result["ppm_chains"] = list(chains)
    for name in ("rotate_x_deg", "rotate_y_deg", "translate_z_A"):
        if name in raw:
            value = raw[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not -1000 < value < 1000:
                raise ToolError(key="config.web_number", params={"name": "membrane.orientation." + name}, next_step=help_step)
            result[name] = value
    flip = raw.get("flip", False)
    if type(flip) is not bool:
        raise ToolError(key="config.web_flag", params={"name": "membrane.orientation.flip"}, next_step=help_step)
    if flip:
        result["flip"] = True
    pore = raw.get("pore_water")
    if pore is not None:
        if pore not in ("protein", "cylinder"):
            raise ToolError(key="config.web_choice", params={"name": "membrane.orientation.pore_water",
                            "choices": "protein, cylinder"}, next_step=help_step)
        result["pore_water"] = pore
    if (pore == "cylinder") != ("pore_radius_A" in raw):
        raise ToolError(key="config.pore_radius", next_step=help_step)
    if pore == "cylinder":
        result["pore_radius_A"] = number(raw["pore_radius_A"], "pore_radius_A", positive=True)
    return result


def _amber(raw, engines, help_step):
    """simulation.amber: the page's AMBER force-field choices, with its engine limits."""
    from molsysforge.remote import membrane_steps as steps
    raw = mapping(raw if raw is not None else {}, [*steps.AMBER_CHOICES, "ion_12_6_4"], "simulation.amber")
    result = {}
    for key, choices in steps.AMBER_CHOICES.items():
        # The page switches the water model with the protein force field (FF14SB: TIP3P).
        default = ("OPC" if result["protein"] == "FF19SB" else "TIP3P") if key == "water" else choices[0]
        value = raw.get(key, default)
        if not isinstance(value, str) or value not in choices:
            raise ToolError(key="config.simulation_value", params={"name": "amber." + key, "choices": ", ".join(choices)},
                            next_step=help_step)
        result[key] = value
    if result["ligand"] == "OpenFF":
        raise ToolError(key="config.amber_openff", next_step=help_step)
    flag = raw.get("ion_12_6_4", False)
    if type(flag) is not bool:
        raise ToolError(key="config.web_flag", params={"name": "simulation.amber.ion_12_6_4"}, next_step=help_step)
    result["ion_12_6_4"] = flag
    allowed = [name for name in steps.AMBER_ENGINES
               if not (result["protein"] == "FF19SB" and name in steps.FF19SB_EXCLUDED)]
    if "amber" not in engines:
        # Step 6 is confirmed by the AMBER engine's files (no CHARMM inputs are written).
        raise ToolError(key="config.amber_engine", next_step=help_step)
    if set(engines) - set(allowed):
        raise ToolError(key="config.engines_force_field", params={
            "option": "force_field: amber, protein: " + result["protein"], "choices": ", ".join(allowed)}, next_step=help_step)
    return result


def validate_web_model(membrane, ions, simulation, orientation="ppm"):
    """Membrane, ion and step-6 options of the website Membrane Builder (``builder: web``).

    ``membrane.size`` must be explicit because it decides what the numbers in
    ``upper``/``lower`` mean: lipid counts per leaflet, or ratios scaled to
    ``length_A``. Unset simulation options keep the website's own defaults,
    except that GROMACS files are always requested for final validation.
    """
    from molsysforge.remote import membrane_steps as steps
    help_step = "molsysforge build -h"
    membrane = mapping(membrane, ["upper", "lower", "size", "length_A", "water_padding_A", "allow_unknown_lipids", "margin_A",
                                  "method", "check_penetration", "orientation", "box", "hydration_number", "protein_projection",
                                  "optimized_dag_charges", "optimized_tag_charges", "lipid_areas"], "membrane")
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
    # Step-4 choices are recorded only when they differ from the website default.
    method = membrane.get("method", "replacement")
    if method not in steps.LIPID_METHODS:
        raise ToolError(key="config.lipid_method", next_step=help_step)
    if method != "replacement":
        result["method"] = method
    penetration = membrane.get("check_penetration", True)
    if type(penetration) is not bool:
        raise ToolError(key="config.web_flag", params={"name": "membrane.check_penetration"}, next_step=help_step)
    if not penetration:
        result["check_penetration"] = False
    result.update(_web_membrane_extras(membrane, result, help_step))
    if "ppm_chains" in result.get("orientation", {}) and orientation != "ppm":
        raise ToolError(key="config.ppm_chains_method", next_step=help_step)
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
    ions = _web_ions(ions, help_step)
    simulation = mapping(simulation if simulation is not None else {},
                         ["force_field", "engines", "hmr", "wyf", "temperature_K", "ensemble", "surface_tension",
                          "charmm_minimization", "amber", "multisite_calcium", "charmm_p21", "charmm_domdec", "pme_grid"],
                         "simulation")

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
    amber = result_simulation["force_field"] == "amber"
    for name in ("multisite_calcium", "charmm_p21", "charmm_domdec"):
        if flag(name, False):
            if amber:
                raise ToolError(key="config.charmm_only", params={"name": "simulation." + name}, next_step=help_step)
            result_simulation[name] = True
    if amber:
        if result_simulation["wyf"]:
            raise ToolError(key="config.charmm_only", params={"name": "simulation.wyf"}, next_step=help_step)
        result_simulation["amber"] = _amber(simulation.get("amber"), engines, help_step)
    elif "amber" in simulation:
        raise ToolError(key="config.simulation_value", params={"name": "amber", "choices": "force_field: amber"},
                        next_step=help_step)
    if result.get("box") == "hexagonal" and set(engines) - set(steps.HEXAGONAL_ENGINES):
        raise ToolError(key="config.engines_force_field", params={
            "option": "box: hexagonal", "choices": ", ".join(steps.HEXAGONAL_ENGINES)}, next_step=help_step)
    if result_simulation.get("multisite_calcium"):
        from molsysforge.chem.ions import salt_rows
        if not any(row["cation"] == "CAL" for row in salt_rows(ions)):
            raise ToolError(key="config.multisite_calcium_needs_calcium", next_step=help_step)
        if set(engines) - set(steps.MULTISITE_CALCIUM_ENGINES):
            raise ToolError(key="config.engines_force_field", params={
                "option": "multisite_calcium", "choices": ", ".join(steps.MULTISITE_CALCIUM_ENGINES)}, next_step=help_step)
    grid = simulation.get("pme_grid", "auto")
    if grid != "auto" and amber:
        raise ToolError(key="config.charmm_only", params={"name": "simulation.pme_grid"}, next_step=help_step)
    if grid != "auto":
        if (not isinstance(grid, list) or len(grid) != 3
                or any(type(value) is not int or value <= 0 for value in grid)):
            raise ToolError(key="config.pme_grid", next_step=help_step)
        result_simulation["pme_grid"] = list(grid)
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
            raw.get("membrane"), raw.get("ions"), raw.get("simulation"), result["preparation"]["orientation"])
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
