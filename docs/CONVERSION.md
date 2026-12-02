# Simulation input conversion and speed validation

**English** | [中文](CONVERSION.zh-CN.md)

## Current behavior

Ordinary modeling keeps requesting the website's format conversion. It does not remove `run_ffconverter` automatically, and no unverified "GROMACS only" parameter is enabled. The response example in the [official Quick Bilayer documentation](https://www.charmm-gui.org/?doc=api&module=quickb) includes this field, but the request parameter list does not describe the products when it is turned off or a single-program choice. Options of the web module cannot be used directly as API parameters.

## Local conversion investigation

An offline prototype was tested with existing archives, without submitting new website jobs or modifying the original models. The loading order of the original archive's `toppar.str` and its 61 parameter files were used, with a SHA256 recorded per file; no other force-field package from the web was substituted. The software was ParmEd 4.3.1 and GROMACS 2024.4, and the archive contains CHARMM36m protein parameters and CGenFF 5.0 parameters.

The test system has 112229 atoms. Direct conversion requires two kinds of handling: hydrogen mass repartitioning and solvent/ion ordering. After an independent reproduction, names, residue names, charges and masses agree item by item, and both topologies pass `grompp -maxwarn 0`.

The first prototype failed under common coordinates and common single-point settings: LJ-14 differed by about 328.48% relative, improper by about 2.86% and total potential energy by about 5.55%. After explicitly using the 1–4 LJ definition of the original parameters, correcting the ordered wildcard matching of impropers and rebuilding the exported type index, all 11 single-point energy terms of this system met the relative-difference threshold of less than 0.01%; the largest difference was about 0.0000923%, and about 0.00000624% for the total potential energy.

### A second system with a mixed membrane

A 370471-atom POPC/POPE mixed-membrane system whose final archive had been obtained and accepted was also tested offline, using its own 59 ordered original parameter files and per-file hashes, without borrowing candidate corrections from the original GROMACS bond parameters. The previous ordering rule of "just move water to the end" failed here: 128138 names, 86749 charges and 72594 masses were mismatched. The failure record was kept, and no energy pass was claimed by applying reference coordinates to a wrongly ordered topology.

After switching to identifying complete molecules from PSF bond connectivity and grouping stably by the first occurrence of each molecule type with water at the end, names, types, charges and masses of all 370471 atoms agree item by item. The atom mapping was kept; independent conversion and writing took about 124 seconds. This is only a local conversion measurement and excludes website modeling, queueing, archiving or download time.

The unconstrained single-point test at common coordinates had 11 energy terms, with a largest relative difference of about 0.0000573%. The compiled bonds, Urey–Bradley angles, proper/improper dihedrals, constraints, SETTLE, exclusions, 45×45 nonbonded parameter matrix and explicit 1–4 parameters were all compared; the largest relative difference of the nonbonded coefficients was about 0.000138%, related to write precision. The comparison keeps improper atom order and normalizes only non-physical function-table numbers, display names and single-residue molecule template numbers.

For CMAP, all six 24×24 grids were additionally read from the preprocessed topology instead of comparing only energies or a low-precision dump. The 3456 grid points agree cell by cell at the original six-decimal precision, with a maximum raw difference of 4.8×10⁻⁷ kJ/mol. The failure record of the strict default tolerance and the explicit original-precision check are kept separately. The comparison function rejects transposed/rearranged grids, reversed types, duplicate records and non-finite values, and has counterexample tests. This check proves only CMAP parameter correspondence and does not represent a full conversion pass.

### Constraint checks

For the protein, single non-covalent ligand and POPC/POPE above, independently generated symbolic position/dihedral restraints agree line by line with the website's output. This includes 2544 heavy atoms of the protein, 40 heavy atoms of the ligand, the z restraint on the phosphorus atom of each lipid and two dihedral restraints; it cannot be generalized to all lipids, metals or special components.

The restraint macros of the website's seven minimization/equilibration stages were read and tested separately under common single-point settings; each of the 13 energy terms was below 0.01%, with a maximum of about 0.0000764%. To make the position restraint energy nonzero, the test frame was translated relative to the same reference frame; at the highest force constant the position/dihedral restraint energies were about 2940.253/1940.719 kJ/mol, identical for both sets. Only the stage force constants were used for zero-step/single-frame recomputation. Those equilibration stages and production MD were not executed, and no general standalone MDP template generator has been delivered yet.

The local custom GROMACS binds itself to a vCPU that cannot be scheduled at startup; the original attempt stopped before reading the TPR, and the log was kept. The recomputations above applied the same diagnostic CPU affinity limit to both inputs, restricting only this offline process without changing numerical programs or system settings; it is not a verified cross-platform production setup.

The prototype is not connected to ordinary modeling and has not been delivered as a usable model. The first 112229-atom system has still only completed an unconstrained single-frame energy check; more compositions, different coordinate frames, general constraints/templates, the products when the website conversion is really not run, and end-to-end speed are all pending acceptance.

This is also why "can write a top" or "can compile a TPR" cannot replace force-field equivalence validation. ParmEd's [CHARMM reading](https://parmed.github.io/ParmEd/html/charmm.html) and [GROMACS writing](https://parmed.github.io/ParmEd/html/gromacs.html) interfaces are only the basis for conversion and do not automatically prove that every parameter, special nonbonded term and constraint stays equivalent.

## Thresholds for enabling

Before local conversion enters the official workflow, evidence must be provided item by item:

- correspondence of atom order/mapping, charges, masses, bonds/angles/dihedrals, CMAP, NBFIX and 1–4 parameters;
- position and dihedral restraints and the parameters of each equilibration stage agree with the website's output;
- at common coordinates, the relative difference of every single-point energy term is below 0.01%, with an explicit absolute tolerance for near-zero energies;
- original parameter file hashes, converter and GROMACS versions, effective mdp, and compilation/energy evidence are recorded;
- it is verified that "not running the website conversion" actually returns complete PSF/CRD/parameters and a recoverable archive, with size and end-to-end time recorded.

The last website experiment still awaits user confirmation, and local timing must not be used to claim that complete modeling has been shortened to 15 minutes. Restraint single-point checks with a limited template do not represent general transferability or suitability for production simulation.

## Waiting and downloading

Download GETs for archive compression use progressive intervals of 20, 30, 45, 60, 90 and 120 seconds, then query at most every 120 seconds; if the server requests a longer `Retry-After`, the longer time is honored. Retry counts and the next time are saved to the original task, and recovery does not query early or resend POSTs; retry times saved by old tasks remain valid.

Foreground progress, background `jobs watch` and status snapshots show received/total bytes, and "total unknown" if the server gives no reliable total. When `Content-Encoding` makes the transfer length differ from the decoded data, no misleading total is shown. Failed responses and normalization staging of modern tasks go into `.charmm-gui/downloads/`; after success, only this run's verified temporary files are removed, and there is still only one official archive.
