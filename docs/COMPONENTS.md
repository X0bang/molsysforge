# Multiple ligands and organic cofactors

**English** | [中文](COMPONENTS.zh-CN.md)

```bash
charmm-gui-cli check --complex bound.pdb --components components.yaml
charmm-gui-cli build --complex bound.pdb --components components.yaml --name complex-a
```

For configuration, see the [example](../examples/components.yaml). Instances are selected exactly by `resname`, `chain` and `resid`, with `icode` and `segment` added if necessary. Remote group names are limited to 1–3 uppercase letters/digits starting with a letter, and all group names must differ. Each group supplies a reliable V2000 single-molecule SDF; atom names must correspond uniquely to the PDB, coordinates come from the complex, and heavy atoms do not move. An SDF without an atom-name mapping, element/charge/graph mismatches, unregistered HETATM records, cross-component CONECT records or LINK all block the build; bond orders are not guessed from distances and no docking is performed.

Automatic remote preparation currently allows only one organic, non-covalent component per distinct residue name, each parameterized through its own CGenFF SDF field. The program first verifies that the server's actual form provides the controls for every group, then submits all SDFs; if the interface lacks a field, it stops explicitly rather than inventing fields or silently keeping only the first group. Completion evidence requires an RTF/PRM for each group, and the membrane API request keeps all group names. Finally, each group is checked for its exact copy number, topology, bond graph and pose under the same protein fit, followed by membrane/water/ion checks and the optional grompp.

When the upload PDB is generated, the protein's original TER/chain/segment boundaries, SSBOND and CONECT records are kept, and a TER is added before each independent non-covalent component; atom numbers, names and bound heavy-atom coordinates do not change because of this separation. Numbering gaps are not treated as chain breaks. If the website still recognizes a target component as an engineered protein residue, `component_classification` is reported and the source task and response are kept; parameterization fields are not fabricated and nothing is re-uploaded automatically. Correct the input explicitly and create a new task.

If the website renames heavy atoms of multiple components, the mapping is used for pose comparison only if the canonical `step1_pdbreader.pdb` / PSF in the same task's trusted archive proves a complete, unique correspondence of original coordinates and elements, and the final heavy-atom graph, elements and copy number after mapping all agree. Natural masses in the PSF corroborate the elements; elements are not guessed from new names, and masses after HMR are not used. The report keeps the mapping, file hashes and archive ownership. Missing files, multiple copies, changed coordinates, ambiguity or a graph mismatch still fail. Correspondence is not chosen by the smallest final RMSD, original/final files are not changed, and pose thresholds are not relaxed.

By default, missing hydrogens are added according to the chemical definition; pH and protein/cofactor protonation states are not predicted. CGenFF penalties are reviewed from each group's real RTF/PRM; missing or ambiguous files are marked incomplete/review rather than assumed to have good parameters.

Remote acceptance of metal coordination, covalent ligands and duplicate copies with the same name is not currently supported, nor is multi-component preprocessing reuse. Low-level local preparation can explicitly keep water or non-coordinating Na/K/Cl, but `check/build` does not claim that these instances can be fully tracked remotely. Trusted custom CHARMM RTF/PRM files can be used for local chemical mapping checks and require `--hydrogens preserve`; automatic remote upload is currently refused explicitly, because compatibility between type sets and parameter coverage has not been proven.

On 2026-10-11, end-to-end modeling of a real 4ZP0 membrane protein + DXC substrate + LDA detergent, same-name interruption recovery, final per-group acceptance and GROMACS input compilation were completed. The website's renaming of LDA was strictly verified with the archive evidence above. This single case does not mean that all multiple ligands/cofactors are covered; the multi-component feature remains experimental.
