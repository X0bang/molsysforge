import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import yaml

from molsysforge.store.auth import ToolError, atomic_json, atomic_write
from molsysforge.pipeline.build_config import api_config, load_build_config
from molsysforge.cli import main
import os
from unittest.mock import patch


def setUpModule():
    # Account slots and the task index live under XDG_DATA_HOME; keep them out
    # of the developer's real data directory.
    global _data_home
    _data_home = patch.dict(os.environ, {"XDG_DATA_HOME": tempfile.mkdtemp(prefix="cgui-xdg-")})
    _data_home.start()


def tearDownModule():
    _data_home.stop()


class BuildConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-build-config-test-")).resolve()
        atomic_write(self.root / "protein.pdb", "END\n")
        atomic_write(self.root / "ligand.sdf", "dummy test file\n")
        self.path = self.root / "build.yaml"
        self.raw = {"version": 2, "protein": "protein.pdb", "ligand": "ligand.sdf",
                    "membrane": {"upper": "POPC=1", "lower": "POPC=1", "margin_A": 20}}

    def load(self, raw=None):
        atomic_write(self.path, yaml.safe_dump(self.raw if raw is None else raw))
        return load_build_config(self.path)

    def test_relative_inputs_resolve_against_yaml_and_defaults_are_explicit(self):
        config = self.load()
        self.assertEqual(config["protein"], str(self.root / "protein.pdb"))
        self.assertEqual(config["ligand"], str(self.root / "ligand.sdf"))
        self.assertEqual(config["preparation"], {"n_terminal": "NTER", "c_terminal": "CTER", "orientation": "ppm"})
        self.assertEqual(config["ligand_hydrogens"], "preserve")
        self.assertFalse(api_config(config, None)["preparation"]["ligand_parameters_ready"])
        self.assertTrue(api_config(config, "123")["preparation"]["ligand_parameters_ready"])

    def test_resname_matches_the_input_adapter_limits(self):
        for value in (None, 3, True, [], {}, "LONG", "2BC", "lig", "A B", ""):
            with self.subTest(value=value), self.assertRaises(ToolError):
                self.load({**self.raw, "ligand_resname": value})

    def test_default_template_matches_direct_build_defaults_and_accepts_mixtures(self):
        template = Path(__file__).resolve().parents[1] / "examples/default-build.yaml"
        raw = yaml.safe_load(template.read_text(encoding="utf-8"))
        raw["protein"] = "protein.pdb"
        raw["ligand"] = "ligand.sdf"
        config = self.load(raw)
        self.assertEqual(config["ligand_hydrogens"], "add_missing")
        self.assertEqual(config["membrane"], {"upper": "POPC=1", "lower": "POPC=1", "margin_A": 20, "water_padding_A": 22.5})
        self.assertEqual(config["ions"], {"type": "KCl", "concentration_M": 0.15})
        raw["membrane"]["upper"] = "POPC:POPE=7:3"
        self.assertEqual(self.load(raw)["membrane"]["upper"], "POPC:POPE=7:3")

    def test_terminal_hydrogen_and_orientation_enums_are_strict(self):
        for value in (None, True, 3, [], {}, "nter", "INVALID"):
            for field in ("n_terminal", "c_terminal", "orientation"):
                with self.subTest(field=field, value=value), self.assertRaises(ToolError):
                    self.load({**self.raw, "preparation": {field: value}})
            with self.subTest(hydrogens=value), self.assertRaises(ToolError):
                self.load({**self.raw, "ligand_hydrogens": value})

    def test_invalid_version_unknown_keys_and_missing_inputs_fail(self):
        cases = [{**self.raw, "version": True}, {**self.raw, "version": "2"},
                 {**self.raw, "allow_guessing": True}, {**self.raw, "protein": "missing.pdb"},
                 {**self.raw, "ligand": ["ligand.sdf"]}, {**self.raw, "preparation": None}]
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(ToolError):
                self.load(raw)

    def test_nonfinite_or_boolean_membrane_values_fail(self):
        for value in (float("nan"), float("inf"), True, 0, -1):
            with self.subTest(value=value), self.assertRaises(ToolError):
                self.load({**self.raw, "membrane": {**self.raw["membrane"], "margin_A": value}})

    def web(self, **sections):
        raw = {**self.raw, "builder": "web",
               "membrane": {"size": "counts", "upper": "POPE:POPG=177:76", "lower": "POPE:POPG=168:72"}}
        for name, value in sections.items():
            raw[name] = value
        return raw

    def test_web_builder_defaults_follow_the_website_but_always_request_gromacs(self):
        config = self.load(self.web(ions={"type": "KCl", "placement": "monte_carlo"},
                                    simulation={"hmr": True, "wyf": True}))
        self.assertEqual(config["builder"], "web")
        self.assertEqual(config["membrane"], {"size": "counts", "upper": "POPE:POPG=177:76",
                                              "lower": "POPE:POPG=168:72", "water_padding_A": 22.5})
        self.assertEqual(config["ions"], {"type": "KCl", "concentration_M": 0.15, "placement": "monte_carlo"})
        self.assertEqual(config["simulation"], {"force_field": "c36m", "engines": ["gromacs"], "hmr": True, "wyf": True,
                                                "temperature_K": 303.15, "ensemble": "npt",
                                                "charmm_minimization": True})
        self.assertNotIn("builder", self.load())  # the API path is unchanged

    def test_model_options_apply_the_yaml_web_rules_for_flags(self):
        from molsysforge.pipeline.build_config import validate_model_options
        model = validate_model_options({"size": "counts", "upper": "POPE:POPG=177:76", "lower": "POPE:POPG=168:72"},
                                       {"type": "CaCl2"}, {}, builder="web", simulation={"hmr": True})
        self.assertEqual(model["builder"], "web")
        self.assertEqual(model["ions"]["placement"], "distance")
        self.assertEqual(model["simulation"]["engines"], ["gromacs"])
        self.assertTrue(model["simulation"]["hmr"])
        for membrane, simulation in (({"upper": "POPC=1", "lower": "POPC=1"}, {}),           # size missing
                                     ({"size": "counts", "upper": "POPC=1.5", "lower": "POPC=1"}, {}),
                                     ({"size": "counts", "upper": "POPC=1", "lower": "POPC=1"}, {"engines": ["namd"]})):
            with self.subTest(membrane=membrane, simulation=simulation), self.assertRaises(ToolError):
                validate_model_options(membrane, {}, {}, builder="web", simulation=simulation)
        with self.assertRaises(ToolError):
            validate_model_options({"upper": "POPC=1", "lower": "POPC=1", "margin_A": 20}, {}, {}, simulation={})

    def test_web_template_loads_with_the_documented_defaults(self):
        template = Path(__file__).resolve().parents[1] / "examples/web-build.yaml"
        raw = yaml.safe_load(template.read_text(encoding="utf-8"))
        raw["protein"], raw["ligand"] = "protein.pdb", "ligand.sdf"
        config = self.load(raw)
        self.assertEqual(config["builder"], "web")
        self.assertEqual(config["ions"], {"type": "KCl", "concentration_M": 0.15, "placement": "distance"})
        # The template lists the defaults: leaving simulation out must give the same values.
        self.assertEqual(config["simulation"], self.load({**raw, "simulation": {}})["simulation"])

    def test_web_box_length_mode_needs_length(self):
        membrane = {"size": "length", "upper": "POPC=1", "lower": "POPC=1"}
        with self.assertRaises(ToolError) as caught:
            self.load(self.web(membrane=membrane))
        self.assertEqual(caught.exception.key, "config.length_required")
        self.assertEqual(self.load(self.web(membrane={**membrane, "length_A": 90}))["membrane"]["length_A"], 90)

    def test_web_options_are_strict(self):
        counts = {"size": "counts", "upper": "POPC=100", "lower": "POPC=100"}
        cases = {
            "config.membrane_size": self.web(membrane={"upper": "POPC=100", "lower": "POPC=100"}),
            "config.api_only": self.web(membrane={**counts, "margin_A": 20}),
            "config.lipid_count_integer": self.web(membrane={**counts, "upper": "POPC=100.5"}),
            "config.length_required": self.web(membrane={**counts, "length_A": 90}),
            "config.web_salt": self.web(ions={"type": "LiCl"}),
            "config.ion_placement": self.web(ions={"placement": "grid"}),
            "config.engines_gromacs": self.web(simulation={"engines": ["namd"]}),
            "config.builder": {**self.raw, "builder": "browser"},
        }
        for key, raw in cases.items():
            with self.subTest(key=key), self.assertRaises(ToolError) as caught:
                self.load(raw)
            self.assertEqual(caught.exception.key, key)
        for simulation in ({"force_field": "opls"}, {"engines": ["gromacs", "gromacs"]}, {"engines": "gromacs"},
                           {"hmr": "yes"}, {"ensemble": "nph"}, {"surface_tension": 10}, {"temperature_K": 0}):
            with self.subTest(simulation=simulation), self.assertRaises(ToolError):
                self.load(self.web(simulation=simulation))
        self.assertEqual(self.load(self.web(simulation={"ensemble": "npgt", "surface_tension": 10}))
                         ["simulation"]["surface_tension"], 10)

    def test_web_salt_rows_accept_basic_salts_and_catalogue_ions(self):
        salts = [{"type": "KCl", "concentration_M": 0.15}, {"cation": "ZN2", "anion": "SO4", "concentration_M": 0.01}]
        ions = self.load(self.web(ions={"salts": salts}))["ions"]
        self.assertEqual(ions, {"placement": "distance", "salts": [
            {"cation": "POT", "anion": "CLA", "neutralizing": True, "concentration_M": 0.15},
            {"cation": "ZN2", "anion": "SO4", "neutralizing": False, "concentration_M": 0.01}]})
        marked = self.load(self.web(ions={"salts": [salts[0], {**salts[1], "neutralizing": True}]}))["ions"]["salts"]
        self.assertEqual([row["neutralizing"] for row in marked], [False, True])
        cases = {
            "config.web_salts_conflict": {"type": "KCl", "salts": salts},
            "config.salt_row": {"salts": [{"type": "LiCl", "concentration_M": 0.1}]},
            "config.salt_cation": {"salts": [{"cation": "CLA", "anion": "CLA", "concentration_M": 0.1}]},
            "config.salt_anion": {"salts": [{"cation": "POT", "anion": "XYZ", "concentration_M": 0.1}]},
            "config.salt_duplicate": {"salts": [salts[0], {"cation": "POT", "anion": "CLA", "concentration_M": 0.1}]},
            "config.salt_neutralizing": {"salts": [{**row, "neutralizing": True} for row in salts]},
        }
        for key, raw in cases.items():
            with self.subTest(key=key), self.assertRaises(ToolError) as caught:
                self.load(self.web(ions=raw))
            self.assertEqual(caught.exception.key, key)
        with self.assertRaises(ToolError) as caught:
            self.load(self.web(ions={"salts": [{"type": "KCl"}]}))
        self.assertEqual(caught.exception.key, "config.salt_row")

    def test_web_step_four_and_six_extras(self):
        config = self.load(self.web(membrane={"size": "counts", "upper": "POPC=100", "lower": "POPC=100", "method": "insertion",
                                              "check_penetration": False}))
        self.assertEqual((config["membrane"]["method"], config["membrane"]["check_penetration"]), ("insertion", False))
        default = self.load(self.web())
        self.assertNotIn("method", default["membrane"])  # defaults are not recorded
        self.assertNotIn("pme_grid", default["simulation"])
        calcium = {"type": "CaCl2", "concentration_M": 0.1}
        extras = self.load(self.web(ions=calcium, simulation={"multisite_calcium": True, "charmm_p21": True, "charmm_domdec": True,
                                                              "pme_grid": [96, 96, 100], "engines": ["gromacs", "openmm"]}))["simulation"]
        self.assertEqual([extras[key] for key in ("multisite_calcium", "charmm_p21", "charmm_domdec", "pme_grid")],
                         [True, True, True, [96, 96, 100]])
        amber = self.load(self.web(simulation={"force_field": "amber", "engines": ["amber", "gromacs"],
                                               "amber": {"protein": "FF14SB"}}))["simulation"]["amber"]
        self.assertEqual(amber, {"protein": "FF14SB", "lipid": "Lipid21", "water": "TIP3P", "ligand": "GAFF2",
                                 "ligand_charge": "bcc", "ion_12_6_4": False})
        self.assertEqual(self.load(self.web(simulation={"force_field": "amber", "engines": ["amber", "gromacs"]}))
                         ["simulation"]["amber"]["water"], "OPC")
        cases = {
            "config.lipid_method": (self.web(membrane={"size": "counts", "upper": "POPC=1", "lower": "POPC=1", "method": "fast"})),
            "config.web_flag": self.web(membrane={"size": "counts", "upper": "POPC=1", "lower": "POPC=1", "check_penetration": "no"}),
            "config.multisite_calcium_needs_calcium": self.web(simulation={"multisite_calcium": True}),
            "config.engines_force_field": self.web(ions=calcium, simulation={"multisite_calcium": True,
                                                                             "engines": ["gromacs", "amber"]}),
            "config.charmm_only": self.web(simulation={"force_field": "amber", "charmm_p21": True}),
            "config.amber_openff": self.web(simulation={"force_field": "amber", "amber": {"ligand": "OpenFF"}}),
            "config.pme_grid": self.web(simulation={"pme_grid": [96, 96]}),
            "config.amber_engine": self.web(simulation={"force_field": "amber"}),
            "config.simulation_value": self.web(simulation={"amber": {"protein": "FF19SB"}}),
        }
        for key, raw in cases.items():
            with self.subTest(key=key), self.assertRaises(ToolError) as caught:
                self.load(raw)
            self.assertEqual(caught.exception.key, key)
        with self.assertRaises(ToolError) as caught:
            self.load(self.web(simulation={"force_field": "amber", "engines": ["amber", "gromacs"], "pme_grid": [96, 96, 100]}))
        self.assertEqual(caught.exception.key, "config.charmm_only")
        for simulation in ({"force_field": "amber", "wyf": True}, {"force_field": "amber", "engines": ["amber", "gromacs", "namd"]},
                           {"force_field": "amber", "engines": ["amber", "gromacs", "desmond"], "amber": {"protein": "FF14SB"}},
                           {"pme_grid": [96, 96, 0]}, {"pme_grid": [96, 96, True]}):
            with self.subTest(simulation=simulation), self.assertRaises(ToolError):
                self.load(self.web(simulation=simulation))
        self.assertEqual(self.load(self.web(simulation={"force_field": "amber", "engines": ["amber", "gromacs", "namd"],
                                                        "amber": {"protein": "FF14SB"}}))["simulation"]["engines"], ["amber", "gromacs", "namd"])

    def test_web_step_two_and_three_options(self):
        counts = {"size": "counts", "upper": "POPC=100", "lower": "POPC:CHL1=80:20"}
        membrane = self.load(self.web(membrane={
            **counts, "box": "hexagonal", "hydration_number": 40, "protein_projection": ["lower", "upper"],
            "optimized_tag_charges": True, "lipid_areas": {"CHL1": 40},
            "orientation": {"method": "vector", "vector": ["PROA:23", "PROA:250"], "rotate_y_deg": 10, "flip": True,
                            "pore_water": "cylinder", "pore_radius_A": 8}}))["membrane"]
        self.assertEqual(membrane["orientation"], {"method": "vector", "vector": ["PROA:23", "PROA:250"], "rotate_y_deg": 10,
                                                   "flip": True, "pore_water": "cylinder", "pore_radius_A": 8})
        self.assertEqual((membrane["box"], membrane["hydration_number"], membrane["protein_projection"], membrane["lipid_areas"]),
                         ("hexagonal", 40, ["upper", "lower"], {"CHL1": 40}))
        self.assertNotIn("water_padding_A", membrane)
        self.assertEqual(self.load(self.web(membrane={**counts, "orientation": {"ppm_chains": ["PROA"]}}))
                         ["membrane"]["orientation"], {"ppm_chains": ["PROA"]})
        cases = {
            "config.web_choice": {**counts, "box": "octahedral"},
            "config.water_conflict": {**counts, "hydration_number": 40, "water_padding_A": 20},
            "config.hydration_number": {**counts, "hydration_number": 5},
            "config.lipid_area": {**counts, "lipid_areas": {"DOPC": 70}},
            "config.align_vector": {**counts, "orientation": {"method": "vector"}},
            "config.pore_radius": {**counts, "orientation": {"pore_water": "cylinder"}},
            "config.ppm_chains_method": {**counts, "orientation": {"method": "principal_axis", "ppm_chains": ["PROA"]}},
            "config.web_number": {**counts, "orientation": {"rotate_x_deg": "ten"}},
        }
        for key, raw in cases.items():
            with self.subTest(key=key), self.assertRaises(ToolError) as caught:
                self.load(self.web(membrane=raw))
            self.assertEqual(caught.exception.key, key)
        with self.assertRaises(ToolError) as caught:  # PPM chains need PPM
            self.load({**self.web(membrane={**counts, "orientation": {"ppm_chains": ["PROA"]}}),
                       "preparation": {"orientation": "prepared"}})
        self.assertEqual(caught.exception.key, "config.ppm_chains_method")
        with self.assertRaises(ToolError) as caught:  # hexagonal boxes: CHARMM, NAMD and GROMACS only
            self.load(self.web(membrane={**counts, "box": "hexagonal"}, simulation={"engines": ["gromacs", "openmm"]}))
        self.assertEqual(caught.exception.key, "config.engines_force_field")

    def test_web_only_options_are_refused_for_the_api_builder(self):
        for raw in ({**self.raw, "membrane": {**self.raw["membrane"], "size": "counts"}},
                    {**self.raw, "ions": {"placement": "distance"}}, {**self.raw, "simulation": {}},
                    {**self.raw, "ions": {"salts": []}}, {**self.raw, "membrane": {**self.raw["membrane"], "method": "insertion"}},
                    {**self.raw, "membrane": {**self.raw["membrane"], "box": "hexagonal"}},
                    {**self.raw, "membrane": {**self.raw["membrane"], "orientation": {"flip": True}}}):
            with self.subTest(raw=raw), self.assertRaises(ToolError) as caught:
                self.load(raw)
            self.assertEqual(caught.exception.key, "config.web_only")

    def test_duplicate_yaml_keys_fail(self):
        atomic_write(self.path, "version: 2\nversion: 2\n")
        with self.assertRaisesRegex(ToolError, "unique"):
            load_build_config(self.path)

    def test_missing_config_is_controlled_error(self):
        with self.assertRaisesRegex(ToolError, "does not exist"):
            load_build_config(self.root / "missing.yaml")

    def test_cli_resume_existing_bilayer_without_cookie(self):
        directory = self.root / "run"
        (directory / "bilayer").mkdir(parents=True)
        atomic_json(directory / "bilayer" / "run.json", {"job_id": "456"})
        output = io.StringIO()
        with patch("molsysforge.pipeline.build_command.load_token", return_value=("secret", "mock")), \
                patch("molsysforge.pipeline.full_build.advance", return_value={"state": "complete", "build_job_id": "456"}) as advance, \
                patch("molsysforge.remote.web.WebClient") as web, contextlib.redirect_stdout(output):
            code = main(["--foreground", "build-resume", str(directory), "--cookies", str(self.root / "missing-cookie.json")])
        self.assertEqual(code, 0)
        web.assert_not_called()
        self.assertIsNone(advance.call_args.args[1])
        self.assertNotIn("secret", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["state"], "complete")

    def test_cli_fresh_build_requires_web_session_before_creating_run(self):
        self.load()
        directory = self.root / "not-created"
        errors = io.StringIO()
        with patch("molsysforge.pipeline.build_command.load_token", return_value=("secret", "mock")), \
                patch("molsysforge.pipeline.full_build.initialize") as initialize, contextlib.redirect_stderr(errors):
            code = main(["--foreground", "build", str(self.path), "--out", str(directory), "--cookies", str(self.root / "missing-cookie.json")])
        self.assertEqual(code, 2)
        initialize.assert_not_called()
        self.assertFalse(directory.exists())


if __name__ == "__main__":
    unittest.main()
