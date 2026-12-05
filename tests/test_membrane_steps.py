import json
import unittest

from molsysforge.chem.ions import CATALOG
from molsysforge.remote import membrane_steps as steps
from molsysforge.remote.web import merged_form_data, soup_for
from molsysforge.locales.i18n import t
from molsysforge.store.auth import ToolError


def form(body, step):
    html = (f'<form method="post" action="?doc=input/membrane.bilayer&step={step}">'
            f'<input type="hidden" name="jobid" value="123"><input type="hidden" name="project" value="membrane_bilayer">'
            f'{body}</form>')
    return soup_for(html).form


ORIENTATION = "".join(f'<input type="radio" name="align_option" value="{n}">' for n in "1234") + (
    '<input type="checkbox" name="ppm_chains[PROA]" value="on" checked>'
    '<input type="checkbox" name="ppm_chains[PROB]" value="on" checked>'
    '<input type="text" name="rxdeg"><input type="radio" name="filltype" value="rot" checked>')
# The rest of the step-2 form of the CLI runs (2026-12-04): vector rows, residue list, positioning, pore water.
ORIENTATION_FULL = ORIENTATION + (
    '<input type="radio" name="row" value="0" checked><input type="radio" name="row" value="1">'
    + "".join(f'<input type="text" name="align[{i}][{part}]" value="">' for i in (0, 1) for part in ("segid", "residue", "resid"))
    + "<table><tr><td onclick=\"pick_residue(23, 'VAL', 'PROA')\">VAL</td>"
      "<td onclick=\"pick_residue(250, 'LEU', 'PROA')\">LEU</td></tr></table>"
    + '<input type="checkbox" name="rotate_x_checked" value="1"><input type="checkbox" name="rotate_y_checked" value="1">'
      '<input type="text" name="rydeg"><input type="checkbox" name="translate_checked" value="1"><input type="text" name="zdist">'
      '<input type="checkbox" name="flip_checked" value="1"><input type="checkbox" name="fill_checked" value="1">'
      '<input type="radio" name="filltype" value="cyl"><input type="text" name="crad">')

LIPIDS = "".join(f'<input type="text" name="lipid_{kind}[{leaf}][{name}]" value="0">'
                 for name in ("pope", "popg", "popc") for leaf in ("upper", "lower") for kind in ("ratio", "number")) + "".join(
    f'<input type="text" name="lipid_{kind}[area][{name}]" value="{area}">'
    for name, area in (("pope", "58.8"), ("popg", "64"), ("popc", "68.3")) for kind in ("ratio", "number"))
SIZE = ('<input type="radio" name="lipid_option" value="hetero" checked>'
        '<select name="hetero_boxtype"><option value="rect" selected>Rectangular</option><option value="hexa">Hexagonal</option></select>'
        '<input type="radio" name="hetero_z_option" value="wdist" checked><input type="text" name="hetero_wdist" value="22.5">'
        '<input type="radio" name="hetero_z_option" value="nhydration"><input type="text" name="hetero_nhydration" value="50">'
        '<input type="checkbox" name="prot_projection_upper"><input type="checkbox" name="prot_projection_lower">'
        '<input type="checkbox" name="optimized_dag"><input type="checkbox" name="optimized_tag">'
        '<input type="radio" name="hetero_xy_option" value="ratio" checked><input type="radio" name="hetero_xy_option" value="nlipid">'
        '<input type="text" name="hetero_lx"><input type="text" name="hetero_xvsy" value="1">'
        '<input type="hidden" name="toparea" value="625.47566">' + LIPIDS)

# Server-rendered step-4 form of the first CLI run (2026-12-04): only the template ion row.
COMPONENTS = ('<input type="radio" name="method" value="insertion" disabled>'
              '<input type="radio" name="method" value="replacement" checked>'
              '<input type="checkbox" name="check_penetration" value="1" checked>'
              '<input type="hidden" name="neutral_index" value="0">'
              '<input type="checkbox" name="ion_checked" value="1" checked>'
              '<select name="ion_method"><option value="dist" selected>Distance</option><option value="mc">Monte-Carlo</option></select>'
              '<input type="hidden" name="cations[]" value="none"><input type="hidden" name="anions[]" value="none">'
              '<input type="hidden" name="nion_calc" value="conc">')


