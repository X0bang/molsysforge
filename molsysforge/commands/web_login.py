"""web-login command handler."""



def execute(args):
    from molsysforge.cli import emit
    from molsysforge.store.auth import ToolError
    from molsysforge.locales.i18n import t
    from getpass import getpass
    from ..presentation.prompts import ask
    from molsysforge.remote.web import WebClient
    from ..store.auth import default_token_path
    from ..remote.sessions import SessionManager
    manager = SessionManager(str(args.token_file or default_token_path()), args.cookies)
    cookies = manager.cookies
    paired = manager.profile and manager.profile["cookie_file"] == str(cookies.absolute())
    if paired:
        raise ToolError(key="session.web_only", category="authentication", next_step="molsysforge login")
    web_client = WebClient(None)
    result = web_client.login(args.email or ask(t("prompt.email")), getpass(t("prompt.password")))
    web_client.cookie_path = cookies
    web_client.save_cookies()
    emit(result)
    return 0
