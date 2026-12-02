"""update command handler."""



def execute(args):
    from molsysforge.cli import emit
    from molsysforge.pipeline.updater import update
    result = update(check=args.check, prefix=args.prefix, bin_dir=args.bin_dir)
    emit(result, command="update")
    return 0