class MembraneStepTests(unittest.TestCase):
    def test_step_number_comes_from_the_form_action(self):
        self.assertEqual(steps.step_of(form("", 3)), 3)
        self.assertIsNone(steps.step_of(soup_for('<form action="?doc=input/pdbreader&step=3"></form>').form))

    def test_limited_redirect_is_recognized(self):
        self.assertTrue(steps.is_limited("https://www.charmm-gui.org/?doc=limited"))
        self.assertFalse(steps.is_limited("https://www.charmm-gui.org/?doc=input/membrane.bilayer&step=4"))

    def test_ppm_selects_option_four_and_every_listed_chain(self):
        fields = steps.orientation_fields(form(ORIENTATION, 2), "ppm")
        self.assertEqual(fields, {"align_option": "4", "ppm_chains[PROA]": "on", "ppm_chains[PROB]": "on"})
        self.assertEqual(steps.orientation_fields(form(ORIENTATION, 2), "prepared"), {"align_option": "1"})

    def test_vector_alignment_positioning_and_pore_water(self):
        page = form(ORIENTATION_FULL, 2)
        options = {"method": "vector", "vector": ["PROA:23", "PROA:250"], "rotate_x_deg": 5, "translate_z_A": -1.5,
                   "flip": True, "pore_water": "cylinder", "pore_radius_A": 8}
        sent = dict(merged_form_data(page, steps.orientation_fields(page, "ppm", options)))
        self.assertEqual([sent[f"align[{i}][{part}]"] for i in (0, 1) for part in ("segid", "residue", "resid")],
                         ["PROA", "VAL", "23", "PROA", "LEU", "250"])
        self.assertEqual((sent["align_option"], sent["rotate_x_checked"], sent["rxdeg"], sent["zdist"], sent["flip_checked"]),
                         ("3", "1", "5", "-1.5", "1"))
        self.assertEqual((sent["fill_checked"], sent["filltype"], sent["crad"]), ("1", "cyl", "8"))
        # The page keeps its PPM chain boxes checked (only hidden); a browser posts them with any method.
        self.assertEqual(sent["ppm_chains[PROA]"], "on")
        self.assertEqual(steps.orientation_fields(page, "prepared", {"method": "principal_axis"})["align_option"], "2")
        with self.assertRaises(ToolError) as caught:
            steps.orientation_fields(page, "ppm", {**options, "vector": ["PROA:23", "PROA:999"]})
        self.assertEqual(caught.exception.key, "membrane.residue_unavailable")

    def test_ppm_chain_subset_unchecks_the_others(self):
        page = form(ORIENTATION_FULL, 2)
        sent = dict(merged_form_data(page, steps.orientation_fields(page, "ppm", {"ppm_chains": ["PROB"], "pore_water": "protein"})))
        self.assertEqual((sent.get("ppm_chains[PROA]"), sent["ppm_chains[PROB]"]), (None, "on"))
        self.assertEqual((sent["fill_checked"], sent["filltype"]), ("1", "rot"))
        with self.assertRaises(ToolError) as caught:
            steps.orientation_fields(page, "ppm", {"ppm_chains": ["PROC"]})
        self.assertEqual(caught.exception.key, "membrane.chain_unavailable")

    def test_missing_orientation_option_stops_before_submitting(self):
        page = form('<input type="radio" name="align_option" value="1">', 2)
        with self.assertRaises(ToolError) as caught:
            steps.orientation_fields(page, "ppm")
        self.assertEqual(caught.exception.key, "membrane.option_missing")

    def test_lipid_counts_fill_number_and_ratio_per_leaflet(self):
        membrane = {"size": "counts", "upper": "POPE:POPG=177:76", "lower": "POPE:POPG=168:72", "water_padding_A": 22.5}
        page = form(SIZE, 3)
        fields = steps.size_fields(page, membrane)
        self.assertEqual(fields["hetero_xy_option"], "nlipid")
        self.assertEqual(fields["hetero_wdist"], "22.5")
        self.assertEqual(fields["lipid_number[upper][pope]"], "177")
        self.assertEqual(fields["lipid_number[lower][popg]"], "72")
        pairs = dict((k, v) for k, v in merged_form_data(page, fields))
        self.assertEqual(pairs["lipid_number[upper][popc]"], "0")  # unrequested rows keep their zeros
        self.assertEqual(pairs["toparea"], "625.47566")  # hidden carry-over fields are sent unchanged

    def test_box_length_mode_sends_ratios(self):
        membrane = {"size": "length", "length_A": 100, "upper": "POPC=1", "lower": "POPC=1", "water_padding_A": 20}
        fields = steps.size_fields(form(SIZE, 3), membrane)
        self.assertEqual((fields["hetero_xy_option"], fields["hetero_lx"]), ("ratio", "100"))
        self.assertEqual(fields["lipid_ratio[upper][popc]"], "1")
        self.assertNotIn("lipid_number[upper][popc]", fields)

    def test_step_three_extras(self):
        membrane = {"size": "length", "length_A": 100, "upper": "POPC=1", "lower": "POPC=1", "box": "hexagonal",
                    "hydration_number": 40, "protein_projection": ["lower"], "optimized_dag_charges": True,
                    "lipid_areas": {"POPC": 65}}
        page = form(SIZE, 3)
        sent = dict(merged_form_data(page, steps.size_fields(page, membrane)))
        self.assertEqual((sent["hetero_boxtype"], sent["hetero_z_option"], sent["hetero_nhydration"]), ("hexa", "nhydration", "40"))
        self.assertEqual((sent.get("prot_projection_upper"), sent["prot_projection_lower"], sent["optimized_dag"]), (None, "on", "on"))
        self.assertNotIn("optimized_tag", sent)
        self.assertEqual((sent["lipid_ratio[area][popc]"], sent["lipid_number[area][popc]"], sent["lipid_ratio[area][pope]"]),
                         ("65", "65", "58.8"))
        with self.assertRaises(ToolError) as caught:
            steps.size_fields(page, {**membrane, "lipid_areas": {"DOPC": 70}})
        self.assertEqual(caught.exception.key, "membrane.lipid_unavailable")
        with self.assertRaises(ToolError) as caught:
            steps.size_fields(form(SIZE.replace('<option value="hexa">Hexagonal</option>', ""), 3), membrane)
        self.assertEqual(caught.exception.params["value"], "hexa")

    def test_unknown_lipid_and_fractional_count_are_refused(self):
        with self.assertRaises(ToolError) as caught:
            steps.size_fields(form(SIZE, 3), {"upper": "DOPC=10", "lower": "POPC=10", "water_padding_A": 22.5})
        self.assertEqual(caught.exception.key, "membrane.lipid_unavailable")
        self.assertIn("DOPC", caught.exception.params["names"])
        with self.assertRaises(ToolError) as caught:
            steps.size_fields(form(SIZE, 3), {"upper": "POPC=10.5", "lower": "POPC=10", "water_padding_A": 22.5})
        self.assertEqual(caught.exception.key, "membrane.count_integer")

    def test_components_post_the_ion_rows_the_browser_posts(self):
        page = form(COMPONENTS, 4)
        fields = steps.component_fields(page, {"type": "KCl", "concentration_M": 0.15, "placement": "monte_carlo"},
                                        catalog=CATALOG)
        pairs = merged_form_data(page, fields)
        self.assertEqual([v for k, v in pairs if k == "cations[]"], ["none", "POT"])
        self.assertEqual([v for k, v in pairs if k == "anions[]"], ["none", "CLA"])
        self.assertEqual([v for k, v in pairs if k == "ion_conc[]"], ["0.15"])
        self.assertEqual(json.loads(dict(pairs)["custom_ion_type[]"]),
                         {"anion": "CLA", "cation": "POT", "negval": 1, "posval": 1})
        self.assertEqual(dict(pairs)["method"], "replacement")
        self.assertEqual(dict(pairs)["ion_method"], "mc")
        self.assertEqual(dict(pairs)["check_penetration"], "1")
        # Ion fields exactly as the browser posted them (web-capture/04-components-form.json).
        ion_names = ("method", "check_penetration", "neutral_index", "ion_checked", "ion_method", "cations[]", "anions[]",
                     "custom_ion_type[]", "ion_conc[]", "is_neutralizing", "nion_calc")
        browser = [("method", "replacement"), ("check_penetration", "1"), ("neutral_index", "0"), ("ion_checked", "1"),
                   ("ion_method", "mc"), ("cations[]", "none"), ("anions[]", "none"),
                   ("custom_ion_type[]", '{"anion":"CLA","cation":"POT","negval":1,"posval":1}'),
                   ("cations[]", "POT"), ("anions[]", "CLA"), ("ion_conc[]", "0.15"), ("is_neutralizing", "on"),
                   ("nion_calc", "conc")]
        self.assertEqual(sorted((k, v) for k, v in pairs if k in ion_names), sorted(browser))
        for name in ("cations[]", "anions[]"):  # PHP keeps per-name order: the template row first
            self.assertEqual([v for k, v in pairs if k == name], [v for k, v in browser if k == name])

    def test_components_refuse_an_unoffered_ion_method(self):
        page = form(COMPONENTS.replace('<option value="mc">Monte-Carlo</option>', ""), 4)
        with self.assertRaises(ToolError) as caught:
            steps.component_fields(page, {"type": "KCl", "concentration_M": 0.15, "placement": "monte_carlo"},
                                   catalog=CATALOG)
        self.assertEqual(caught.exception.params["field"], "ion_method")

    def test_several_salts_become_one_browser_row_each_with_the_neutralizing_salt_first(self):
        page = form(COMPONENTS, 4)
        ions = {"placement": "distance", "salts": [
            {"cation": "POT", "anion": "CLA", "concentration_M": 0.15, "neutralizing": False},
            {"cation": "SOD", "anion": "PO4", "concentration_M": 0.01, "neutralizing": True}]}
        pairs = merged_form_data(page, steps.component_fields(page, ions, {}, CATALOG))
        # The website neutralizes with the first row whatever neutral_index says (live run, 2026-12-05).
        self.assertEqual([v for k, v in pairs if k == "cations[]"], ["none", "SOD", "POT"])
        self.assertEqual([v for k, v in pairs if k == "anions[]"], ["none", "PO4", "CLA"])
        self.assertEqual([v for k, v in pairs if k == "ion_conc[]"], ["0.01", "0.15"])
        # Na3PO4: one phosphate per three sodium ions, as ions_widget.js computes it.
        self.assertEqual(json.loads([v for k, v in pairs if k == "custom_ion_type[]"][0]),
                         {"anion": "PO4", "cation": "SOD", "negval": 3, "posval": 1})
        self.assertEqual((dict(pairs)["neutral_index"], dict(pairs)["is_neutralizing"]), ("0", "on"))
        self.assertEqual(dict(pairs)["check_penetration"], "1")  # always on, as in the browser
        self.assertEqual(dict(pairs)["ion_method"], "dist")

    def test_ions_are_checked_against_the_page_catalogue(self):
        page = form(COMPONENTS, 4)
        ions = {"placement": "distance", "salts": [{"cation": "ZN2", "anion": "CLA", "concentration_M": 0.1, "neutralizing": True}]}
        for catalog in (None, {"CLA": -1}, {**CATALOG, "ZN2": 1}):
            with self.subTest(catalog=catalog), self.assertRaises(ToolError) as caught:
                steps.component_fields(page, ions, catalog=catalog)
            self.assertEqual(caught.exception.key, "membrane.ion_catalog_changed")
        script = '<script>var all_ions = {"ZN2":{"atoms":["ZN2"],"charge":2},"CLA":{"atoms":["CLA"],"charge":-1}};\n</script>'
        self.assertEqual(steps.page_ion_catalog(script), {"ZN2": 2, "CLA": -1})
        self.assertIsNone(steps.page_ion_catalog("<script>var other = 1;</script>"))

    def test_insertion_is_refused_when_the_page_disables_it(self):
        ions = {"type": "KCl", "concentration_M": 0.15, "placement": "distance"}
        with self.assertRaises(ToolError) as caught:
            steps.component_fields(form(COMPONENTS, 4), ions, {"method": "insertion"}, CATALOG)
        self.assertEqual(caught.exception.key, "membrane.insertion_unavailable")
        enabled = form(COMPONENTS.replace('value="insertion" disabled', 'value="insertion"'), 4)
        self.assertEqual(steps.component_fields(enabled, ions, {"method": "insertion"}, CATALOG)["method"], "insertion")

    def test_amber_step_six_is_confirmed_by_the_amber_input_files(self):
        # With AMBER force fields the step-6 page lists amber/*.mdin and no CHARMM inputs (2026-12-05).
        base = "https://www.charmm-gui.org/uploaded_pdb/123/"
        amber = [base + "step5_input.out", base + "amber/step6.1_equilibration.mdin", base + "amber/step7_production.mdin"]
        self.assertTrue(steps.stage_ran(amber, "123", "inputs", amber=True))
        self.assertFalse(steps.stage_ran(amber, "123", "inputs"))
        self.assertFalse(steps.stage_ran(amber[:1], "123", "inputs", amber=True))
        self.assertTrue(steps.stage_ran([base + "step5_assembly.psf", base + "step5_assembly.crd", base + "step5_assembly.pdb"],
                                        "123", "assemble", amber=True))

    def test_penetration_findings_are_read_from_the_page(self):
        # Text of the page after the lipid build in the second CLI run (2026-12-04).
        html = ('<form><h4>Check lipid pentration</h4>The protein surface penetration check finds ...<p>'
                'Protein surface penetration:\n<div class="indent"><pre>\n- HETA 1 LIG C26 C24\n- MEMB 209 POPG C13 OC3\n\n</pre></div>\n'
                'Lipid ring penetration:\n<div class="indent"><pre>\nNo lipid ring penetration is found.\n</pre></div>\n'
                '<p><h4>Building Ion and Waterbox</h4>Membrane components are generated.</form>')
        self.assertEqual(steps.penetration_report(html),
                         {"protein_surface": ["HETA 1 LIG C26 C24", "MEMB 209 POPG C13 OC3"], "lipid_ring": []})
        self.assertIsNone(steps.penetration_report("<form>Building Ion and Waterbox</form>"))

    def test_water_and_ion_page_must_offer_no_choices(self):
        hidden = '<input type="hidden" name="watbox_checked" value="1"><input type="hidden" name="ion_checked" value="1">'
        self.assertEqual(steps.water_ion_fields(form(hidden, 4)), {})
        with self.assertRaises(ToolError) as caught:
            steps.water_ion_fields(form(hidden + '<input type="checkbox" name="new_option" value="1">', 4))
        self.assertEqual(caught.exception.key, "membrane.form_changed")


