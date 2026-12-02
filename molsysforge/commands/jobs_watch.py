"""jobs watch handler."""

import molsysforge.store.tasks as _task_store


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.pipeline import managed
    from molsysforge.pipeline.background import watch
    directory = _task_store.resolve_run(args.target)
    code = watch(directory, json_output=args.json)
    if code != 130:
        emit(managed.inspect_run(directory), command="jobs.status")
    return code

    return 0
