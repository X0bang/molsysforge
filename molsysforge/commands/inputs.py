"""inputs command handler."""



def execute(args):
    from molsysforge.cli import emit
    from molsysforge.chem.inputs import prepare_inputs
    from ..chem.residues import options_from_args
    options = options_from_args(args)
    emit(prepare_inputs(args.protein, args.ligand, args.out, ligand_resname=args.ligand_resname,
                        hydrogen_policy=args.hydrogens, **({'input_options': options} if options else {})))
    return 0
