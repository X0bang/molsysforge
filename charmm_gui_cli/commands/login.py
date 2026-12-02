"""login command handler."""



def execute(args):
    from charmm_gui_cli.cli import emit
    from charmm_gui_cli.remote.api import Client
    from charmm_gui_cli.store.auth import ToolError, default_token_path, resolve_cookie_path
    from charmm_gui_cli.locales.i18n import t
    from getpass import getpass
    from ..presentation.prompts import ask
    import os
    from charmm_gui_cli.remote.web import WebClient
    destination = (args.save_to or args.token_file or default_token_path()).expanduser()
    account = getattr(args, "account", None)
    if account not in (None, "default") and args.save_to is None:
        # accounts/ and accounts/NAME/ hold credentials: owner-only from creation.
        for directory in (destination.parent.parent, destination.parent):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            if directory.is_symlink() or not directory.is_dir():
                raise ToolError(key="session.unsafe_path", category="authentication")
            directory.chmod(0o700)
    cookies = resolve_cookie_path(args.cookies, str(destination))
    if destination.resolve() == cookies.resolve():
        raise ToolError(key="cli.session_paths")
    email = args.email or ask(t("prompt.email"))
    from ..remote.sessions import command_password, login_session
    password = command_password() if os.environ.get("CHARMM_GUI_PASSWORD_COMMAND") else getpass(t("prompt.password"))
    web_result = login_session(destination, cookies, email, password, save_password=args.remember, api=Client(), web=WebClient(post_timeout=60))
    result = {"logged_in": True, "api_authenticated": True, **web_result,
              "saved_to": str(destination), "cookie_file": str(cookies), "permissions": "0600",
              "account": account or "default",
              "remembered": args.remember, "password_command": bool(os.environ.get("CHARMM_GUI_PASSWORD_COMMAND")),
              "next_step": ("charmm-gui-cli account list" if account not in (None, "default")
                            else "charmm-gui-cli build --protein protein.pdb --ligand bound-ligand.sdf --name receptor-a")}
    if os.environ.get("CHARMMGUI_TOKEN"):
        result["notice"] = "CHARMMGUI_TOKEN is set and overrides the saved login. Unset it to use this session by default."
    emit(result, command="login", email=email)
    return 0
