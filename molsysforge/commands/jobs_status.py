"""jobs status handler."""


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.pipeline import managed
    emit(managed.inspect_run(args.target, remote_check=args.remote_check, token_file=args.token_file), command="jobs.status")

    return 0