# Step-6 form as recorded on 2026-12-04.
INPUTS = ('<input type="hidden" name="method" value="replacement"><input type="hidden" name="lconjtypes[0]" value="Array">'
          '<select name="fftype"><option value="c36m" selected>CHARMM36m</option><option value="c36">CHARMM36</option>'
          '<option value="amber">AMBER</option></select>'
          + "".join(f'<input type="checkbox" name="{n}" value="1">' for n in (
              "charmmff_wyf_checked", "charmmff_hmr_checked", "charmmff_cam_checked", "amberff_hmr_checked", "amberff_ion_checked"))
          + "".join(f'<select name="amberff[{name}]">' + "".join(f'<option value="{v}">{v}</option>' for v in values) + '</select>'
                    for name, values in (("prot", ("FF19SB", "FF14SB", "FF14SBonlysc")), ("dna", ("OL15", "BSC1")),
                                         ("rna", ("OL3", "YIL", "Shaw")), ("glycan", ("GLYCAM_06j",)),
                                         ("lipid", ("Lipid21", "SLipids", "Lipid17")), ("water", ("OPC", "TIP3P", "TIP4PEW", "TIP4PD")),
                                         ("ligand", ("GAFF2", "GAFF", "OpenFF")), ("ligand_charge", ("bcc", "abcg2", "gas", "mul"))))
          + '<input type="checkbox" name="charmm_mini" value="1" checked>'
          + "".join(f'<input type="checkbox" name="{n}" value="1">' for n in (
              "namd_checked", "gmx_checked", "amb_checked", "omm_checked", "comm_checked", "gns_checked",
              "dms_checked", "lammps_checked", "tinker_checked", "p21_checked", "domdec_checked"))
          + '<input type="radio" name="fft" value="1" checked><input type="radio" name="fft" value="0">'
          + "".join(f'<input type="text" name="{n}" value="">' for n in ("fftx", "ffty", "fftz"))
          + "".join(f'<input type="radio" name="ensemble" value="{v}"{" checked" if v == "npt" else ""}>'
                    for v in ("nvt", "npt", "npat", "npgt"))
          + '<input type="text" name="surface_tension" value="0"><input type="text" name="temperature" value="303.15">')
