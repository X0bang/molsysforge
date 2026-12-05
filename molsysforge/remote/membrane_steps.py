"""Field translators for the Membrane Builder (Bilayer) website steps 2-6.

Each translator reads the server-rendered form of one step and returns the
overrides to submit with it. A translator only sets controls that the page
actually offers and refuses to continue when one is missing, so a changed
website stops the build instead of receiving invented fields. No network I/O.

Field names were recorded from the live website on 2026-12-02 (Membrane
Builder > Bilayer Builder, heterogeneous lipids).
"""

import json
import re
from urllib.parse import parse_qs, urlparse

from molsysforge.chem.ions import CATALOG, formula_values, salt_rows, submission_order
from molsysforge.store.auth import ToolError

# Step 2 align_option: 1 keep PDB orientation, 2 first principal axis along Z,
# 3 a vector between two residues along Z, 4 run PPM 2.0.
ALIGN_OPTIONS = {"prepared": "1", "principal_axis": "2", "vector": "3", "ppm": "4"}
ALIGN_METHODS = ("principal_axis", "vector")  # membrane.orientation.method; ppm/prepared come from preparation
BOX_TYPES = ("rectangular", "hexagonal")
BOX_VALUES = {"rectangular": "rect", "hexagonal": "hexa"}
HEXAGONAL_ENGINES = ("gromacs", "namd")  # the page: only CHARMM, NAMD and GROMACS support the hexagonal box
ION_PLACEMENT = {"distance": "dist", "monte_carlo": "mc"}
LIPID_METHODS = ("replacement", "insertion")


def is_limited(url):
    """CHARMM-GUI answers with doc=limited while a step of the job is still running.

    The page text speaks of a limit of three simultaneous projects, but the
    redirect was also observed with a single running job. A refused POST did
    not start the step; a refused GET only means the job is busy.
    """
    return parse_qs(urlparse(url or "").query).get("doc") == ["limited"]


def _names(form):
    names = set()
    for field in form.select("input[name], select[name], textarea[name]"):
        names.add(field.get("name"))
    return names


def _require(form, names, step):
    missing = sorted(set(names) - _names(form))
    if missing:
        raise ToolError(f"Membrane Builder {step} form lacks expected controls: {', '.join(missing)}.",
                        key="membrane.form_changed", params={"step": step, "fields": ", ".join(missing)},
                        category="remote_contract")


def _radio_values(form, name):
    return {field.get("value") for field in form.select(f'input[type="radio"][name="{name}"]')
            if not field.has_attr("disabled")}


def _option_values(form, name):
    select = form.select_one(f'select[name="{name}"]')
    return {option.get("value", option.get_text(strip=True)) for option in select.find_all("option")} if select else set()


def step_of(form):
    """The step number the form submits to, from its action URL."""
    query = parse_qs(urlparse(form.get("action") or "").query)
    if query.get("doc") != ["input/membrane.bilayer"] or len(query.get("step", [])) != 1:
        return None
    step = query["step"][0]
    return int(step) if step.isdigit() else None


STAGES = ("orientation", "size", "components", "water_ions", "assemble", "inputs")


def stage_of(form):
    """Which Membrane Builder page a ready form belongs to, or None.

    Step 4 is posted twice: first the lipid build (the page offers the ion
    choices), then the water box and ions (hidden fields only).
    """
    step = step_of(form) if form is not None else None
    if step == 4:
        return "components" if form.select_one('select[name="ion_method"]') else "water_ions"
    return {2: "orientation", 3: "size", 5: "assemble", 6: "inputs"}.get(step)


STAGE_STEP = {"orientation": 2, "size": 3, "components": 4, "water_ions": 4, "assemble": 5, "inputs": 6}

