"""auth command handler (deprecated: use account list)."""


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.remote.api import Client
    from molsysforge.store.auth import ToolError, load_token, resolve_cookie_path, token_info
    from molsysforge.pipeline import workflow
    from ..remote.sessions import bind
    token, source = load_token(args.token_file)
    client = Client(token)
    bind(client, source)
    info = {"source": source, **token_info(token), "server_checked": False}
    cookies = resolve_cookie_path(token_source=source)
    info.update(cookie_file=str(cookies), web_session_saved=cookies.is_file())
    if args.check or args.jobid:
        data = client.status(args.jobid)
        # A newly uploaded web job has status=null before computation,
        # yet a matching job record already proves API access to it.
        if "jobid" in data and data["jobid"] != args.jobid:
            raise ToolError(key="cli.jobid_mismatch")
        if "jobid" not in data:
            workflow.status_summary(data)
        info["job_access_confirmed"] = args.jobid
        info["remote_status"] = data.get("status")
        info["server_checked"] = True
    emit(info)
    return 2 if info["expired"] else 0