CHECKLIST = {"force_field": "c36m", "engines": ["gromacs"], "hmr": True, "wyf": True,
             "temperature_K": 303.15, "ensemble": "npt"}


class LaterStepTests(unittest.TestCase):
    def test_assemble_page_has_nothing_to_choose(self):
        self.assertEqual(steps.assemble_fields(form('<input type="hidden" name="method" value="replacement">', 5)), {})
        with self.assertRaises(ToolError):
            steps.assemble_fields(form('<input type="checkbox" name="new_option">', 5))

    def test_checklist_settings_post_what_the_browser_posted(self):
        page = form(INPUTS, 6)
        pairs = merged_form_data(page, steps.input_fields(page, CHECKLIST))
        sent = {k: v for k, v in pairs if not k.startswith("amberff")}
        # Recorded FormData of the live page after ticking WYF, HMR and GROMACS.
        self.assertEqual(sent, {"jobid": "123", "project": "membrane_bilayer", "method": "replacement",
                                "lconjtypes[0]": "Array", "fftype": "c36m", "charmmff_wyf_checked": "1",
                                "charmmff_hmr_checked": "1", "charmm_mini": "1", "gmx_checked": "1", "fft": "1",
                                "fftx": "", "ffty": "", "fftz": "", "ensemble": "npt", "surface_tension": "0",
                                "temperature": "303.15"})
        self.assertEqual(len(pairs), len(set(k for k, _ in pairs)))

    def test_options_can_turn_default_checkboxes_off_and_pick_engines(self):
        page = form(INPUTS, 6)
        options = dict(CHECKLIST, engines=["namd", "openmm"], hmr=False, charmm_minimization=False,
                       ensemble="npgt", surface_tension=20, temperature_K=310)
        sent = dict(merged_form_data(page, steps.input_fields(page, options)))
        self.assertNotIn("charmm_mini", sent)
        self.assertNotIn("charmmff_hmr_checked", sent)
        self.assertNotIn("gmx_checked", sent)
        self.assertEqual((sent["namd_checked"], sent["omm_checked"]), ("1", "1"))
        self.assertEqual((sent["ensemble"], sent["surface_tension"], sent["temperature"]), ("npgt", "20", "310"))

    def test_amber_sends_its_force_field_choices_and_no_charmm_options(self):
        page = form(INPUTS, 6)
        amber = {"protein": "FF14SB", "lipid": "Lipid21", "water": "TIP3P", "ligand": "GAFF2", "ligand_charge": "abcg2",
                 "ion_12_6_4": True}
        options = dict(CHECKLIST, force_field="amber", engines=["amber", "gromacs"], wyf=False, amber=amber)
        sent = dict(merged_form_data(page, steps.input_fields(page, options)))
        self.assertEqual((sent["fftype"], sent["amberff[prot]"], sent["amberff[water]"], sent["amberff[ligand_charge]"]),
                         ("amber", "FF14SB", "TIP3P", "abcg2"))
        self.assertEqual((sent["amberff[dna]"], sent["amberff[rna]"]), ("OL15", "OL3"))  # page defaults
        self.assertEqual((sent["amberff_hmr_checked"], sent["amberff_ion_checked"]), ("1", "1"))
        for name in ("charmmff_hmr_checked", "charmmff_wyf_checked", "charmmff_cam_checked"):
            self.assertNotIn(name, sent)
        self.assertEqual((sent["amb_checked"], sent["gmx_checked"]), ("1", "1"))
        with self.assertRaises(ToolError) as caught:
            steps.input_fields(page, dict(options, amber=dict(amber, lipid="Lipid14")))
        self.assertEqual(caught.exception.params["field"], "amberff[lipid]")

    def test_charmm_extras_and_an_explicit_pme_grid(self):
        page = form(INPUTS, 6)
        options = dict(CHECKLIST, multisite_calcium=True, charmm_p21=True, charmm_domdec=True, pme_grid=[96, 96, 100])
        sent = dict(merged_form_data(page, steps.input_fields(page, options)))
        self.assertEqual([sent[name] for name in ("charmmff_cam_checked", "p21_checked", "domdec_checked")], ["1", "1", "1"])
        self.assertEqual([sent[name] for name in ("fft", "fftx", "ffty", "fftz")], ["0", "96", "96", "100"])
        with self.assertRaises(ToolError) as caught:
            steps.input_fields(form(INPUTS.replace('<input type="checkbox" name="p21_checked" value="1">', ""), 6),
                               dict(CHECKLIST, charmm_p21=True))
        self.assertEqual(caught.exception.params["field"], "p21_checked")

    def test_unsupported_choices_and_new_controls_are_refused(self):
        page = form(INPUTS, 6)
        for options in (dict(CHECKLIST, force_field="opls"), dict(CHECKLIST, engines=[]),
                        dict(CHECKLIST, engines=["gromacs", "cp2k"]), dict(CHECKLIST, ensemble="nph")):
            with self.subTest(options=options), self.assertRaises(ToolError) as caught:
                steps.input_fields(page, options)
            self.assertEqual(caught.exception.key, "membrane.option_missing")
        with self.assertRaises(ToolError) as caught:
            steps.input_fields(form(INPUTS + '<input type="checkbox" name="rest_checked" value="1">', 6), CHECKLIST)
        self.assertEqual(caught.exception.key, "membrane.form_changed")