# Files that a stage writes and that its result page links to. The recovery
# page of step N renders even when step N never ran (it then lists only the
# earlier steps' files), so these files, not the next form, prove that a stage
# ran.
STAGE_FILES = {
    "orientation": ("step2_orient.pdb",),
    "size": ("step3_packing.pdb",),
    "components": ("step4_lipid.pdb", "step4_components.str"),
    "water_ions": ("step4.2_waterbox.crd", "step4.3_ion.pdb"),
    "assemble": ("step5_assembly.psf", "step5_assembly.crd", "step5_assembly.pdb"),
    # Step 6 writes CHARMM inputs whatever engines were chosen; engine files are only in the archive.
    "inputs": ("step5_input.out", "step6.1_equilibration.inp", "step7_production.inp"),
}
# With force_field: amber the website writes no CHARMM step-6 inputs; the page lists the
# AMBER engine's amber/*.mdin files instead (seen 2026-12-05; amber is then a required engine).
AMBER_STAGE_FILES = {"inputs": ("step5_input.out", "step6.1_equilibration.mdin", "step7_production.mdin")}


def recovery_params(job_id, step):
    """GET of the page after ``step`` with the next form.

    Not free of side effects: the Job Retriever then records ``step`` as the
    job's step. Request only the step that was last submitted; a step that
    never ran still renders, and step 6 of an unassembled job answers with a
    page that POSTs step 5 from JavaScript.
    """
    return {"doc": "input/membrane.bilayer", "step": str(step), "project": "membrane_bilayer", "jobid": str(job_id)}


# Exact texts that the website puts in its error block on pages that continue
# normally. Anything else in that block still counts as a failure.
NOTICES = ("For this system, insertion method can not be used. Replacement method will be used instead.",)


# Shown in #error_msg by a step's recovery page while that step is still
# running (seen for step 6 on 2026-12-04). It means "poll again", not failure.
RUNNING = "The CHARMM-GUI process is still running. Please reload this page again a few minutes later."


def is_running(html):
    """True when the page's error block holds only the still-running message."""
    from molsysforge.remote.web import soup_for
    texts = [element.get_text(" ", strip=True) for element in soup_for(html).select('[id="error_msg"]')]
    return bool(texts) and all(text == RUNNING for text in texts)


def page_state(html, page_url=None):
    """parse_page_state with the known notices removed; returns (page, notices)."""
    from molsysforge.remote.web import soup_for
    from molsysforge.remote.web_state import parse_page_state
    soup = soup_for(html)
    notices = []
    for element in soup.select('[id="error_msg"]'):
        text = element.get_text(" ", strip=True)
        if text in NOTICES:
            notices.append(text)
            element.decompose()
    page = parse_page_state(str(soup) if notices else html, *([page_url] if page_url else []))
    return page, notices


def stage_ran(artifacts, job_id, stage, *, amber=False):
    """True when every file of ``stage`` is linked from the job's own upload folder."""
    from urllib.parse import urlparse
    prefix = f"/uploaded_pdb/{job_id}/"
    names = {urlparse(url).path.rsplit("/", 1)[-1] for url in artifacts
             if urlparse(url).path.startswith(prefix)}
    return set((AMBER_STAGE_FILES if amber else STAGE_FILES).get(stage, STAGE_FILES[stage])) <= names


def is_auto_submit(html):
    """A page whose script submits a form by itself on load (never to be followed)."""
    return re.search(r"\bdocument\.\w+\.submit\s*\(\s*\)", html) is not None


def next_stage(stage):
    index = STAGES.index(stage)
    return STAGES[index + 1] if index + 1 < len(STAGES) else None


def job_list_entry(html, job_id):
    """Row of the account's Job IDs page (doc=user/jobids) for one job.

    Returns {"step": int | None, "status": "running" | "done" | other} or None
    when the job is not listed. Reading this page submits nothing.
    """
    from molsysforge.remote.web import soup_for
    for row in soup_for(html).find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in row.find_all("td")]
        if len(cells) >= 5 and cells[0] == str(job_id):
            step = int(cells[3]) if cells[3].isdigit() else None
            return {"module": cells[2], "step": step, "status": cells[4].lower()}
    return None


