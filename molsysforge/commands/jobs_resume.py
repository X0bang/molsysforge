"""jobs resume handler."""

import molsysforge.store.tasks as _task_store


def execute(args):
    from molsysforge.cli import emit
    pass
    from molsysforge.pipeline.build_command import execute
    args.directory = _task_store.resolve_run(args.target)
    args.command = "build-resume"
    from molsysforge.pipeline.background import launch
    result, code = execute(args) if args.foreground else launch(args)
    emit(result, command="jobs.resume")
    return code

    return 0
