"""Traceable final leaflet acceptance and scientific-review diagnostics.

These checks never certify equilibration or physical correctness. Lipid/leaflet
evidence and CHARMM normal termination are blocking; parameter penalties and
short minimization warnings remain explicit scientific-review items.
"""

from collections import Counter
import hashlib
import math
from pathlib import Path
import re

from molsysforge.store.auth import ToolError
from molsysforge.store.configuration import composition


def _evidence(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"path": str(path.resolve()), "bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def _lines(path):
    with Path(path).open(errors="replace") as handle:
        yield from handle


def _root(system_dir):
    root = Path(system_dir).resolve()
    if (root / "step3_size.str").is_file():
        return root
    found = list(root.rglob("step3_size.str"))
    if len(found) != 1:
        raise ToolError("Exactly one server step3_size.str is required to identify the final system root.")
    return found[0].parent


def _ratios(value):
    # Names were approved when the task was configured; only parse here.
    composition(value, allow_unknown=True)
    names, values = value.split("=")
    values = [float(x) for x in values.split(":")]
    return {name: value / sum(values) for name, value in zip(names.split(":"), values)}


def _pdb_residues(path, segment):
    residues = {}
    atom_count = 0
    for number, line in enumerate(_lines(path), 1):
        if not line.startswith(("ATOM  ", "HETATM")):
            continue
        atom_count += 1
        if line[72:76].strip() != segment:
            continue
        if line[16:17].strip():
            raise ToolError("Alternate coordinates make leaflet identity ambiguous.")
        try:
            residue = int(line[22:27])
            z = float(line[46:54])
            if not math.isfinite(z):
                raise ValueError
        except ValueError:
            raise ToolError("Leaflet evidence requires finite coordinates and numeric CHARMM residue identities.") from None
        entry = residues.setdefault(residue, {"resname": line[17:21].strip(), "atoms": {}})
        name = line[12:16].strip()
        if entry["resname"] != line[17:21].strip() or name in entry["atoms"]:
            raise ToolError("Duplicate/ambiguous residue or atom identity in leaflet coordinates.")
        entry["atoms"][name] = {"z_A": z, "element": line[76:78].strip().upper(), "line": number}
    return residues, atom_count


def _psf_head_atoms(path):
    heads = {}
    with Path(path).open() as handle:
        for line in handle:
            if "!NATOM" in line:
                count = int(line.split()[0])
                break
        else:
            raise ToolError("Final PSF has no atom table for headgroup element verification.")
        for _ in range(count):
            fields = next(handle).split()
            if len(fields) < 8:
                raise ToolError("Malformed final PSF atom table.")
            if fields[1] == "MEMB" and fields[4] in ("P", "O3"):
                key = (int(fields[2]), fields[4])
                if key in heads:
                    raise ToolError("Duplicate headgroup atom identities in final PSF.")
                heads[key] = {"resname": fields[3], "mass_Da": float(fields[7]), "type": fields[5]}
    return heads, count


def check_leaflets(system_dir, membrane):
    """Verify packing/declared counts against final identities and headgroup Z.

    The supported CHARMM convention is HEAD 1..NLIPTOP at positive Z, followed
    by the lower leaflet; final MEMB identities and the same Z-side must agree.
    The box-center ZCEN is never treated as the membrane midplane.
    """
    if not isinstance(membrane, dict) or any(side not in membrane for side in ("upper", "lower")):
        raise ToolError("Leaflet acceptance requires explicit upper and lower composition strings.")
    root = _root(system_dir)
    paths = {"size": root / "step3_size.str", "packing_heads": root / "step3_packing_head.pdb",
             "coordinates": root / "step5_assembly.pdb"}
    for path in paths.values():
        if not path.is_file():
            raise ToolError(f"Missing required leaflet evidence: {path.name}.")
    counts, count_lines = {}, {}
    for number, line in enumerate(paths["size"].read_text().splitlines(), 1):
        match = re.fullmatch(r"\s*SET\s+(NLIPTOP|NLIPBOT)\s*=\s*(\d+)\s*", line, re.I)
        if match:
            key = match[1].upper()
            if key in counts:
                raise ToolError("Multiple leaflet-count assignments cannot be resolved safely.")
            counts[key], count_lines[key] = int(match[2]), number
    if set(counts) != {"NLIPTOP", "NLIPBOT"} or min(counts.values()) < 1:
        raise ToolError("Positive explicit NLIPTOP/NLIPBOT values are required.")
    upper, lower = counts["NLIPTOP"], counts["NLIPBOT"]
    expected_ids = set(range(1, upper + lower + 1))
    heads, _ = _pdb_residues(paths["packing_heads"], "HEAD")
    final, coordinate_atoms = _pdb_residues(paths["coordinates"], "MEMB")
    checks = {"packing_residue_identity": {"passed": set(heads) == expected_ids, "observed": len(heads)},
              "final_residue_identity": {"passed": set(final) == expected_ids, "observed": len(final)}}
    packing_sides = all(len(entry["atoms"]) == 1 and
                        (next(iter(entry["atoms"].values()))["z_A"] > 0 if resid <= upper else
                         next(iter(entry["atoms"].values()))["z_A"] < 0) for resid, entry in heads.items())
    checks["packing_leaflet_side"] = {"passed": bool(heads) and packing_sides,
                                      "scope": "HEAD IDs 1..NLIPTOP positive Z; remaining IDs negative Z"}
    psf_heads, psf_atoms = {}, None
    if (root / "step5_assembly.psf").is_file():
        psf_heads, psf_atoms = _psf_head_atoms(root / "step5_assembly.psf")
        paths["psf"] = root / "step5_assembly.psf"
        checks["psf_coordinate_atom_count"] = {"passed": psf_atoms == coordinate_atoms,
                                               "psf": psf_atoms, "coordinates": coordinate_atoms}
    missing_headgroups, wrong_elements, wrong_sides = [], [], []
    final_z = {"upper": [], "lower": []}
    for resid, entry in final.items():
        # Phospholipids with one explicitly named P; CHARMM cholesterol O3.
        name, element, mass = ("P", "P", 30.974) if "P" in entry["atoms"] else ("O3", "O", 15.999) if entry["resname"] == "CHL1" else (None, None, None)
        if name is None or name not in entry["atoms"]:
            missing_headgroups.append({"resid": resid, "resname": entry["resname"]})
            continue
        atom = entry["atoms"][name]
        psf = psf_heads.get((resid, name))
        psf_confirmed = bool(psf) and psf["resname"] == entry["resname"] and abs(psf["mass_Da"] - mass) < 0.02
        confirmed_element = (psf_confirmed and (not atom["element"] or atom["element"] == element)
                             if psf_atoms is not None else atom["element"] == element)
        if not confirmed_element:
            wrong_elements.append({"resid": resid, "atom": name, "pdb_element": atom["element"], "psf": psf})
        side = "upper" if resid <= upper else "lower"
        final_z[side].append(atom["z_A"])
        if (side == "upper" and atom["z_A"] <= 0) or (side == "lower" and atom["z_A"] >= 0):
            wrong_sides.append({"resid": resid, "resname": entry["resname"], "headgroup_z_A": atom["z_A"]})
    checks["final_headgroup_identity"] = {"passed": bool(final) and not missing_headgroups and not wrong_elements,
                                          "missing_or_unsupported": missing_headgroups, "element_mismatches": wrong_elements,
                                          "method": "Named P headgroups or CHL1 O3, confirmed by PDB elements or matching final PSF identity/natural mass"}
    checks["final_leaflet_side"] = {"passed": bool(final) and not missing_headgroups and not wrong_sides,
                                     "mismatches": wrong_sides,
                                     "headgroup_z_bounds_A": {side: [min(values), max(values)] if values else None for side, values in final_z.items()},
                                     "membrane_midplane_A": 0.0, "box_ZCEN_used_as_midplane": False}
    leaflets = {}
    for side, n in (("upper", upper), ("lower", lower)):
        belongs = (lambda i: i <= upper) if side == "upper" else (lambda i: i > upper)
        initial = Counter(v["resname"] for i, v in heads.items() if belongs(i))
        actual = Counter(v["resname"] for i, v in final.items() if belongs(i))
        ratios = _ratios(membrane[side])
        desired = {name: fraction * n for name, fraction in ratios.items()}
        deviations = {name: actual.get(name, 0) - amount for name, amount in desired.items()}
        composition_match = sum(actual.values()) == n and not (set(actual) - set(ratios)) and all(abs(x) <= 1.000001 for x in deviations.values())
        checks[f"{side}_packing_final_composition"] = {"passed": initial == actual and sum(actual.values()) == n,
                                                        "packing": dict(initial), "final": dict(actual)}
        checks[f"{side}_requested_ratio"] = {"passed": composition_match, "requested": membrane[side],
                                              "expected_fractional_counts": desired, "observed_counts": dict(actual),
                                              "count_deviations": deviations, "rounding_tolerance_molecules": 1.0}
        leaflets[side] = {"declared_total": n, "observed_total": sum(actual.values()), "lipid_counts": dict(actual),
                           "observed_fractions": {name: count / n for name, count in actual.items()}}
    passed = all(c["passed"] for c in checks.values())
    return {"passed": passed, "status": "passed" if passed else "failed", "blocking": True,
            "checks": checks, "leaflets": leaflets, "evidence": {key: _evidence(path) for key, path in paths.items()},
            "declared_count_lines": count_lines,
            "limitations": ["Supports the explicit CHARMM HEAD/MEMB numbering and membrane-at-Z=0 convention; rotated/recentered or unsupported headgroups cannot silently pass.",
                            "A composition-ratio tolerance of one molecule per species accounts only for discrete rounding."]}


def extract_cgenff_penalties(system_dir, ligand_resname="LIG", *, review_threshold=50.0, rtf_path=None, prm_path=None):
    root = _root(system_dir)
    if (rtf_path is None) != (prm_path is None):
        raise ToolError("Explicit CGenFF review requires both topology and parameter paths.")
    rtf, prm = ((Path(rtf_path).resolve(), Path(prm_path).resolve()) if rtf_path is not None else
                (root / "lig/lig.rtf", root / "lig/lig.prm"))
    if not rtf.resolve().is_relative_to(root) or not prm.resolve().is_relative_to(root):
        raise ToolError("CGenFF evidence must be inside the extracted system root.")
    if not math.isfinite(review_threshold) or review_threshold < 0:
        raise ToolError("CGenFF review threshold must be a finite nonnegative value.")
    if not rtf.is_file() or not prm.is_file():
        return {"passed": None, "status": "incomplete", "blocking": False, "review_required": True,
                "warnings": ["Ligand CGenFF topology/parameter evidence is absent; penalty quality has not been assessed."], "evidence": {}}
    summaries = []
    for line_number, line in enumerate(rtf.read_text().splitlines(), 1):
        if re.match(r"\s*RESI\s+" + re.escape(ligand_resname) + r"\s", line, re.I):
            match = re.search(r"param penalty\s*=\s*([0-9.eE+-]+)\s*;\s*charge penalty\s*=\s*([0-9.eE+-]+)", line)
            if match:
                summaries.append({"parameter_max": float(match[1]), "charge_max": float(match[2]), "rtf_line": line_number})
    evidence = {"rtf": _evidence(rtf), "prm": _evidence(prm)}
    if len(summaries) != 1 or any(not math.isfinite(v) or v < 0 for k, v in summaries[0].items() if k.endswith("max")):
        return {"passed": None, "status": "incomplete", "blocking": False, "review_required": True,
                "warnings": ["No unique valid ligand-specific CGenFF penalty summary was found."], "evidence": evidence}
    summary = summaries[0]
    parameter_terms = [float(x) for x in re.findall(r"penalty\s*=\s*([0-9.eE+-]+)", prm.read_text())]
    maximum = max(summary["parameter_max"], summary["charge_max"], *parameter_terms)
    review = maximum > review_threshold
    return {"passed": True, "status": "review_required" if review else "reported", "blocking": False,
            **summary, "individual_parameter_max": max(parameter_terms) if parameter_terms else None,
            "review_required": review, "basic_validation_recommended": maximum >= 10,
            "review_threshold": review_threshold, "threshold_comparison": "strictly greater than",
            "threshold_source": "Generated CGenFF RTF/PRM header: penalties <10 indicate fair analogy, 10-50 recommend basic validation, >50 require extensive validation/optimization.",
            "warnings": ["CGenFF analogy penalties exceed the configured scientific review threshold."] if review else
                        ["CGenFF analogy penalties recommend basic validation."] if maximum >= 10 else [],
            "evidence": evidence, "scientific_correctness_verified": False,
            "limitation": "Low penalties do not establish physically accurate parameters, binding poses or equilibration."}


def summarize_charmm_minimization(system_dir):
    root = _root(system_dir)
    path = root / "step5_input.out"
    if not path.is_file():
        raise ToolError("Missing final step5_input.out; CHARMM completion cannot be verified.")
    counts, stages, events = Counter(), [], []
    previous_cycle = None
    normal, abnormal = False, False
    severity = None
    limit = re.compile(r"number of steps limit\s*\(\s*(\d+)\s*\)", re.I)
    number = r"[+-]?(?:\d+\.\d*|\.\d+)(?:[Ee][+-]?\d+)?"
    separator = r"(?:\s+|(?=[+-]))"  # CHARMM fixed-width negative columns may touch.
    mini = re.compile(r"^MINI>\s*(\d+)\s*(" + number + r")" + separator + r"(" + number + r")" + separator + r"(" + number + r")")
    for lineno, line in enumerate(_lines(path), 1):
        if "EPHI: WARNING" in line:
            counts["bent_improper_torsion"] += 1
        if "WARNING" in line:
            counts["all_warning_lines"] += 1
        if "ATOMS:********************" in line:
            counts["overflowed_warning_atom_fields"] += 1
        if "NORMAL TERMINATION BY NORMAL STOP" in line:
            normal = True
            events.append({"line": lineno, "text": line.strip()})
        if re.match(r"^[* ]*ABNORMAL TERMINATION", line):
            abnormal = True
            events.append({"line": lineno, "text": line.strip()})
        severe = re.search(r"MOST SEVERE WARNING WAS AT LEVEL\s+(-?\d+)", line)
        if severe:
            severity = int(severe[1])
        step_limit = limit.search(line) if "ABNER>" in line else None
        if step_limit:
            counts["minimization_step_limit_exits"] += 1
            events.append({"line": lineno, "text": line.strip(), "limit_steps": int(step_limit[1])})
        parsed = mini.match(line)
        if line.startswith("MINI>") and not parsed:
            counts["unparsed_minimization_rows"] += 1
        if parsed:
            cycle = int(parsed[1])
            row = {"line": lineno, "cycle": cycle, "energy": float(parsed[2]), "delta_energy": float(parsed[3]), "grms": float(parsed[4])}
            if not all(math.isfinite(row[key]) for key in ("energy", "delta_energy", "grms")):
                counts["nonfinite_minimization_rows"] += 1
            if previous_cycle is None or cycle <= previous_cycle:
                stages.append({"first": row, "last": row})
            else:
                stages[-1]["last"] = row
            previous_cycle = cycle
    warnings = []
    if counts["bent_improper_torsion"]:
        warnings.append(f"CHARMM reported {counts['bent_improper_torsion']} bent-improper warnings; inspect final lipid/ligand geometry before production simulation.")
    if counts["minimization_step_limit_exits"]:
        warnings.append("Setup minimization reached its step limit; this does not establish convergence or equilibration.")
    if severity is not None and severity > 0:
        warnings.append(f"CHARMM's most severe warning level was {severity}; normal termination is not a scientific-quality certificate.")
    passed = normal and not abnormal and bool(stages) and not counts["unparsed_minimization_rows"] and not counts["nonfinite_minimization_rows"]
    return {"passed": passed, "status": "passed_with_warnings" if passed and warnings else "passed" if passed else "failed",
            "blocking": True, "normal_termination": normal, "abnormal_termination": abnormal,
            "minimization_stages": stages, "warning_counts": dict(counts), "most_severe_warning_level": severity,
            "events": events, "warnings": warnings, "review_required": bool(warnings),
            "minimization_convergence_verified": False, "equilibration_verified": False,
            "evidence": {"final_log": _evidence(path)}}


WYF_STREAM = "toppar_all36_lipid_cationpi_wyf.str"
# Present in step4.3_ion.inp only when Monte-Carlo placement was chosen; the
# file's title line names Monte-Carlo in both cases (compared on 2026-12-04).
MC_ION_BLOCK = re.compile(r"^\s*label\s+domc\s*$", re.I | re.M)


def _mdp(path):
    values = {}
    for line in _lines(path):
        line = line.split(";", 1)[0]
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip().lower().replace("-", "_")] = value.split()
    return values