def parse_composition(text):
    """'POPE:POPG=177:76' -> [('POPE', 177.0), ('POPG', 76.0)] (already validated)."""
    names, amounts = (part.split(":") for part in text.split("="))
    return [(name, float(amount)) for name, amount in zip(names, amounts)]


def _page_residues(form):
    """(segid, resid) -> residue name from the step-2 residue list (pick_residue(resid, 'RES', 'SEGID'))."""
    residues = {}
    for cell in form.select('[onclick^="pick_residue"]'):
        match = re.match(r"pick_residue\(\s*'?([^,']+)'?\s*,\s*'([^']*)'\s*,\s*'([^']*)'\s*\)", cell.get("onclick", ""))
        if match:
            residues[(match[3], match[1])] = match[2]
    return residues


def orientation_fields(form, orientation, options=None):
    """Step 2: how the protein is placed relative to the membrane normal.

    ``orientation`` is preparation.orientation (ppm | prepared); ``options`` is
    membrane.orientation: method (principal_axis | vector, replacing it),
    vector, ppm_chains, rotate_x_deg, rotate_y_deg, translate_z_A, flip,
    pore_water (protein | cylinder) and pore_radius_A. Field names were
    recorded from the step-2 page of the CLI runs (2026-12-04).
    """
    options = options or {}
    method = options.get("method", orientation)
    if method not in ALIGN_OPTIONS:
        raise ToolError(key="config.orientation")
    _require(form, ["align_option"], "orientation")
    value = ALIGN_OPTIONS[method]
    if value not in _radio_values(form, "align_option"):
        raise ToolError(f"The website offers no orientation option {value}.", key="membrane.option_missing",
                        params={"step": "orientation", "field": "align_option", "value": value},
                        category="remote_contract")
    fields = {"align_option": value}
    if method == "ppm":
        # PPM runs on the listed protein chains; the page checks them all.
        chains = [field.get("name") for field in form.select('input[type="checkbox"][name^="ppm_chains["]')]
        if not chains:
            raise ToolError("PPM 2.0 lists no protein chains.", key="membrane.form_changed",
                            params={"step": "orientation", "fields": "ppm_chains[...]"}, category="remote_contract")
        wanted = options.get("ppm_chains")
        if wanted is not None:
            missing = sorted(set(wanted) - {name[len("ppm_chains["):-1] for name in chains})
            if missing:
                raise ToolError(key="membrane.chain_unavailable", params={"chains": ", ".join(missing)}, category="remote_contract")
        fields.update({name: "on" if wanted is None or name[len("ppm_chains["):-1] in wanted else [] for name in chains})
    if method == "vector":
        _require(form, [f"align[{i}][{part}]" for i in (0, 1) for part in ("segid", "residue", "resid")], "orientation")
        residues = _page_residues(form)
        for index, item in enumerate(options["vector"]):
            segid, resid = item.split(":")
            if (segid, resid) not in residues:
                raise ToolError(key="membrane.residue_unavailable", params={"residue": item}, category="remote_contract")
            fields.update({f"align[{index}][segid]": segid, f"align[{index}][residue]": residues[(segid, resid)],
                           f"align[{index}][resid]": resid})
    adjustments = (("rotate_x_deg", "rotate_x_checked", "rxdeg"), ("rotate_y_deg", "rotate_y_checked", "rydeg"),
                   ("translate_z_A", "translate_checked", "zdist"))
    for key, checkbox, text in adjustments:
        if key in options:
            _require(form, [checkbox, text], "orientation")
            fields.update({checkbox: "1", text: _number(options[key])})
    if options.get("flip"):
        _require(form, ["flip_checked"], "orientation")
        fields["flip_checked"] = "1"
    pore = options.get("pore_water")
    if pore:
        _require(form, ["fill_checked", "filltype"] + (["crad"] if pore == "cylinder" else []), "orientation")
        value = {"protein": "rot", "cylinder": "cyl"}[pore]
        if value not in _radio_values(form, "filltype"):
            raise ToolError(key="membrane.option_missing", params={"step": "orientation", "field": "filltype", "value": value},
                            category="remote_contract")
        fields.update({"fill_checked": "1", "filltype": value})
        if pore == "cylinder":
            fields["crad"] = _number(options["pore_radius_A"])
    return fields


