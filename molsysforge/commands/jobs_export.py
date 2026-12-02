"""jobs export handler."""

import molsysforge.store.tasks as _task_store


def execute(args):
    from molsysforge.cli import emit
    pass
    from molsysforge.pipeline.delivery import export_run
    directory = _task_store.resolve_run(args.target)
    result = export_run(directory, to=args.to)
    emit({"name": _task_store._job_metadata(directory).get("name", directory.name),
          "state": result["status"], "passed": result["passed"], "delivery": result}, command="build")
    return 0

    return 0