def _ion_rows_check(root, ions):
    """step2.2_ions_count.str lists every salt row the website passed to CHARMM."""
    from molsysforge.chem.ions import salt_rows, submission_order
    from molsysforge.chem.validation import ion_rows
    found = ion_rows(root)
    requested = submission_order(salt_rows(ions))  # posted with the neutralizing salt first
    archive = [{key: row[key] for key in ("cation", "anion", "concentration_M")} for row in found["rows"]]
    neutral = 1
    passed = (len(archive) == len(requested) == found["niontypes"] and found["neutral_index"] == neutral and all(
        a["cation"] == r["cation"] and a["anion"] == r["anion"] and abs(a["concentration_M"] - r["concentration_M"]) < 1e-6
        for a, r in zip(archive, requested)))
    return {"passed": passed, "requested": [{key: row[key] for key in ("cation", "anion", "concentration_M")} for row in requested],
            "requested_neutralizing_row": neutral, "archive": archive, "archive_neutralizing_row": found["neutral_index"],
            "archive_niontypes": found["niontypes"]}


def _pme_grid_check(root, grid):
    """The PME grid of the CHARMM equilibration inputs.

    checkfft.str always holds the computed grid; an explicit grid is written as
    numbers into the ``ewald pmew fftx ...`` lines of step6.*_equilibration.inp,
    which otherwise read @fftx (seen 2026-12-05; step7_production.inp kept @fftx).
    """
    computed = {}
    path = root / "checkfft.str"
    for line in _lines(path) if path.is_file() else []:
        match = re.fullmatch(r"\s*set\s+fft([xyz])\s*(?:=\s*)?(\d+)\s*", line, re.I)
        if match:
            computed[match[1].lower()] = int(match[2])
    grids = {}
    for path in sorted(root.glob("step6.*_equilibration.inp")):
        for line in _lines(path):
            match = re.search(r"\bfftx\s+(\S+)\s+ffty\s+(\S+)\s+fftz\s+(\S+)", line.split("!", 1)[0], re.I)
            if match:
                values = [int(value) if value.isdigit() else value for value in match.groups()]
                grids[path.name] = values
    explicit = [values for values in grids.values() if all(isinstance(value, int) for value in values)]
    result = {"requested": grid if grid == "auto" else list(grid), "equilibration_inputs": grids,
              "computed": [computed.get(axis) for axis in "xyz"] if computed else None}
    if grid == "auto":
        return {"passed": bool(grids) and not explicit, **result}
    return {"passed": bool(grids) and len(explicit) == len(grids) and all(values == list(grid) for values in explicit), **result}