def _lipid_key(name):
    return name.lower()


def size_fields(form, membrane):
    """Step 3: lipid composition, box size and water thickness.

    With ``size: counts`` the numbers in upper/lower are lipid counts per
    leaflet; with ``size: length`` they are ratios and ``length_A`` is the
    initial X (= Y) length that the website adjusts to the composition.
    """
    _require(form, ["lipid_option", "hetero_xy_option", "hetero_z_option", "hetero_wdist", "hetero_boxtype"], "size")
    mode = membrane.get("size", "counts")
    box = BOX_VALUES[membrane.get("box", "rectangular")]
    fields = {"lipid_option": "hetero", "hetero_boxtype": box}
    if "hydration_number" in membrane:
        _require(form, ["hetero_nhydration"], "size")
        if "nhydration" not in _radio_values(form, "hetero_z_option"):
            raise ToolError(key="membrane.option_missing", params={"step": "size", "field": "hetero_z_option", "value": "nhydration"},
                            category="remote_contract")
        fields.update(hetero_z_option="nhydration", hetero_nhydration=str(membrane["hydration_number"]))
    else:
        fields.update(hetero_z_option="wdist", hetero_wdist=_number(membrane["water_padding_A"]))
    for side in ("upper", "lower"):
        control = f"prot_projection_{side}"
        if side in membrane.get("protein_projection", []):
            _require(form, [control], "size")
            fields[control] = "on"
    for key, control in (("optimized_dag_charges", "optimized_dag"), ("optimized_tag_charges", "optimized_tag")):
        if membrane.get(key):
            _require(form, [control], "size")
            fields[control] = "on"
    for name, area in membrane.get("lipid_areas", {}).items():
        key = _lipid_key(name)
        for kind in ("ratio", "number"):
            control = f"lipid_{kind}[area][{key}]"
            if control not in _names(form):
                raise ToolError(key="membrane.lipid_unavailable", params={"names": name.upper()}, category="remote_contract")
            fields[control] = _number(area)
    if mode == "counts":
        fields["hetero_xy_option"] = "nlipid"
        if "hetero_xvsy" in _names(form):
            fields["hetero_xvsy"] = "1"
    else:
        fields.update(hetero_xy_option="ratio", hetero_lx=_number(membrane["length_A"]))
    if box not in _option_values(form, "hetero_boxtype"):
        raise ToolError(key="membrane.option_missing", params={"step": "size", "field": "hetero_boxtype", "value": box},
                        category="remote_contract")
    expected = []
    for leaflet in ("upper", "lower"):
        for name, amount in parse_composition(membrane[leaflet]):
            key = _lipid_key(name)
            expected += [f"lipid_ratio[{leaflet}][{key}]", f"lipid_number[{leaflet}][{key}]"]
            if mode == "counts":
                if amount != int(amount):
                    raise ToolError(key="membrane.count_integer", params={"name": name, "value": amount})
                fields[f"lipid_number[{leaflet}][{key}]"] = str(int(amount))
                fields[f"lipid_ratio[{leaflet}][{key}]"] = str(int(amount))
            else:
                fields[f"lipid_ratio[{leaflet}][{key}]"] = _number(amount)
    missing = sorted(set(expected) - _names(form))
    if missing:
        names = sorted({re.search(r"\]\[([^\]]+)\]$", item).group(1).upper() for item in missing})
        raise ToolError(f"The website lipid list has no {', '.join(names)}.", key="membrane.lipid_unavailable",
                        params={"names": ", ".join(names)}, category="remote_contract")
    return fields


