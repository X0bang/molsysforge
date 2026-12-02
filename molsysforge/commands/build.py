"""build command handler."""



def execute(args):
    from molsysforge.cli import emit
    args._managed_cli = True
    from molsysforge.pipeline.build_command import execute
    from molsysforge.pipeline.background import launch
    result, code = execute(args) if args.foreground or getattr(args, "dry_run", False) else launch(args)
    emit(result, command=args.command)
    return code