def _charmm_keyword_check(root, word, requested):
    """P21/DOMDEC appear as keywords of the CHARMM equilibration and production inputs."""
    pattern = re.compile(r"\b" + word + r"\b", re.I)
    files = sorted(root.glob("step6.*_equilibration.inp")) + sorted(root.glob("step7_production.inp"))
    used = [path.name for path in files if any(pattern.search(line.split("!", 1)[0]) for line in _lines(path))]
    if requested and not used:
        # The archive form of this option has not been observed yet: report, never guess.
        return {"passed": True, "status": "not_verified", "requested": True, "files_with_keyword": used}
    return {"passed": bool(used) == bool(requested), "requested": bool(requested), "files_with_keyword": used}


def _amber_check(root, forcefield, amber):
    """input.config.dat names the leaprc files and Lipid21/OPC/12-6-4 choices; comm.base.dat
    holds the antechamber command with the ligand charge method (seen 2026-12-05)."""
    files = {str(name).lower() for name in forcefield.get("files", []) if isinstance(name, str)}
    commands = root / "comm.base.dat"
    charges = sorted({match[1] for line in (_lines(commands) if commands.is_file() else [])
                      for match in [re.search(r"\bantechamber\b.*?\s-c\s+(\S+)", line)] if match})
    archive = {"protein": "leaprc.protein." + amber.get("protein", "").lower() in files,
               "lipid": forcefield.get("ltype") == amber.get("lipid") and "leaprc." + amber.get("lipid", "").lower() in files,
               "water": forcefield.get("wtype") == amber.get("water") and "leaprc.water." + amber.get("water", "").lower() in files,
               "ligand": "leaprc." + amber.get("ligand", "").lower() in files,
               "ligand_charge": charges == [amber.get("ligand_charge")],
               "ion_12_6_4": (forcefield.get("itype") == "12-6-4") == bool(amber.get("ion_12_6_4"))}
    return {"passed": all(archive.values()), "requested": amber, "matched": archive,
            "archive": {"files": sorted(files), "ltype": forcefield.get("ltype"), "wtype": forcefield.get("wtype"),
                        "itype": forcefield.get("itype"), "antechamber_charges": charges}}