# The page's "Show the system info" calculator (calculate_size()). Not a modeling
# step: it only answers lipid counts for a box length, in an X-JSON header.
SIZE_CALCULATOR = "?doc=input/membrane.bilayer.size"
_LIPID_AMOUNT = re.compile(r"lipid_(?:ratio|number)\[(?:upper|lower)\]\[([^\]]+)\]$")
_LIPID_INPUT = re.compile(r"\[(?:upper|lower|area|name)\]")


def _parse_int(value):
    """JavaScript parseInt() for the decimal strings these fields hold; None for NaN."""
    match = re.match(r"\s*([+-]?\d+)", str(value))
    return int(match.group(1)) if match else None


def size_calculation_pairs(pairs):
    """What calculate_size() posts: the form minus rows of unselected lipids, plus area_updated.

    Mirrors the page's filter_nonempty_lipids(): a lipid is selected when any of
    its upper/lower ratio or number fields parses to a nonzero integer.
    """
    selected = {match.group(1) for key, value in pairs
                for match in [_LIPID_AMOUNT.search(key)] if match and _parse_int(value)}
    kept = [(key, value) for key, value in pairs
            if not _LIPID_INPUT.search(key) or re.search(r"\[([^\]]*)\]$", key).group(1) in selected]
    return kept + [("area_updated", "size")]


def size_from_calculation(header, membrane):
    """Step-3 fields that getResponse() writes after a calculation in ratio (box length) mode.

    The website builds from lipid_number, so without these the step fails with
    "The number of lipid is too small" (seen on 2026-12-04).
    """
    import json
    try:
        data = json.loads(header)
        upper, lower, area = data["upper"], data["lower"], data["area"]
        counts = {leaflet: {key: int(value) for key, value in side.items()} for leaflet, side in (("upper", upper), ("lower", lower))}
    except (TypeError, ValueError, KeyError, AttributeError):
        raise ToolError(key="membrane.size_calculation", params={"reason": "unreadable"}, category="remote_contract") from None
    if type(data.get("valid")) is not bool:
        raise ToolError(key="membrane.size_calculation", params={"reason": "unreadable"}, category="remote_contract")
    # valid=false is the page's "issue on system size calculation" prompt, which a
    # person may accept (seen live: "The lowerleaflet can have more lipids"). The
    # caller proceeds like that person and records the warning for review.
    fields = {}
    for leaflet in ("upper", "lower"):
        requested = {_lipid_key(name): amount for name, amount in parse_composition(membrane[leaflet])}
        got = {key: value for key, value in counts[leaflet].items() if value}
        if set(got) != set(requested) or any(value < 0 for value in counts[leaflet].values()):
            raise ToolError(key="membrane.size_calculation", params={"reason": leaflet}, category="remote_contract")
        for key, amount in requested.items():
            fields[f"lipid_number[{leaflet}][{key}]"] = str(counts[leaflet][key])
            fields[f"lipid_ratio[{leaflet}][{key}]"] = str(max(0, _parse_int(_number(amount)) or 0))
    for key, value in area.items():
        fields[f"lipid_ratio[area][{key}]"] = fields[f"lipid_number[area][{key}]"] = str(value)
    return fields, {**counts, "valid": data["valid"]}


def size_calculation_message(html):
    """The calculator's free-text remark after its result table, if any."""
    from molsysforge.remote.web import soup_for
    soup = soup_for(html)
    for table in soup.find_all("table"):
        table.decompose()
    text = " ".join(soup.get_text(" ", strip=True).replace("\xa0", " ").split())
    text = re.sub(r"^Calculated (?:Number of Lipids|XY System Size):\s*", "", text)
    return re.sub(r"Calculated XY System Size:\s*", "", text).strip()[:500]


def page_ion_catalog(html):
    """The step-4 page's own ion list (``var all_ions``): residue name -> charge, or None."""
    match = re.search(r"var\s+all_ions\s*=\s*(\{.*?\});\s*$", html, re.M)
    if not match:
        return None
    try:
        return {name: int(entry["charge"]) for name, entry in json.loads(match.group(1)).items()}
    except (ValueError, TypeError, KeyError):
        return None


