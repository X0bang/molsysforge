"""preview command handler."""



def execute(args):
    from molsysforge.cli import emit
    from molsysforge.store.auth import ToolError
    from pathlib import Path
    from molsysforge.chem.preview import render_model, new_preview_path
    from molsysforge.pipeline.preview import preview_run
    if Path(args.target).is_file():
        report = render_model(args.target, args.out or new_preview_path(),
            ligand_resnames=args.ligand or ("LIG",), width=args.width,
            views=args.view or ("side", "top", "ligand"))
    else:
        if args.ligand:
            raise ToolError("Task previews use the recorded component names; --ligand is only for a PDB file.")
        from molsysforge.store.tasks import resolve_run
        report = preview_run(resolve_run(args.target), out=args.out, width=args.width,
                             views=args.view or ("side", "top", "ligand"))
    emit(report, command="preview")
    return 0