def _size_checks(root, membrane):
    """step3_size.str: box type and, with a water thickness, WBOXZ (seen 2026-12-04/05: BOXTYPE = RECT, WBOXZ = 22.5)."""
    values = {}
    path = root / "step3_size.str"
    for line in _lines(path) if path.is_file() else []:
        match = re.fullmatch(r"\s*SET\s+(\w+)\s*=\s*(\S+)\s*", line, re.I)
        if match:
            values[match[1].upper()] = match[2]
    box = membrane.get("box", "rectangular")
    checks = {"box": {"passed": values.get("BOXTYPE", "").upper()[:4] == {"rectangular": "RECT", "hexagonal": "HEXA"}[box],
                      "requested": box, "archive": values.get("BOXTYPE"), "crystal": values.get("XTLTYPE")}}
    if "hydration_number" not in membrane:
        try:
            thickness = float(values.get("WBOXZ"))
        except (TypeError, ValueError):
            thickness = None
        checks["water_thickness"] = {"passed": thickness is not None and abs(thickness - membrane["water_padding_A"]) < 1e-6,
                                     "requested_A": membrane["water_padding_A"], "archive_A": thickness}
    return checks


def check_lipid_penetration(system_dir):
    """The website's lipid penetration check (step4_lipid_pentest.out): a review item, never blocking."""
    root = _root(system_dir)
    path = root / "step4_lipid_pentest.out"
    if not path.is_file():
        return {"passed": True, "status": "not_run", "blocking": False, "warnings": [], "evidence": {}}
    found, section = {"lipid_ring": [], "protein_surface": []}, None
    for line in _lines(path):
        line = line.strip()
        if line.lower().startswith("%lipid ring"):
            section = "lipid_ring"
        elif line.lower().startswith("%protein surface"):
            section = "protein_surface"
        elif line.startswith("-") and section:
            found[section].append(line[1:].strip())
    total = sum(map(len, found.values()))
    warnings = (["The website's lipid penetration check lists %d contact(s) (protein surface: %d, lipid ring: %d); "
                 "check that minimization resolved them." % (total, len(found["protein_surface"]), len(found["lipid_ring"]))]
                if total else [])
    return {"passed": True, "status": "passed_with_warnings" if warnings else "passed", "blocking": False,
            "contacts": found, "warnings": warnings, "review_required": bool(warnings), "evidence": {"pentest": _evidence(path)}}