def component_fields(form, ions, membrane=None, catalog=None):
    """Step 4 (first page): lipid packing method, penetration check and the ion rows.

    The lipid penetration check is always sent on: the page checks it and its
    checkbox cannot be unchecked in a browser (onclick returns false).

    The server-rendered form holds only a template ion row (cations[]=none,
    anions[]=none); the browser's JavaScript adds one row per salt, each with a
    custom_ion_type[] JSON, its cation and anion menus, a concentration and a
    neutralizing radio whose index the page keeps in neutral_index (recorded
    2026-12-02; the row script is ions_widget.js). The website neutralizes with
    the first row regardless, so the neutralizing salt is posted first
    (chem.ions.submission_order). ``catalog`` is the page's
    ion list (page_ion_catalog); every requested ion must be in it with the
    charge this version knows.
    """
    membrane = membrane or {}
    _require(form, ["method", "check_penetration", "ion_checked", "ion_method", "cations[]", "anions[]",
                    "nion_calc", "neutral_index"], "components")
    method = membrane.get("method", "replacement")
    if method not in _radio_values(form, "method"):
        if method == "insertion" and "insertion" in {field.get("value") for field in form.select('input[name="method"]')}:
            # Disabled for this system; the page says replacement will be used instead.
            raise ToolError(key="membrane.insertion_unavailable", category="remote_refused", next_step="molsysforge build -h")
        raise ToolError(key="membrane.option_missing", params={"step": "components", "field": "method", "value": method},
                        category="remote_contract")
    placement = ION_PLACEMENT[ions.get("placement", "distance")]
    if placement not in _option_values(form, "ion_method"):
        raise ToolError(key="membrane.option_missing", params={"step": "components", "field": "ion_method", "value": placement},
                        category="remote_contract")
    rows = submission_order(salt_rows(ions))
    for name in sorted({ion for row in rows for ion in (row["cation"], row["anion"])}):
        if catalog is None or catalog.get(name) != CATALOG.get(name):
            raise ToolError(key="membrane.ion_catalog_changed", params={"name": name}, category="remote_contract")
    custom, cations, anions, concentrations = [], ["none"], ["none"], []
    for row in rows:
        posval, negval = formula_values(row["cation"], row["anion"])
        custom.append(json.dumps({"anion": row["anion"], "cation": row["cation"], "negval": negval, "posval": posval},
                                 separators=(",", ":")))
        cations.append(row["cation"])
        anions.append(row["anion"])
        concentrations.append(_number(row["concentration_M"]))
    # The first cations[]/anions[] pair is the page's hidden template row.
    return {"method": method, "check_penetration": "1",
            "ion_checked": "1", "ion_method": placement, "nion_calc": "conc",
            "cations[]": cations, "anions[]": anions, "custom_ion_type[]": custom, "ion_conc[]": concentrations,
            "is_neutralizing": "on", "neutral_index": "0"}


def charmm_errors(html):
    """The distinct CHARMM error lines of a failed step's "Output Excerpt" (at most three)."""
    from molsysforge.remote.web import soup_for
    soup = soup_for(html)
    for tag in soup.select("script, style"):
        tag.decompose()
    found = []
    for line in soup.get_text("\n").splitlines():
        line = " ".join(line.split())
        if re.search(r"\bERROR\b", line) and line not in found:
            found.append(line[:160])
    return found[:3]


def penetration_report(html):
    """Step 4's lipid penetration check, as listed on the page after the lipid build.

    Returns {"protein_surface": [...], "lipid_ring": [...]} (empty lists when the
    page says none was found), or None when the page shows no check.
    """
    from molsysforge.remote.web import soup_for
    text = soup_for(html).get_text("\n")
    result = {}
    for key, heading in (("protein_surface", "Protein surface penetration:"), ("lipid_ring", "Lipid ring penetration:")):
        match = re.search(re.escape(heading) + r"\s*\n(.*?)(?=\n\s*(?:Lipid ring penetration:|Building Ion|$))", text, re.S)
        if not match:
            return None
        lines = [line.strip() for line in match.group(1).splitlines() if line.strip()]
        result[key] = [line[1:].strip() for line in lines if line.startswith("-")]
    return result