BASE = "https://www.charmm-gui.org/"


def page(next_step, files=(), body="", job="123", formstop=0):
    links = "".join(f'<a href="/uploaded_pdb/{job}/{name}">{name}</a>' for name in files)
    return (f"<html><script>var formstop = {formstop};</script>{links}"
            f'<form method="post" action="?doc=input/membrane.bilayer&step={next_step}">'
            f'<input type="hidden" name="jobid" value="{job}"><input type="hidden" name="project" value="membrane_bilayer">'
            f"{body}</form></html>")


SIZE_DONE = ("step2_orient.pdb", "step3_packing.pdb")
LIPIDS_DONE = SIZE_DONE + ("step4_lipid.pdb", "step4_components.str")
WATER_DONE = LIPIDS_DONE + ("step4.2_waterbox.crd", "step4.3_ion.pdb")
WATER_FORM = '<input type="hidden" name="watbox_checked" value="1"><input type="hidden" name="ion_checked" value="1">'
# Observed for step=6 of a job whose step 5 had not run.
AUTO_SUBMIT = ('<form name="msg_form" method="post" action="?doc=input/membrane.bilayer&step=5">'
               '<input type="hidden" name="jobid" value="123"></form><script>document.msg_form.submit();</script>')


class Response:
    def __init__(self, text, url=BASE + "?doc=input/membrane.bilayer"):
        self.text, self.url = text, url


class FakeWeb:
    def __init__(self, pages):
        self.pages, self.gets = list(pages), []

    def request(self, method, target, params=None):
        assert method == "GET"
        self.gets.append(dict(params))
        return self.pages.pop(0)


