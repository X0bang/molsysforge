"""jobs attach handler."""

import molsysforge.store.tasks as _task_store


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.presentation.summaries import brief
    from molsysforge.remote.api import Client
    from molsysforge.store.auth import load_token
    from molsysforge.pipeline import workflow
    pass
    directory = _task_store.resolve_run(args.target)
    token, source = load_token(args.token_file)
    client = Client(token)
    from ..remote.sessions import bind
    bind(client, source)
    result = workflow.attach(client, directory / "bilayer", args.jobid)
    _task_store.record_recovery(directory, state="submitted")
    emit({"directory": str(directory), **brief(result), "next_step": "molsysforge jobs resume " + args.target})

    return 0