def _choices(form):
    return sorted({field.get("name") for field in form.select("input[name], select[name], textarea[name]")
                   if field.name != "input" or field.get("type", "text").lower() != "hidden"})


def _no_choices(form, required, step):
    _require(form, required, step)
    visible = _choices(form)
    if visible:
        raise ToolError(f"The {step} page now offers choices.", key="membrane.form_changed",
                        params={"step": step, "fields": ", ".join(visible)}, category="remote_contract")
    return {}


def water_ion_fields(form):
    """Step 4 (second page): generate ions and the water box; nothing to choose."""
    return _no_choices(form, ["watbox_checked", "ion_checked"], "water and ions")


def assemble_fields(form):
    """Step 5: assemble the generated components; nothing to choose."""
    return _no_choices(form, ["jobid", "project"], "assemble")


ENGINES = {"namd": "namd_checked", "gromacs": "gmx_checked", "amber": "amb_checked", "openmm": "omm_checked",
           "charmm_openmm": "comm_checked", "genesis": "gns_checked", "desmond": "dms_checked",
           "lammps": "lammps_checked", "tinker": "tinker_checked"}
FORCE_FIELDS = {"c36m": "c36m", "c36": "c36", "amber": "amber"}
ENSEMBLES = ("nvt", "npt", "npat", "npgt")
# AMBER force fields of the step-6 page (first = page default). DNA, RNA and
# glycan force fields keep the page defaults: these systems hold none.
AMBER_CHOICES = {"protein": ("FF19SB", "FF14SB", "FF14SBonlysc"), "lipid": ("Lipid21", "SLipids", "Lipid17"),
                 "water": ("OPC", "TIP3P", "TIP4PEW", "TIP4PD"), "ligand": ("GAFF2", "GAFF", "OpenFF"),
                 "ligand_charge": ("bcc", "abcg2", "gas", "mul")}
AMBER_FIELDS = {"protein": "amberff[prot]", "lipid": "amberff[lipid]", "water": "amberff[water]",
                "ligand": "amberff[ligand]", "ligand_charge": "amberff[ligand_charge]"}
# Engines the page offers per force field (its input_avail script); with a
# protein and FF19SB it also drops NAMD and Tinker. Multi-site Ca2+ keeps only
# GROMACS, NAMD and OpenMM (CHARMM inputs are always written).
AMBER_ENGINES = ("amber", "gromacs", "openmm", "namd", "genesis", "tinker")
FF19SB_EXCLUDED = ("namd", "tinker")
MULTISITE_CALCIUM_ENGINES = ("gromacs", "namd", "openmm")
# Every control the step-6 form had when it was recorded; anything else stops the build.
INPUT_CONTROLS = {"fftype", "charmmff_wyf_checked", "charmmff_hmr_checked", "charmmff_cam_checked",
                  "amberff[prot]", "amberff[dna]", "amberff[rna]", "amberff[glycan]", "amberff[lipid]",
                  "amberff[water]", "amberff[ligand]", "amberff[ligand_charge]", "amberff_hmr_checked",
                  "amberff_ion_checked", "charmm_mini", *ENGINES.values(), "p21_checked", "domdec_checked",
                  "fft", "fftx", "ffty", "fftz", "ensemble", "surface_tension", "temperature"}