class SizeCalculationTests(unittest.TestCase):
    LENGTH = {"size": "length", "upper": "POPE:POPG=7:3", "lower": "POPE:POPG=7:3", "length_A": 110, "water_padding_A": 22.5}

    def test_calculator_gets_the_form_without_unselected_lipid_rows(self):
        pairs = [("jobid", "1"), ("hetero_lx", "110"), ("lipid_ratio[upper][pope]", "7"), ("lipid_number[upper][pope]", "0"),
                 ("lipid_ratio[area][pope]", "58.8"), ("lipid_ratio[name][pope]", "POPE"), ("lipid_ratio[lower][popg]", "3"),
                 ("lipid_number[area][popg]", "64"), ("lipid_ratio[upper][dopc]", "0"), ("lipid_ratio[area][dopc]", "67.4"),
                 ("lipid_number[lower][chl1]", "0.5")]
        kept = steps.size_calculation_pairs(pairs)
        self.assertEqual([key for key, _ in kept], ["jobid", "hetero_lx", "lipid_ratio[upper][pope]", "lipid_number[upper][pope]",
                                                    "lipid_ratio[area][pope]", "lipid_ratio[name][pope]", "lipid_ratio[lower][popg]",
                                                    "lipid_number[area][popg]", "area_updated"])
        self.assertEqual(kept[-1], ("area_updated", "size"))

    def test_counts_from_the_calculator_fill_the_step_3_fields_like_the_page_script(self):
        header = json.dumps({"upper": {"pope": 128, "popg": 55}, "lower": {"pope": 116, "popg": 50},
                             "area": {"pope": "58.8", "popg": "64"}, "valid": True, "area_updated": "size"})
        fields, counts = steps.size_from_calculation(header, self.LENGTH)
        self.assertEqual(counts["upper"], {"pope": 128, "popg": 55})
        self.assertEqual(fields["lipid_number[lower][popg]"], "50")
        self.assertEqual(fields["lipid_ratio[upper][pope]"], "7")
        self.assertEqual(fields["lipid_number[area][popg]"], fields["lipid_ratio[area][popg]"])
        flagged = json.loads(header)
        flagged["valid"] = False
        self.assertFalse(steps.size_from_calculation(json.dumps(flagged), self.LENGTH)[1]["valid"])
        # Recorded live (2026-12-04) after the result tables.
        self.assertEqual(steps.size_calculation_message(
            "Calculated Number of Lipids:<table><tr><td>POPE</td></tr></table>Calculated XY System Size:<table></table>"
            "&nbsp; The lowerleaflet can have more lipids<br>If there are errors on the next page, the XY system size may need to be increased."),
            "The lowerleaflet can have more lipids If there are errors on the next page, the XY system size may need to be increased.")
        for bad in ("not json", json.dumps({"upper": {"pope": 1, "popg": 1}, "lower": {"pope": 1, "popg": 1}, "area": {}, "valid": "no"}),
                    json.dumps({"upper": {"pope": 128, "popg": 0}, "lower": {"pope": 116, "popg": 50}, "area": {}, "valid": True}),
                    json.dumps({"upper": {"pope": 1, "popg": 1, "dopc": 2}, "lower": {"pope": 1, "popg": 1}, "area": {}, "valid": True})):
            with self.subTest(bad=bad), self.assertRaises(ToolError):
                steps.size_from_calculation(bad, self.LENGTH)


class EvidenceTests(unittest.TestCase):
    def test_a_stage_ran_only_when_all_its_files_are_in_the_jobs_folder(self):
        urls = [BASE + "uploaded_pdb/123/" + name for name in WATER_DONE]
        self.assertTrue(steps.stage_ran(urls, "123", "water_ions"))
        self.assertFalse(steps.stage_ran(urls[:-1], "123", "water_ions"))
        self.assertFalse(steps.stage_ran([BASE + "uploaded_pdb/999/step3_packing.pdb"], "123", "size"))

    def test_self_submitting_page_is_detected_but_button_handlers_are_not(self):
        self.assertTrue(steps.is_auto_submit(AUTO_SUBMIT))
        self.assertFalse(steps.is_auto_submit("<script>function next(){ form.submit(); }</script>"))