def check_web_settings(system_dir, config, leaflets=None):
    """builder: web: confirm from the archive that the website applied the requested options.

    The website accepts form values it does not understand and may fall back to
    defaults, so finishing every step is not evidence that the options took effect.
    """
    root = _root(system_dir)
    membrane, ions, simulation = config["membrane"], config["ions"], config["simulation"]
    paths = {"config": root / "input.config.dat", "production": root / "gromacs/step7_production.mdp",
             "ions": root / "step4.3_ion.inp"}
    for path in paths.values():
        if not path.is_file():
            raise ToolError(f"Missing website settings evidence: {path.relative_to(root)}.")
    import json
    try:
        server = json.loads(paths["config"].read_text(encoding="utf-8"))
        forcefield = server["forcefield"]
        files = [Path(str(name)).name for name in forcefield["files"]]
        engines = sorted(str(name) for name in server["input"])
    except (ValueError, KeyError, TypeError):
        raise ToolError("input.config.dat does not have the expected structure.") from None
    mdp = _mdp(paths["production"])
    checks = {}
    checks["force_field"] = {"passed": forcefield.get("type") == simulation["force_field"],
                             "requested": simulation["force_field"], "archive": forcefield.get("type")}
    checks["wyf"] = {"passed": (WYF_STREAM in files) == simulation["wyf"], "requested": simulation["wyf"], "stream_files": files}
    try:
        dt = float(mdp["dt"][0])
        temperatures = [float(value) for value in mdp["ref_t"]]
    except (KeyError, IndexError, ValueError):
        raise ToolError("step7_production.mdp lacks dt or ref_t.") from None
    expected_dt = 0.004 if simulation["hmr"] else 0.002
    checks["hmr"] = {"passed": server.get("hmr") == (1 if simulation["hmr"] else 0) and abs(dt - expected_dt) < 1e-9,
                     "requested": simulation["hmr"], "archive_hmr": server.get("hmr"), "production_dt_ps": dt}
    checks["temperature"] = {"passed": bool(temperatures) and all(abs(t - simulation["temperature_K"]) < 1e-6 for t in temperatures),
                             "requested_K": simulation["temperature_K"], "production_ref_t_K": temperatures}
    checks["engines"] = {"passed": engines == sorted(simulation["engines"]), "requested": sorted(simulation["engines"]), "archive": engines}
    pcoupl = (mdp.get("pcoupl") or ["no"])[0].lower()
    ensemble = simulation["ensemble"]
    if ensemble in ("nvt", "npt"):
        expected = pcoupl == "no" if ensemble == "nvt" else (
            pcoupl != "no" and (mdp.get("pcoupltype") or [""])[0].lower() == "semiisotropic"
            and all(float(value) > 0 for value in mdp.get("compressibility", ["0"])))
        checks["ensemble"] = {"passed": expected, "requested": ensemble, "pcoupl": pcoupl, "pcoupltype": mdp.get("pcoupltype")}
    else:
        # The GROMACS form of NPAT/NPgammaT has not been observed yet: report, never guess.
        checks["ensemble"] = {"passed": True, "status": "not_verified", "requested": ensemble, "pcoupl": pcoupl,
                              "pcoupltype": mdp.get("pcoupltype")}
    monte_carlo = bool(MC_ION_BLOCK.search(paths["ions"].read_text(encoding="utf-8", errors="replace")))
    checks["ion_placement"] = {"passed": monte_carlo == (ions["placement"] == "monte_carlo"),
                               "requested": ions["placement"], "archive": "monte_carlo" if monte_carlo else "distance"}
    checks["ion_rows"] = _ion_rows_check(root, ions)
    unverified = []
    if simulation["force_field"] == "amber":
        # No CHARMM step-6 inputs are written with AMBER force fields.
        checks["pme_grid"] = {"passed": simulation.get("pme_grid", "auto") == "auto", "status": "not_applicable",
                              "requested": simulation.get("pme_grid", "auto")}
    else:
        checks["pme_grid"] = _pme_grid_check(root, simulation.get("pme_grid", "auto"))
    for name, word in (("charmm_p21", "p21"), ("charmm_domdec", "domdec")):
        checks[name] = _charmm_keyword_check(root, word, simulation.get(name, False))
        if checks[name].get("status") == "not_verified":
            unverified.append(name)
    # The multi-site Ca2+ model converts CAL to CAM: cal2cam.str and a CAM.itp include (seen 2026-12-05).
    topology = root / "gromacs/topol.top"
    cam = any(re.search(r'#include\s+"[^"]*CAM\.itp"', line, re.I) for line in _lines(topology)) if topology.is_file() else False
    checks["multisite_calcium"] = {"passed": cam == bool(simulation.get("multisite_calcium")),
                                   "requested": bool(simulation.get("multisite_calcium")), "archive_cam_topology": cam,
                                   "cal2cam_stream": (root / "cal2cam.str").is_file()}
    if simulation["force_field"] == "amber":
        checks["amber"] = _amber_check(root, forcefield, simulation.get("amber") or {})
    checks.update(_size_checks(root, membrane))
    # Step-2 adjustments and step-3 extras whose archive form has not been observed yet.
    pending = {"orientation": membrane.get("orientation"), "hydration_number": membrane.get("hydration_number"),
               "protein_projection": membrane.get("protein_projection"), "lipid_areas": membrane.get("lipid_areas"),
               "optimized_dag_charges": membrane.get("optimized_dag_charges"),
               "optimized_tag_charges": membrane.get("optimized_tag_charges")}
    for name, value in pending.items():
        if value:
            checks[name] = {"passed": True, "status": "not_verified", "requested": value}
            unverified.append(name)
    if membrane.get("method", "replacement") == "insertion":
        checks["lipid_method"] = {"passed": True, "status": "not_verified", "requested": "insertion"}
        unverified.append("lipid_method")
    if membrane["size"] == "counts":
        observed = {side: (leaflets or {}).get(side, {}).get("lipid_counts") for side in ("upper", "lower")}
        requested = {}
        for side in ("upper", "lower"):
            names, values = membrane[side].split("=")
            requested[side] = {name: int(float(value)) for name, value in zip(names.split(":"), values.split(":"))}
        checks["lipid_counts"] = {"passed": observed == requested, "requested": requested, "archive": observed}
    warnings = (["The archive does not show the requested " + ensemble.upper() + " pressure coupling in a form this version recognizes; check step7_production.mdp."]
                if checks["ensemble"].get("status") == "not_verified" else [])
    warnings += ["The archive does not confirm the requested " + name + " setting in a form this version recognizes; check the generated inputs."
                 for name in unverified]
    passed = all(check["passed"] for check in checks.values())
    return {"passed": passed, "status": "passed" if passed else "failed", "blocking": True, "checks": checks,
            "warnings": warnings, "evidence": {key: _evidence(path) for key, path in paths.items()}}


