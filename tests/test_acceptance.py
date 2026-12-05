import json
from pathlib import Path
import tempfile
import unittest

from molsysforge.pipeline.acceptance import (assess_acceptance, check_leaflets, check_web_settings,
                                       extract_cgenff_penalties, summarize_charmm_minimization)
from molsysforge.store.auth import ToolError


WORKSPACE = Path(__file__).resolve().parents[1]
REAL_SYSTEMS = list((WORKSPACE / "runs/crtw-full-build-corrected-ions/results/checks").glob("*/system"))


def pdb_atom(serial, resid, resname, atom, segment, z, element):
    line = list(" " * 80)
    line[:6] = "ATOM  "
    line[6:11] = f"{serial:5d}"
    line[12:16] = f"{atom:>4}"
    line[17:21] = f"{resname:<4}"
    line[22:27] = f"{resid:5d}"
    line[30:54] = f"{0.0:8.3f}{0.0:8.3f}{z:8.3f}"
    line[72:76] = f"{segment:<4}"
    line[76:78] = f"{element:>2}"
    return "".join(line)


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="charmm-acceptance-test-")).resolve()
        (self.root / "lig").mkdir()
        (self.root / "step3_size.str").write_text(" SET BOXTYPE  = RECT\n SET XTLTYPE  = TETRAGONAL\nSET NLIPTOP = 4\nSET NLIPBOT = 4\n"
                                                  "SET ZCEN = -8.425\n SET WBOXZ    = 22.5\n")
        self.write_coordinates()
        (self.root / "lig/lig.rtf").write_text("RESI LIG 0.000 ! param penalty= 1.4 ; charge penalty= 1.442\n")
        (self.root / "lig/lig.prm").write_text("BONDS\nCT CT 1 1 ! penalty= 1.4\nEND\n")
        (self.root / "step5_input.out").write_text(
            "MINI>        0  100.0000   0.0000  10.0000  0.01\n"
            " EPHI: WARNING. bent improper torsion angle is\n"
            "MINI>      100-944146.96916 12977.24220 2.69359 5.27394\n"
            "ABNER> Minimization exiting with number of steps limit (  100) exceeded.\n"
            "NORMAL TERMINATION BY NORMAL STOP\nMOST SEVERE WARNING WAS AT LEVEL 1\n")
        self.membrane = {"upper": "POPC:CHL1=3:1", "lower": "POPC:CHL1=3:1"}

    def write_coordinates(self, upper=None, lower=None, *, packing_upper=None, flip=None, explicit_elements=True):
        upper = upper or ["POPC", "POPC", "POPC", "CHL1"]
        lower = lower or ["POPC", "POPC", "POPC", "CHL1"]
        packing = (packing_upper or upper) + lower
        final_lines, packing_lines = [], []
        for i, name in enumerate(upper + lower, 1):
            z = 18 if i <= len(upper) else -18
            if flip == i:
                z *= -1
            atom, element = ("O3", "O") if name == "CHL1" else ("P", "P")
            final_lines.append(pdb_atom(i, i, name, atom, "MEMB", z, element if explicit_elements else ""))
            packing_lines.append(pdb_atom(i, i, packing[i - 1], "POLO", "HEAD", 12 if i <= len(upper) else -12, "P"))
        (self.root / "step5_assembly.pdb").write_text("\n".join(final_lines) + "\nEND\n")
        (self.root / "step3_packing_head.pdb").write_text("\n".join(packing_lines) + "\nEND\n")

    def web_archive(self, *, forcefield="c36m", wyf=True, hmr=1, dt="0.004", ref_t="303.15 303.15 303.15",
                    pcoupl="C-rescale", monte_carlo=False, engines=("gromacs",), ion_rows=(("POT", "CLA", 0.15),),
                    neutral_index=1, fft=(120, 120, 128), grid=None, charmm_keywords="", cam=False):
        # Shapes copied from the first CLI web build's archive (2026-12-04).
        files = ["default"] + (["stream/lipid/toppar_all36_lipid_cationpi_wyf.str"] if wyf else [])
        (self.root / "input.config.dat").write_text(json.dumps({"systype": "bilayer", "input": list(engines),
            "forcefield": {"type": forcefield, "files": files, "custom": ["lig/lig.rtf", "lig/lig.prm"]}, "hmr": hmr}))
        (self.root / "gromacs").mkdir(exist_ok=True)
        (self.root / "gromacs/step7_production.mdp").write_text(
            f"dt                      = {dt}\ntcoupl                  = v-rescale\nref_t                   = {ref_t}\n"
            f"pcoupl                  = {pcoupl}\npcoupltype              = semiisotropic\ncompressibility         = 4.5e-5  4.5e-5\n")
        (self.root / "step4.3_ion.inp").write_text("* GENERATES ION CONFORMATION USING MONTE-CARLO SIMULATION\n*\n"
                                                   + ("calc i = 1\nlabel domc\n" if monte_carlo else "label continue\n"))
        # step2.2_ions_count.str and checkfft.str as in the second CLI run's archive.
        rows = "".join(f"if @IN1 .eq. {i} set pos = {cation}\nif @IN1 .eq. {i} set neg = {anion}\n"
                       f"if @IN1 .eq. {i} set conc = {conc}\n" for i, (cation, anion, conc) in enumerate(ion_rows, 1))
        (self.root / "step2.2_ions_count.str").write_text(
            "* Number of each ion structure, as chosen by user;\n*\n\nset isusercation = 0\n" + rows
            + f"\n\nset neutral_index = {neutral_index}\nset niontypes = {len(ion_rows)}\n")
        (self.root / "checkfft.str").write_text("".join(f"set fft{axis} {value}\n" for axis, value in zip("xyz", fft)))
        # An explicit grid replaces @fftx in the equilibration inputs (seen 2026-12-05).
        ewald = ("       ewald pmew fftx %d ffty %d fftz %d  kappa .34 spline order 6\n" % tuple(grid) if grid else
                 "       ewald pmew fftx @fftx ffty @ffty fftz @fftz  kappa .34 spline order 6\n")
        for name in ("step6.1_equilibration.inp", "step6.2_equilibration.inp"):
            (self.root / name).write_text("* EQUILIBRATION\n" + ewald + charmm_keywords + "dyna leap start\n")
        (self.root / "gromacs/topol.top").write_text('#include "toppar/forcefield.itp"\n'
                                                      + ('#include "toppar/CAM.itp"\n' if cam else ""))
        return {"builder": "web", "membrane": {"size": "counts", "upper": "POPC:CHL1=3:1", "lower": "POPC:CHL1=3:1",
                                               "water_padding_A": 22.5},
                "ions": {"type": "KCl", "concentration_M": 0.15, "placement": "distance"},
                "simulation": {"force_field": "c36m", "engines": ["gromacs"], "hmr": True, "wyf": True,
                               "temperature_K": 303.15, "ensemble": "npt", "charmm_minimization": True}}

    def test_web_settings_are_confirmed_from_the_archive_not_from_finished_steps(self):
        config = self.web_archive()
        leaflets = check_leaflets(self.root, config["membrane"])["leaflets"]
        result = check_web_settings(self.root, config, leaflets)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["checks"]["ion_placement"]["archive"], "distance")
        for change, failed in ((dict(forcefield="c36"), "force_field"), (dict(wyf=False), "wyf"), (dict(dt="0.002"), "hmr"),
                               (dict(hmr=0), "hmr"), (dict(ref_t="310 310 310"), "temperature"), (dict(pcoupl="no"), "ensemble"),
                               (dict(monte_carlo=True), "ion_placement"), (dict(engines=("gromacs", "namd")), "engines")):
            with self.subTest(change=change):
                result = check_web_settings(self.root, self.web_archive(**change), leaflets)
                self.assertFalse(result["checks"][failed]["passed"])
                self.assertFalse(result["passed"])
        config["membrane"]["upper"] = "POPC:CHL1=2:2"  # same total, other counts
        self.assertFalse(check_web_settings(self.root, config, leaflets)["checks"]["lipid_counts"]["passed"])
        accepted = assess_acceptance(self.root, membrane=self.membrane, web=self.web_archive())
        self.assertTrue(accepted["checks"]["web_settings"]["passed"])
        self.assertTrue(accepted["checks"]["web_settings"]["blocking"])
        self.assertNotIn("web_settings", assess_acceptance(self.root, membrane=self.membrane)["checks"])

    def test_salt_rows_grid_and_charmm_keywords_are_read_from_the_archive(self):
        leaflets = check_leaflets(self.root, self.membrane)["leaflets"]
        # Posted with the neutralizing CaCl2 row first, as the website neutralizes with row 1.
        good = dict(ion_rows=(("CAL", "CLA", 0.02), ("POT", "CLA", 0.15)), grid=(96, 96, 100),
                    charmm_keywords="energy domdec gpu off\n", cam=True)
        config = self.web_archive(**good)
        config["ions"] = {"placement": "distance", "salts": [
            {"cation": "POT", "anion": "CLA", "concentration_M": 0.15, "neutralizing": False},
            {"cation": "CAL", "anion": "CLA", "concentration_M": 0.02, "neutralizing": True}]}
        config["simulation"].update(pme_grid=[96, 96, 100], charmm_domdec=True, multisite_calcium=True)
        result = check_web_settings(self.root, config, leaflets)
        self.assertTrue(result["passed"], result["checks"])
        self.assertEqual(result["checks"]["ion_rows"]["archive_neutralizing_row"], 1)
        self.assertEqual(result["checks"]["charmm_domdec"]["files_with_keyword"],
                         ["step6.1_equilibration.inp", "step6.2_equilibration.inp"])
        self.assertTrue(result["checks"]["multisite_calcium"]["archive_cam_topology"])
        for change in (dict(neutral_index=2), dict(ion_rows=(("POT", "CLA", 0.15), ("CAL", "CLA", 0.02))),
                       dict(ion_rows=(("CAL", "CLA", 0.02),)), dict(grid=None), dict(grid=(120, 120, 128)),
                       dict(ion_rows=(("CAL", "CLA", 0.05), ("POT", "CLA", 0.15))), dict(cam=False)):
            with self.subTest(change=change):
                self.web_archive(**{**good, **change})
                self.assertFalse(check_web_settings(self.root, config, leaflets)["passed"])
        # Keywords nobody asked for fail; requested ones the archive does not show are reported, not guessed.
        plain = self.web_archive(charmm_keywords="image p21\n")
        self.assertFalse(check_web_settings(self.root, plain, leaflets)["checks"]["charmm_p21"]["passed"])
        self.web_archive()
        plain["simulation"]["charmm_p21"] = True
        result = check_web_settings(self.root, plain, leaflets)
        self.assertEqual(result["checks"]["charmm_p21"]["status"], "not_verified")
        self.assertTrue(result["passed"] and result["warnings"])

    def test_penetration_contacts_are_review_items_and_amber_skips_cgenff(self):
        config = self.web_archive()
        (self.root / "step4_lipid_pentest.out").write_text(
            "%lipid ring penetration\n%protein surface penetration\n- HETA 1 LIG C26 C24\n- MEMB 209 POPG C13 OC3\n")
        result = assess_acceptance(self.root, membrane=self.membrane, web=config)
        penetration = result["checks"]["lipid_penetration"]
        self.assertEqual(penetration["contacts"], {"lipid_ring": [], "protein_surface": ["HETA 1 LIG C26 C24", "MEMB 209 POPG C13 OC3"]})
        self.assertFalse(penetration["blocking"])
        self.assertTrue(result["passed"] and result["review_required"])
        config = self.web_archive(forcefield="amber", wyf=False)
        amber = {"protein": "FF19SB", "lipid": "Lipid21", "water": "OPC", "ligand": "GAFF2", "ligand_charge": "gas",
                 "ion_12_6_4": True}
        config["simulation"].update(force_field="amber", wyf=False, amber=amber, engines=["amber", "gromacs"])
        # input.config.dat and comm.base.dat as in the AMBER CLI run's archive (2026-12-05).
        server = json.loads((self.root / "input.config.dat").read_text())
        server.update(input=["gromacs", "amber"], forcefield={
            "type": "amber", "files": ["leaprc.protein.ff19SB", "leaprc.lipid21", "leaprc.gaff2", "leaprc.water.opc",
                                       ["frcmod.ions1lm_1264_tip4pew", "parm"]],
            "custom": [["amber/ligand/lig/LIG.frcmod", "parm"]], "ltype": "Lipid21", "wtype": "OPC", "itype": "12-6-4"})
        (self.root / "input.config.dat").write_text(json.dumps(server))
        (self.root / "comm.base.dat").write_text("cd 'x/amber/ligand/lig'; antechamber -i LIG.pdb -fi pdb -o LIG.ac -fo ac "
                                                 "-at gaff2 -c gas -nc 0 -s 2 -pf y\ncd 'x'; antechamber -i LIG.ac -fi ac\n")
        result = assess_acceptance(self.root, membrane=self.membrane, web=config)
        self.assertEqual(result["checks"]["cgenff"]["status"], "not_applicable")
        web = result["checks"]["web_settings"]["checks"]
        self.assertTrue(web["amber"]["passed"], web["amber"])
        self.assertEqual(web["pme_grid"]["status"], "not_applicable")
        for change in (dict(protein="FF14SB"), dict(water="TIP3P"), dict(ligand_charge="bcc"), dict(ion_12_6_4=False),
                       dict(lipid="Lipid17"), dict(ligand="GAFF")):
            with self.subTest(change=change):
                config["simulation"]["amber"] = {**amber, **change}
                self.assertFalse(check_web_settings(self.root, config, None)["checks"]["amber"]["passed"])

    def test_box_and_water_thickness_come_from_step3_size(self):
        config = self.web_archive()
        leaflets = check_leaflets(self.root, config["membrane"])["leaflets"]
        result = check_web_settings(self.root, config, leaflets)
        self.assertTrue(result["checks"]["box"]["passed"] and result["checks"]["water_thickness"]["passed"])
        for change in (dict(box="hexagonal"), dict(water_padding_A=20.0)):
            with self.subTest(change=change):
                changed = {**config, "membrane": {**config["membrane"], **change}}
                self.assertFalse(check_web_settings(self.root, changed, leaflets)["passed"])
        # Options whose archive form is unobserved are reported for review.
        changed = {**config, "membrane": {**config["membrane"], "protein_projection": ["upper"],
                                          "orientation": {"rotate_x_deg": 5}}}
        changed["membrane"].pop("water_padding_A")
        changed["membrane"]["hydration_number"] = 40
        result = check_web_settings(self.root, changed, leaflets)
        self.assertEqual([result["checks"][name]["status"] for name in ("orientation", "hydration_number", "protein_projection")],
                         ["not_verified"] * 3)
        self.assertNotIn("water_thickness", result["checks"])
        self.assertTrue(result["passed"] and len(result["warnings"]) == 3)

    def test_unobserved_ensembles_are_reported_for_review_not_guessed(self):
        config = self.web_archive()
        config["simulation"]["ensemble"] = "npat"
        result = check_web_settings(self.root, config, check_leaflets(self.root, config["membrane"])["leaflets"])
        self.assertEqual(result["checks"]["ensemble"]["status"], "not_verified")
        self.assertTrue(result["warnings"])

    def test_matching_final_leaflet_counts_and_ratios(self):
        result = check_leaflets(self.root, self.membrane)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["leaflets"]["upper"]["lipid_counts"], {"POPC": 3, "CHL1": 1})
        self.assertFalse(result["checks"]["final_leaflet_side"]["box_ZCEN_used_as_midplane"])
        self.assertTrue(result["evidence"]["coordinates"]["sha256"])

    def test_explicit_penalty_files_still_require_matching_residue_summary(self):
        rtf, prm = self.root / "lig/cof.rtf", self.root / "lig/cof.prm"
        rtf.write_text("RESI COF 0 ! param penalty= 70 ; charge penalty= 2\n")
        prm.write_text("! penalty= 70\n")
        result = extract_cgenff_penalties(self.root, "COF", rtf_path=rtf, prm_path=prm)
        self.assertEqual(result["parameter_max"], 70)
        self.assertTrue(result["review_required"])
        result = extract_cgenff_penalties(self.root, "LIG", rtf_path=rtf, prm_path=prm)
        self.assertEqual(result["status"], "incomplete")

    def test_penalty_files_outside_extracted_system_are_refused(self):
        outside = Path(tempfile.mkdtemp(prefix="charmm-unrelated-evidence-")).resolve()
        rtf, prm = outside / "lig.rtf", outside / "lig.prm"
        rtf.write_text("RESI LIG 0 ! param penalty= 1 ; charge penalty= 1\n")
        prm.write_text("! penalty= 1\n")
        with self.assertRaisesRegex(ToolError, "inside"):
            extract_cgenff_penalties(self.root, "LIG", rtf_path=rtf, prm_path=prm)

    def test_mixed_ratio_allows_only_one_molecule_rounding(self):
        self.write_coordinates(upper=["POPC", "POPC", "CHL1", "CHL1"])
        result = check_leaflets(self.root, self.membrane)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["checks"]["upper_requested_ratio"]["count_deviations"], {"POPC": -1.0, "CHL1": 1.0})

    def test_wrong_ratio_not_masked_by_correct_total(self):
        self.write_coordinates(upper=["POPC", "CHL1", "CHL1", "CHL1"])
        result = check_leaflets(self.root, self.membrane)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["upper_requested_ratio"]["passed"])
        self.assertTrue(result["checks"]["final_residue_identity"]["passed"])

    def test_final_composition_must_match_packing_evidence(self):
        self.write_coordinates(packing_upper=["POPC", "POPC", "CHL1", "CHL1"])
        result = check_leaflets(self.root, self.membrane)
        self.assertFalse(result["checks"]["upper_packing_final_composition"]["passed"])

    def test_final_leaflet_flip_rejected(self):
        self.write_coordinates(flip=2)
        self.assertFalse(check_leaflets(self.root, self.membrane)["checks"]["final_leaflet_side"]["passed"])

    def test_missing_element_evidence_does_not_pass(self):
        self.write_coordinates(explicit_elements=False)
        self.assertFalse(check_leaflets(self.root, self.membrane)["checks"]["final_headgroup_identity"]["passed"])

    def test_conflicting_psf_element_is_not_hidden_by_pdb_label(self):
        atoms = []
        for i, resname in enumerate(["POPC", "POPC", "POPC", "CHL1"] * 2, 1):
            name, mass = ("O3", 15.999) if resname == "CHL1" else ("P", 30.974)
            atoms.append(f"{i} MEMB {i} {resname} {name} TYPE 0.0 {1.008 if i == 1 else mass} 0")
        (self.root / "step5_assembly.psf").write_text("PSF EXT\n8 !NATOM\n" + "\n".join(atoms) + "\n")
        result = check_leaflets(self.root, self.membrane)
        self.assertFalse(result["checks"]["final_headgroup_identity"]["passed"])

    def test_missing_declared_count_is_incomplete(self):
        (self.root / "step3_size.str").write_text("SET NLIPTOP = 4\n")
        result = assess_acceptance(self.root, membrane=self.membrane)
        self.assertFalse(result["passed"])
        self.assertEqual(result["checks"]["leaflets"]["status"], "incomplete")

    def test_penalties_are_review_metadata_not_physical_certificate(self):
        (self.root / "lig/lig.rtf").write_text("RESI LIG 0 ! param penalty= 75 ; charge penalty= 80\n")
        result = assess_acceptance(self.root, membrane=self.membrane)
        self.assertTrue(result["passed"])
        self.assertTrue(result["checks"]["cgenff"]["review_required"])
        self.assertFalse(result["checks"]["cgenff"]["blocking"])
        self.assertFalse(result["scientific_correctness_verified"])
        self.assertEqual(result["checks"]["cgenff"]["charge_max"], 80)
        self.assertFalse(extract_cgenff_penalties(self.root, review_threshold=100)["review_required"])

    def test_minimization_limit_warning_does_not_claim_convergence(self):
        result = summarize_charmm_minimization(self.root)
        self.assertTrue(result["passed"])
        self.assertEqual(result["minimization_stages"][-1]["last"]["cycle"], 100)
        self.assertAlmostEqual(result["minimization_stages"][-1]["last"]["grms"], 2.69359)
        self.assertEqual(result["warning_counts"]["bent_improper_torsion"], 1)
        self.assertFalse(result["minimization_convergence_verified"])
        self.assertFalse(result["equilibration_verified"])

    def test_abnormal_termination_blocks_even_if_normal_marker_also_exists(self):
        path = self.root / "step5_input.out"
        path.write_text(path.read_text() + "***** ABNORMAL TERMINATION *****\n")
        result = assess_acceptance(self.root, membrane=self.membrane)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["charmm_minimization"]["passed"])

    def test_adjacent_negative_fixed_width_minimization_fields(self):
        path = self.root / "step5_input.out"
        path.write_text(path.read_text().replace("MINI>      100", "MINI>       70 82230835.055-82557778.812  1377592.420       32.289\nMINI>      100"))
        result = summarize_charmm_minimization(self.root)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["warning_counts"].get("unparsed_minimization_rows", 0), 0)

    def test_unparseable_minimization_values_cannot_pass(self):
        path = self.root / "step5_input.out"
        path.write_text(path.read_text() + "MINI> 101 NaN NaN NaN\n")
        self.assertFalse(summarize_charmm_minimization(self.root)["passed"])

    @unittest.skipUnless(REAL_SYSTEMS, "Private generated archive is not distributed")
    def test_real_generated_archive(self):
        result = assess_acceptance(REAL_SYSTEMS[0], membrane={"upper": "POPC=1", "lower": "POPC=1"})
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["checks"]["leaflets"]["leaflets"]["upper"]["observed_total"], 479)
        self.assertEqual(result["checks"]["leaflets"]["leaflets"]["lower"]["observed_total"], 463)
        self.assertAlmostEqual(result["checks"]["cgenff"]["charge_max"], 1.442)


if __name__ == "__main__":
    unittest.main()