def input_fields(form, options):
    """Step 6: force field, simulation engines and equilibration settings.

    ``options`` is the normalized ``simulation`` config: force_field
    (c36m|c36|amber), engines (names in ENGINES), hmr, wyf, temperature_K,
    ensemble (nvt|npt|npat|npgt), and optionally surface_tension (NPgT only),
    charmm_minimization, multisite_calcium, charmm_p21, charmm_domdec,
    pme_grid ("auto" or [x, y, z]) and amber (AMBER_CHOICES keys plus
    ion_12_6_4). Controls not named here keep the page's defaults; checkboxes
    the page checks by default and the options turn off are removed.
    """
    step = "input generation"
    _require(form, ["fftype", "charmmff_wyf_checked", "charmmff_hmr_checked", "charmm_mini",
                    "ensemble", "temperature", *ENGINES.values()], step)
    unknown = sorted(set(_choices(form)) - INPUT_CONTROLS)
    if unknown:
        raise ToolError("The input generation page offers new choices.", key="membrane.form_changed",
                        params={"step": step, "fields": ", ".join(unknown)}, category="remote_contract")
    force_field = FORCE_FIELDS.get(options["force_field"])
    if force_field is None or force_field not in _option_values(form, "fftype"):
        raise ToolError(key="membrane.option_missing", params={"step": step, "field": "fftype", "value": options["force_field"]},
                        category="remote_contract")
    engines = list(options["engines"])
    if not engines or any(name not in ENGINES for name in engines):
        raise ToolError(key="membrane.option_missing", params={"step": step, "field": "engines", "value": ", ".join(engines)},
                        category="remote_contract")
    ensemble = options["ensemble"]
    if ensemble not in ENSEMBLES or ensemble not in _radio_values(form, "ensemble"):
        raise ToolError(key="membrane.option_missing", params={"step": step, "field": "ensemble", "value": ensemble},
                        category="remote_contract")
    on = lambda flag: "1" if flag else []  # an empty list removes a checkbox the page checks by default
    amber = force_field == "amber"
    fields = {"fftype": force_field, "charmmff_wyf_checked": on(options["wyf"] and not amber),
              "charmmff_hmr_checked": on(options["hmr"] and not amber),
              "charmmff_cam_checked": on(options.get("multisite_calcium", False)),
              "charmm_mini": on(options.get("charmm_minimization", True)),
              "p21_checked": on(options.get("charmm_p21", False)), "domdec_checked": on(options.get("charmm_domdec", False)),
              "ensemble": ensemble, "temperature": _number(options["temperature_K"])}
    if amber:
        _require(form, [*AMBER_FIELDS.values(), "amberff_hmr_checked", "amberff_ion_checked"], step)
        for key, control in AMBER_FIELDS.items():
            value = options["amber"][key]
            if value not in _option_values(form, control):
                raise ToolError(key="membrane.option_missing", params={"step": step, "field": control, "value": value},
                                category="remote_contract")
            fields[control] = value
        fields.update(amberff_hmr_checked=on(options["hmr"]), amberff_ion_checked=on(options["amber"].get("ion_12_6_4", False)))
    else:
        fields.update(amberff_hmr_checked=[], amberff_ion_checked=[])
    for control in ("p21_checked", "domdec_checked", "charmmff_cam_checked"):
        if fields[control] and control not in _names(form):
            raise ToolError(key="membrane.option_missing", params={"step": step, "field": control, "value": "1"},
                            category="remote_contract")
    grid = options.get("pme_grid", "auto")
    if grid == "auto":
        fields["fft"] = "1"
    else:
        _require(form, ["fft", "fftx", "ffty", "fftz"], step)
        if "0" not in _radio_values(form, "fft"):
            raise ToolError(key="membrane.option_missing", params={"step": step, "field": "fft", "value": "0"},
                            category="remote_contract")
        fields.update(fft="0", fftx=str(grid[0]), ffty=str(grid[1]), fftz=str(grid[2]))
    fields.update({control: on(name in engines) for name, control in ENGINES.items()})
    if ensemble == "npgt":
        fields["surface_tension"] = _number(options.get("surface_tension", 0))
    return fields


def _number(value):
    text = repr(float(value))
    return text[:-2] if text.endswith(".0") else text