def assess_acceptance(system_dir, *, membrane, ligand_resname="LIG", penalty_review_threshold=50.0, web=None):
    """Combine blocking evidence checks and clearly separated review warnings.

    ``web`` is the build configuration of a ``builder: web`` task; its options
    are then confirmed from the archive as an extra blocking check.
    """
    checks, warnings = {}, []
    tasks = {
        "leaflets": lambda: check_leaflets(system_dir, membrane),
        "cgenff": lambda: extract_cgenff_penalties(system_dir, ligand_resname, review_threshold=penalty_review_threshold),
        "charmm_minimization": lambda: summarize_charmm_minimization(system_dir),
    }
    if web is not None:
        tasks["web_settings"] = lambda: check_web_settings(system_dir, web, checks.get("leaflets", {}).get("leaflets"))
        tasks["lipid_penetration"] = lambda: check_lipid_penetration(system_dir)
        if web.get("simulation", {}).get("force_field") == "amber":
            # The ligand is parameterized with GAFF/GAFF2 at step 6; the CGenFF files of the
            # preparation stage are not used by the simulation inputs.
            tasks["cgenff"] = lambda: {"passed": True, "status": "not_applicable", "blocking": False, "warnings": [],
                                       "reason": "force_field: amber", "evidence": {}}
    for name, task in tasks.items():
        try:
            check = task()
        except (ToolError, OSError, ValueError, StopIteration) as exc:
            check = {"passed": False, "status": "incomplete", "blocking": name not in ("cgenff", "lipid_penetration"),
                     "error": str(exc), "evidence": {}}
            if name == "cgenff":
                check["warnings"] = ["CGenFF review is incomplete: " + str(exc)]
                check["review_required"] = True
        checks[name] = check
        warnings.extend(check.get("warnings", []))
    blocking = [check for check in checks.values() if check["blocking"]]
    passed = bool(blocking) and all(check["passed"] is True for check in blocking)
    incomplete = any(check["status"] == "incomplete" for check in blocking)
    return {"passed": passed, "status": "passed_with_warnings" if passed and warnings else "passed" if passed else
            "incomplete" if incomplete else "failed", "checks": checks, "warnings": warnings,
            "review_required": bool(warnings), "scientific_correctness_verified": False,
            "scope": "Final leaflet composition plus server completion evidence; CGenFF and minimization warnings remain scientific review items",
            "evidence": {name: check["evidence"] for name, check in checks.items()}}