class MembraneRunTests(unittest.TestCase):
    def setUp(self):
        import shutil
        import tempfile
        from pathlib import Path
        self.directory = Path(tempfile.mkdtemp(prefix="membrane-run-")).resolve()
        self.addCleanup(shutil.rmtree, self.directory)
        self.saves = 0

    def run_for(self, stage, pages, submitted_from="original.html"):
        from molsysforge.pipeline.membrane_web import MembraneRun

        def save(directory, manifest):
            self.saves += 1
        manifest = {"source_job_id": "123", "config": {},
                    "membrane_web": {"page": str(self.directory / submitted_from), "submitted": stage, "completed": []}}
        web = FakeWeb(pages)
        run = MembraneRun(self.directory, manifest, web, save)
        run.root.mkdir(exist_ok=True)
        return run, web

    def test_next_form_without_the_stages_files_is_a_refusal_not_completion(self):
        # The recovery page of step 3 renders the step-4 form even if step 3 never ran.
        run, web = self.run_for("size", [Response(page(4, files=("step2_orient.pdb",),
                                                       body='<select name="ion_method"></select>'))])
        response, intent = run._paths("size")
        intent.write_text("{}")
        with self.assertRaises(ToolError) as caught:
            run._await("size", wait=True, interval=0, deadline=float("inf"))
        self.assertEqual(caught.exception.key, "membrane.step_refused")
        self.assertEqual(web.gets, [steps.recovery_params("123", 3)])
        self.assertEqual(run.record["page"], str(self.directory / "original.html"))  # resubmit from the same form
        self.assertIsNone(run.record["submitted"])
        self.assertFalse(intent.exists())
        self.assertEqual(len(list(run.root.glob("2-size-response.intent.refused-*.json"))), 1)

    def test_files_and_next_form_complete_a_stage_after_busy_polls(self):
        busy = Response("limited", BASE + "?doc=limited")
        done = Response(page(4, files=LIPIDS_DONE, body=WATER_FORM))
        run, web = self.run_for("components", [busy, done])
        self.assertTrue(run._await("components", wait=True, interval=0, deadline=float("inf")))
        self.assertEqual(run.record["completed"], ["components"])
        self.assertIsNone(run.record["submitted"])
        self.assertEqual(web.gets, [steps.recovery_params("123", 4)] * 2)
        from molsysforge.pipeline.membrane_web import _form
        with open(run.record["page"], encoding="utf-8") as handle:
            self.assertEqual(steps.stage_of(_form(handle.read())), "water_ions")

    def test_water_and_ions_need_their_files_before_assembly(self):
        early = Response(page(5, files=LIPIDS_DONE))
        run, _ = self.run_for("water_ions", [early])
        with self.assertRaises(ToolError) as caught:
            run._await("water_ions", wait=True, interval=0, deadline=float("inf"))
        self.assertEqual(caught.exception.key, "membrane.step_refused")
        run, _ = self.run_for("water_ions", [Response(page(5, files=WATER_DONE))])
        self.assertTrue(run._await("water_ions", wait=True, interval=0, deadline=float("inf")))

    def test_files_with_an_unexpected_next_form_stop_the_run(self):
        run, _ = self.run_for("components", [Response(page(5, files=LIPIDS_DONE))])
        with self.assertRaises(ToolError) as caught:
            run._await("components", wait=True, interval=0, deadline=float("inf"))
        self.assertIn(t("membrane.next_form_unexpected"), caught.exception.params["reason"])
        self.assertEqual(run.record["submitted"], "components")
        self.assertEqual(run.manifest["state"], "membrane_unrecognized")

    def test_assembly_and_inputs_are_each_submitted_once_until_built(self):
        from pathlib import Path
        from molsysforge.pipeline.membrane_web import MembraneRun
        start = self.directory / "after-water.html"
        start.write_text(page(5, files=WATER_DONE), encoding="utf-8")
        assembled = WATER_DONE + ("step5_assembly.psf", "step5_assembly.crd", "step5_assembly.pdb")
        responses = [page(6, files=assembled, body=INPUTS),
                     # Recorded last page: no step number, a form with an empty action, no formstop.
                     ("<html><script>var nstep = 6; var step = 'input';</script>"
                      + "".join(f'<a href="/uploaded_pdb/123/{name}">{name}</a>' for name in assembled + (
                          "step5_input.out", "step6.1_equilibration.inp", "step7_production.inp"))
                      + '<form method="post" action=""><input type="hidden" name="jobid" value="123">'
                        '<input type="hidden" name="project" value="membrane_bilayer"></form></html>')]

        class SubmittingWeb(FakeWeb):
            posts = []

            def submit_snapshot(self, snapshot, output, overrides=None):
                self.posts.append((Path(snapshot).name, dict(overrides)))
                output.with_suffix(".intent.json").write_text("{}")
                output.write_text(responses.pop(0), encoding="utf-8")
                return {"snapshot": str(output), "response_url": BASE + "?doc=input/membrane.bilayer"}
        manifest = {"source_job_id": "123", "config": {"simulation": CHECKLIST}}
        web = SubmittingWeb([])
        run = MembraneRun(self.directory, manifest, web, lambda directory, manifest: None)
        run.advance(start, wait=False, interval=10, max_wait=60)
        self.assertEqual(manifest["state"], "membrane_built")
        self.assertEqual(run.record["completed"], ["assemble", "inputs"])
        self.assertEqual([name for name, _ in web.posts], ["after-water.html", "5-assemble-response.html"])
        self.assertEqual(web.posts[1][1]["gmx_checked"], "1")
        self.assertEqual(web.gets, [])  # both POST responses proved their stage

    def test_timed_out_step_post_is_settled_by_gets_never_reposted(self):
        # The first CLI run: the step-6 POST outlived the 900 s read timeout.
        from pathlib import Path
        from molsysforge.pipeline.membrane_web import MembraneRun
        from molsysforge.remote.api import SubmissionUnknown
        start = self.directory / "after-assembly.html"
        assembled = WATER_DONE + ("step5_assembly.psf", "step5_assembly.crd", "step5_assembly.pdb")
        start.write_text(page(6, files=assembled, body=INPUTS), encoding="utf-8")
        finished = ("<html><script>var nstep = 6; var step = 'input';</script>"
                    + "".join(f'<a href="/uploaded_pdb/123/{name}">{name}</a>' for name in assembled + (
                        "step5_input.out", "step6.1_equilibration.inp", "step7_production.inp"))
                    + '<form method="post" action=""><input type="hidden" name="jobid" value="123"></form></html>')

        class TimingOutWeb(FakeWeb):
            posts = 0

            def submit_snapshot(self, snapshot, output, overrides=None):
                TimingOutWeb.posts += 1
                output.with_suffix(".intent.json").write_text("{}")
                raise SubmissionUnknown("Website request failed after a POST attempt; its outcome is unknown. No automatic resubmission.",
                                        cause_category="transient_network")
        manifest = {"source_job_id": "123", "config": {"simulation": CHECKLIST},
                    "membrane_web": {"page": str(start), "submitted": None,
                                     "completed": ["orientation", "size", "components", "water_ions", "assemble"]}}
        # Seen live: while step 6 runs, its page carries this message in #error_msg.
        running = page(6, files=assembled) + '<div id=\'error_msg\'>' + steps.RUNNING + '</div>'
        web = TimingOutWeb([Response(BASE + "?doc=limited", url=BASE + "?doc=limited"), Response(running), Response(finished)])
        # The same run settles the step by GETs; nothing is posted twice.
        MembraneRun(self.directory, manifest, web, lambda *a: None).advance(start, wait=True, interval=0, max_wait=60)
        self.assertEqual(manifest["state"], "membrane_built")
        self.assertEqual(TimingOutWeb.posts, 1)
        self.assertEqual([get["step"] for get in web.gets], ["6", "6", "6"])
        self.assertEqual(manifest["membrane_web"]["unanswered_posts"], [{"stage": "inputs", "cause_category": "transient_network"}])
        self.assertFalse(steps.is_running(running.replace(steps.RUNNING, "Input generation failed.")))

    def test_failed_step_reported_in_the_post_response_stops_instead_of_being_resubmittable(self):
        # Second CLI run: step 3 answered with a CHARMM error; its recovery page
        # afterwards looked idle without step-3 files, i.e. like a refusal.
        from pathlib import Path
        from molsysforge.pipeline.membrane_web import MembraneRun
        start = self.directory / "after-orientation.html"
        start.write_text(page(3, files=("step2_orient.pdb",), body=SIZE), encoding="utf-8")
        failed = (page(3, files=("step2_orient.pdb", "step3_size.str")) +
                  "<div id='error_msg'>The number of lipid is too small. Please increase your system size.</div>"
                  # Output excerpt shape of the step-6 failure on 2026-12-05.
                  "<pre>*** LEVEL  1 WARNING *** BOMLEV IS    0\n ** ERROR IN SHAKEA ** DEVIATION IN SHAKE TOO LARGE\n"
                  " ** ERROR IN SHAKEA ** DEVIATION IN SHAKE TOO LARGE\nABNORMAL TERMINATION</pre>")

        class FailingWeb(FakeWeb):
            posts = 0

            def submit_snapshot(self, snapshot, output, overrides=None):
                FailingWeb.posts += 1
                output.with_suffix(".intent.json").write_text("{}")
                output.write_text(failed, encoding="utf-8")
                return {"snapshot": str(output), "response_url": BASE + "?doc=input/membrane.bilayer"}
        manifest = {"source_job_id": "123", "config": {"membrane": {"size": "counts", "upper": "POPC=10", "lower": "POPC=10", "water_padding_A": 22.5}},
                    "membrane_web": {"page": str(start), "submitted": None, "completed": ["orientation"]}}
        web = FailingWeb([])
        with self.assertRaises(ToolError) as caught:
            MembraneRun(self.directory, manifest, web, lambda *a: None).advance(start, wait=True, interval=0, max_wait=60)
        self.assertEqual(caught.exception.category, "remote_failure")
        self.assertIn("too small", str(caught.exception) + json.dumps(caught.exception.as_dict()))
        self.assertIn("size step failed", str(caught.exception))
        self.assertEqual(manifest["membrane_web"]["failure"],
                         {"stage": "size", "charmm_errors": ["** ERROR IN SHAKEA ** DEVIATION IN SHAKE TOO LARGE"]})
        self.assertEqual(manifest["state"], "membrane_failed")
        self.assertEqual((FailingWeb.posts, web.gets), (1, []))
        self.assertFalse(list(Path(self.directory).rglob("*.refused-*")))
        self.assertIsNone(manifest["membrane_web"]["submitted"])

    def test_box_length_mode_asks_the_calculator_before_posting_step_3(self):
        from pathlib import Path
        from molsysforge.pipeline.membrane_web import MembraneRun
        start = self.directory / "after-orientation.html"
        start.write_text(page(3, files=("step2_orient.pdb",), body=SIZE), encoding="utf-8")
        header = json.dumps({"upper": {"pope": 128, "popg": 55}, "lower": {"pope": 116, "popg": 50},
                             "area": {"pope": "58.8", "popg": "64"}, "valid": True, "area_updated": "size"})

        class Answer:
            status_code, url, text, headers = 200, BASE + "?doc=input/membrane.bilayer.size", "<table></table>", {"X-JSON": header}

        class CalculatingWeb(FakeWeb):
            posted, calculated = [], []

            def request(self, method, target, params=None, data=None):
                if method == "POST":
                    self.calculated.append((target, dict(data)))
                    return Answer()
                return super().request(method, target, params)

            def submit_snapshot(self, snapshot, output, overrides=None):
                self.posted.append(dict(overrides))
                output.with_suffix(".intent.json").write_text("{}")
                output.write_text(page(4, files=SIZE_DONE, body='<select name="ion_method"></select>'), encoding="utf-8")
                return {"snapshot": str(output), "response_url": BASE + "?doc=input/membrane.bilayer"}
        membrane = dict(SizeCalculationTests.LENGTH)
        manifest = {"source_job_id": "123", "config": {"membrane": membrane},
                    "membrane_web": {"page": str(start), "submitted": None, "completed": ["orientation"]}}
        web = CalculatingWeb([])
        run = MembraneRun(self.directory, manifest, web, lambda *a: None)
        with self.assertRaises(KeyError):  # stops at step 4, whose ion settings this test leaves out
            run.advance(start, wait=False, interval=10, max_wait=60)
        self.assertEqual(manifest["membrane_web"]["completed"], ["orientation", "size"])
        target, sent = web.calculated[0]
        self.assertEqual((target, sent["hetero_xy_option"], sent["hetero_lx"], sent["area_updated"]),
                         (steps.SIZE_CALCULATOR, "ratio", "110", "size"))
        self.assertNotIn("lipid_ratio[upper][popc]", sent)
        self.assertEqual((web.posted[0]["lipid_number[upper][pope]"], web.posted[0]["lipid_number[lower][popg]"]), ("128", "50"))
        self.assertEqual(manifest["membrane_web"]["size_calculation"]["lower"], {"pope": 116, "popg": 50})
        self.assertEqual(len(list(run.root.glob("size-calculation-*.json"))), 1)

    def test_known_website_notice_does_not_fail_a_finished_step(self):
        # Seen on the first CLI run: the step-3 result page carries this notice in #error_msg.
        notice = '<div id="error_msg">' + steps.NOTICES[0] + '</div>'
        components = '<select name="ion_method"></select>'
        run, _ = self.run_for("size", [Response(page(4, files=SIZE_DONE, body=components) + notice)])
        self.assertTrue(run._await("size", wait=True, interval=0, deadline=float("inf")))
        self.assertEqual(run.record["notices"], [steps.NOTICES[0]])
        other = '<div id="error_msg">Lipid packing failed.</div>'
        run, _ = self.run_for("size", [Response(page(4, files=SIZE_DONE, body=components) + other)])
        with self.assertRaises(ToolError):
            run._await("size", wait=True, interval=0, deadline=float("inf"))
        self.assertEqual(run.manifest["state"], "membrane_failed")

    def test_self_submitting_page_is_never_followed(self):
        run, web = self.run_for("water_ions", [Response(AUTO_SUBMIT)])
        with self.assertRaises(ToolError) as caught:
            run._await("water_ions", wait=True, interval=0, deadline=float("inf"))
        self.assertIn(t("membrane.auto_submit"), caught.exception.params["reason"])
        self.assertEqual(run.manifest["state"], "membrane_unrecognized")
        self.assertEqual(len(web.gets), 1)
        self.assertEqual(run.record["submitted"], "water_ions")


if __name__ == "__main__":
    unittest.main()
