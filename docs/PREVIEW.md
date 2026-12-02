# Standalone precheck and coordinate previews

**English** | [中文](PREVIEW.zh-CN.md)

## Terminal summaries and offline result reports

```bash
charmm-gui-cli jobs report receptor-a --format text
charmm-gui-cli jobs report receptor-a --format html --out result.html
```

Piped output and `--json` stay JSON; commands with a summary print a localized one in an interactive terminal. The HTML is a single-file report showing modeling parameters, system composition, leaflets, ligand poses, compilation status and original review warnings. Existing PNGs are embedded after their coordinate/archive/image hashes are verified. Without a valid preview, the report explains why and does not borrow images from other tasks; it generates no images, uploads nothing and does not access the network. You can view the HTML in a browser, but modeling needs no browser. An export must name a file that does not exist yet; original models and reports are not overwritten. Reports may contain private task numbers, paths and structure images, so check them before sharing; nothing is uploaded to GitHub automatically.

## Auxiliary spatial checks

`check` additionally reports each ligand's coordinate range, geometric center, nearest protein heavy-atom distance, contacts within 4 Å and close atom pairs across components. Protein–ligand heavy atoms closer than 2.2 Å are blocked as a possible covalent contact or coordinate error; C–N distances above 2.0 Å between adjacent protein residues are reported as backbone breaks. Contact/overlap statistics in the spatial review are auxiliary indicators: chemical bonds are not guessed from distances, van der Waals clashes and membrane orientation are not certified, and structures are not moved or repaired automatically.

```bash
charmm-gui-cli check --protein protein.pdb --ligand bound.sdf
charmm-gui-cli check --complex bound.pdb --ligand chemical.sdf --ligand-resname LIG
charmm-gui-cli check --complex bound.pdb --components components.yaml
charmm-gui-cli preview receptor-a
charmm-gui-cli preview structure.pdb --ligand LIG --out images --width 1400
```

`check` does not log in, register a remote task or upload. By default it prints a short summary; `--full` shows the full chemical graph and per-residue records. New output directories are managed automatically, or set with `--out`. `check.json` stores the input SHA256, chemical definition, net formal charge, missing heavy atoms and residue-numbering gaps, and the result of strict input preparation. Failures keep the report and partial files and do not overwrite existing directories. Missing atoms/numbering gaps need review: they are not repaired automatically, missing residues are not asserted from numbering alone, and no sequence alignment is performed. Passing the precheck does not prove protonation, force-field quality or protein completeness.

By default, `side.png`, `top.png`, `ligand.png` and the coordinate model are generated; no ligand close-up is generated for a protein without a ligand. Input previews and final-system previews are labeled with their source. All images come from actual atomic coordinates and do not move the output model's coordinates. `--view side --view ligand` can be repeated, and the width range is 400–4096. PNGs use a NumPy/Pillow projection that works on headless servers; no desktop, GPU, Blender or PyMOL is needed.

Proteins are shown as Cα traces, ligands/organic cofactors as heavy atoms, and lipids as head groups with sampled tail traces. Water, ions and hydrogens are hidden in the images, but these atoms are not deleted from the model. The camera projection is not a structural modification. The close-up shows protein heavy atoms and Cα traces near the ligand. The three views are previews only: bond orders, membrane orientation, clash removal and equilibration are not certified from images.

`build/build-resume` generates previews by default after acceptance; `--no-preview` turns this off. Images of single-directory tasks are in `NAME/previews/<preview-id>/`, and the `model` field refers directly to the accepted coordinates in `NAME/model/` without saving another large PDB. Verified images are reused under the same settings; if an image is modified, a new preview is created and the user's modification kept, without invalidating structure acceptance. Old tasks remain compatible with the original `results/previews/` cache. Previews of a standalone PDB, or copies saved with an explicit `--out`, keep a `model.pdb` copy.

Unavailable rendering dependencies or rendering failures do not change a completed model acceptance result. `preview NAME` locates the model only through current acceptance evidence and refuses expired reports and extracted coordinates that differ from the archive; the cache binds the coordinates, validation fingerprint, tool version, image size and image hashes. Original previews and failed products are kept, and target directories are not overwritten.

Progress goes to stderr and the final JSON to stdout. Progress distinguishes the preprocessing source job, the separate Quick Bilayer job, download, acceptance and results, with links to the official results. Step 2 on the Quick Bilayer web page is the results page and is not the same as step 2 of the ordinary Bilayer Builder; web labels, internal API step numbers and file-name prefixes are different numberings.

Local minimization, equilibration, production simulation and Slurm jobs are not started automatically. Engine inputs in the archive are for researchers to review and run on their own workstation/cluster; grompp only compiles inputs and does not prove dynamic convergence.
