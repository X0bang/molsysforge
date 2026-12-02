"""jobs reconcile handler."""

import molsysforge.store.tasks as _task_store


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.store.auth import ToolError, load_token
    pass
    from molsysforge.store.workers import metadata
    from molsysforge.remote.reconcile import reconcile
    from molsysforge.remote.web import WebClient
    directory = _task_store.resolve_run(args.target)
    if metadata(directory)["running"]:
        raise ToolError(key="background.running", next_step="molsysforge jobs list")
    _, source = load_token(args.token_file)
    from ..remote.sessions import bind, SessionManager, session_cookie_path
    cookies = session_cookie_path(args.cookies, source)
    web = WebClient(cookies)
    bind(web, source, cookies, SessionManager(source, cookies, allow_renew=False))
    result = reconcile(directory, web,
                       confirm_not_submitted=args.confirm_not_submitted, source_job_id=args.source_jobid)
    emit(result)
    return 0

    return 0
