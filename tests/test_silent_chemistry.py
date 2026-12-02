"""Inputs that once produced a different molecule or structure without an error."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

from charmm_gui_cli.chem.input_safety import validate_link_records, validate_protein
from charmm_gui_cli.chem.inputs import Atom, _pdb, _sdf, prepare_inputs, read_ligand
from charmm_gui_cli.chem.pdb_normalization import normalize_lines
from charmm_gui_cli.chem.residues import validate_input_options
from charmm_gui_cli.chem.validation import compare_bound_pose, validate_system
from charmm_gui_cli.store.auth import ToolError
from tests.test_fragment_preparation import residue, ssbond
from tests.test_pdb_boundaries import atom
from tests import test_validation

RDKIT = importlib.util.find_spec("rdkit")


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-silent-chemistry-")).resolve()

    def write(self, lines, name="input.pdb"):
        path = self.root / name
        path.write_text("\n".join(lines) + "\nEND\n")
        return path

    def refused(self, key, action):
        with self.assertRaises(ToolError) as caught:
            action()
        self.assertEqual(caught.exception.key, key)


@unittest.skipUnless(RDKIT, "RDKit optional dependency is absent")
class LigandHydrogenTests(Base):
    def transfer(self, smiles):
        from rdkit import Chem
        from charmm_gui_cli.chem.input_sources import _from_smiles
        template = Chem.MolFromSmiles(smiles)
        atoms = [Atom(i + 1, a.GetSymbol().upper() + str(i + 1), a.GetSymbol(), (1.4 * i, 0.0, 0.0))
                 for i, a in enumerate(template.GetAtoms())]
        bonds = {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx()))): 1 for b in template.GetBonds()}
        sdf, _ = _from_smiles(atoms, bonds, smiles, "LIG")
        return Chem.MolToSmiles(Chem.MolFromMolBlock(sdf)), Chem.MolToSmiles(template)

    def test_smiles_transfer_keeps_every_aromatic_nh(self):
        for smiles in ("O=c1[nH]c2cc(Cl)ccc2[nH]1", "O=c1[nH]cnc2nc[nH]c12", "c1ccc2[nH]ccc2c1",
                       "Cc1cc(=O)[nH]c(=O)[nH]1", "C[n+]1ccccc1CO"):
            with self.subTest(smiles=smiles):
                actual, expected = self.transfer(smiles)
                self.assertEqual(actual, expected)

    def aromatic_sdf(self, smiles, hydrogens=False):
        from rdkit import Chem
        molecule = Chem.MolFromSmiles(smiles)
        molecule = Chem.AddHs(molecule) if hydrogens else molecule
        atoms = [Atom(i + 1, a.GetSymbol().upper() + str(i + 1), a.GetSymbol(), (1.4 * i, 0.0, 0.0))
                 for i, a in enumerate(molecule.GetAtoms())]
        bonds = {tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx()))):
                 4 if b.GetIsAromatic() else int(b.GetBondTypeAsDouble()) for b in molecule.GetBonds()}
        path = self.root / "ligand.sdf"
        path.write_text(_sdf(atoms, bonds, "LIG"))
        return path

    def test_undetermined_aromatic_hydrogens_are_refused(self):
        for smiles in ("O=c1[nH]cnc2nc[nH]c12", "O=c1[nH]c2cc(Cl)ccc2[nH]1"):
            with self.subTest(smiles=smiles):
                path = self.aromatic_sdf(smiles)
                self.refused("input.aromatic_hydrogens", lambda: read_ligand(path))

    def test_unambiguous_aromatic_records_remain_usable(self):
        for smiles in ("c1ccncc1C", "c1cnccn1", "c1cncnc1", "c1ccc2nccnc2c1", "Cc1nnc(C)nn1", "c1ccccc1O"):
            with self.subTest(smiles=smiles):
                read_ligand(self.aromatic_sdf(smiles))

    def test_property_charges_supersede_atom_block_charges(self):
        path = self.root / "ligand.sdf"
        text = _sdf([Atom(1, "C1", "C", (0., 0., 0.)), Atom(2, "O1", "O", (1.4, 0., 0.), -1)], {(0, 1): 1}, "LIG")
        lines = text.splitlines()
        lines[4] = lines[4][:36] + "  3" + lines[4][39:]
        path.write_text("\n".join(lines) + "\n")
        self.assertEqual([a.charge for a in read_ligand(path).atoms], [0, -1])


class StructureTests(Base):
    def blank(self, line):
        return line[:76].ljust(80)

    def test_atom_records_never_turn_ligand_elements_into_other_elements(self):
        for name in ("CL1", "SI1", "SE1", "C1"):
            line = self.blank(atom(9, "LIG", 1, (0, 9, 0), name=name))
            path = self.write(residue(1, 1, 0) + ["TER", line])
            self.refused("input.element_unknown", lambda: normalize_lines(path))

    def test_protein_water_and_single_ions_still_have_inferable_elements(self):
        lines = [self.blank(line) for line in residue(1, 1, 0)]
        lines += [self.blank(atom(20, "TIP3"[:3], 5, (0, 9, 0), name="OH2")), self.blank(atom(21, "CLA", 6, (0, 12, 0), name="CLA"))]
        result = normalize_lines(self.write(lines))
        self.assertEqual([line[76:78].strip() for line in result if line.startswith("ATOM")], ["N", "C", "C", "O", "C", "O", "Cl"])

    def test_missing_joining_atoms_do_not_hide_a_large_gap(self):
        for missing, resid in (("C", 1), ("N", 2)):
            lines = [line for line in residue(1, 1, 0) + residue(20, 2, 60)
                     if not (line[12:16].strip() == missing and int(line[22:26]) == resid)]
            atoms, _ = _pdb(self.write(lines))
            self.refused("input.chain_breaks", lambda: validate_protein(atoms))

    def test_adjacent_residues_with_a_missing_joining_atom_are_not_a_gap(self):
        lines = [line for line in residue(1, 1, 0) + residue(20, 2, 2)
                 if not (line[12:16].strip() == "C" and int(line[22:26]) == 1)]
        validate_protein(_pdb(self.write(lines))[0])

    def test_blank_chain_never_merges_with_a_labelled_chain(self):
        lines = residue(1, 1, 0) + ["TER"] + residue(20, 1, 30, chain=" ")
        chains = [line[21] for line in normalize_lines(self.write(lines)) if line.startswith("ATOM")]
        self.assertEqual(len(set(chains)), 2)

    def test_blank_chain_ssbond_follows_the_relabelled_residues(self):
        lines = [ssbond(" ", 1, " ", 2)] + residue(1, 1, 0, chain=" ", name="CYS") + residue(20, 2, 2, chain=" ", name="CYS")
        record = next(line for line in normalize_lines(self.write(lines)) if line.startswith("SSBOND"))
        self.assertEqual((record[15], record[29]), ("A", "A"))

    def test_ter_separated_copies_of_one_labelled_residue_are_refused(self):
        lines = residue(1, 1, 0) + ["TER"] + residue(20, 1, 30)
        atoms, _ = _pdb(self.write(lines))
        self.refused("input.atom_identity", lambda: validate_protein(atoms))

    def test_endmdl_without_model_cards_is_not_one_model(self):
        path = self.write(residue(1, 1, 0) + ["ENDMDL"] + residue(20, 1, 0) + ["ENDMDL"])
        self.refused("input.models_unnumbered", lambda: normalize_lines(path))
        normalize_lines(self.write(residue(1, 1, 0) + ["ENDMDL"], "one.pdb"))

    def test_altloc_compares_occupancy_not_atom_count(self):
        base = [line for line in residue(1, 1, 0, name="ALA") if line[12:16].strip() != "CB"]
        def alternate(serial, name, label, occupancy, element):
            line = atom(serial, "ALA", 1, (0, -1, serial / 10), name=name, element=element)
            return line[:16] + label + line[17:54] + f"{occupancy:6.2f}" + line[60:]
        rows = [alternate(10, "CB", "A", .4, "C"), alternate(11, "HB1", "A", .4, "H"), alternate(12, "HB2", "A", .4, "H"),
                alternate(13, "CB", "B", .6, "C")]
        report = {}
        normalize_lines(self.write(base + rows), report, options=validate_input_options(), role="protein")
        chosen = next(entry for entry in report["repairs"] if entry["key"] == "input.altloc_selected")
        self.assertEqual(chosen["params"]["altloc"], "B")

    def link(self, left, right, *, names=("C", "N"), step=1, symmetry="1555", distance="1.33"):
        line = list(" " * 80)
        for start, text in ((0, "LINK"), (12, f" {names[0]:<3}"), (17, left), (21, "A"), (22, "   1"), (42, f" {names[1]:<3}"),
                            (47, right), (51, "A"), (52, f"{1 + step:4d}"), (59, "  1555"), (66, f"{symmetry:>6}"), (73, f"{distance:>5}")):
            line[start:start + len(text)] = text
        return "".join(line)

    def test_only_ordinary_mse_peptide_links_are_exempt(self):
        validate_link_records(self.write([self.link("GLY", "MSE"), self.link("MSE", "ALA")]))
        for bad in (self.link("GLY", "ALA"), self.link("GLY", "MSE", step=5), self.link("GLY", "MSE", symmetry="2655"),
                    self.link("GLY", "MSE", distance="3.10"), self.link("GLY", "MSE", names=("O", "N")), self.link("ZN ", "MSE")):
            path = self.write([bad])
            self.refused("input.linkage", lambda: validate_link_records(path))


class FinalChecksTests(unittest.TestCase):
    def setUp(self):
        fixture = test_validation.ValidationTests()
        fixture.setUp()
        self.root, self.manifest = fixture.root, fixture.manifest

    def test_charge_and_hydrogens_must_match_the_declared_ligand(self):
        ligand = self.manifest["ligand"]
        ligand.update(formal_charge=0, rdkit_sanitized=True, implicit_hydrogen_atoms=0, explicit_hydrogen_atoms=1)
        self.assertTrue(validate_system(self.root, self.manifest)["passed"])
        ligand["formal_charge"] = -1
        self.assertFalse(validate_system(self.root, self.manifest)["checks"]["ligand_net_charge"]["passed"])
        ligand.update(formal_charge=0, explicit_hydrogen_atoms=0)
        result = validate_system(self.root, self.manifest)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["ligand_hydrogen_count"]["passed"])


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy optional dependency is absent")
class MultimerPoseTests(Base):
    def system(self, segments, shift=0.0):
        points = [(0, 0, 0), (4, 0, 0), (0, 4, 1)]
        rows = []
        for number, (chain, segment) in enumerate(segments):
            for index, (x, y, z) in enumerate(points):
                rows.append(atom(len(rows) + 1, "ALA", index + 1, (x + 20 * number, y + shift, z), chain=chain, segment=segment))
        rows.append(atom(len(rows) + 1, "LIG", 1, (1, 2 + shift, 3), chain="L", segment="LIG", record="HETATM", name="C1"))
        return rows

    def test_overlapping_numbers_are_paired_by_chain_and_segment(self):
        reference = self.write(self.system((("A", ""), ("B", ""))), "reference.pdb")
        final = self.write(self.system((("A", "PROA"), ("B", "PROB")), 5.0), "final.pdb")
        result = compare_bound_pose(reference, final, ligand_resname="LIG", ligand_atom_names=["C1"])
        self.assertTrue(result["passed"])
        self.assertEqual(result["protein_ca_count"], 6)
        swapped = self.write(self.system((("A", "PROB"), ("B", "PROA"))), "swapped.pdb")
        self.assertFalse(compare_bound_pose(reference, swapped, ligand_resname="LIG", ligand_atom_names=["C1"])["passed"])

    def test_unpaired_chains_remain_ambiguous(self):
        reference = self.write(self.system((("A", ""), ("B", ""))), "reference.pdb")
        final = self.write(self.system((("A", "PROX"), ("B", "PROY"))), "final.pdb")
        with self.assertRaisesRegex(ToolError, "ambiguous across chains"):
            compare_bound_pose(reference, final, ligand_resname="LIG", ligand_atom_names=["C1"])


if __name__ == "__main__":
    unittest.main()
