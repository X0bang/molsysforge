"""account add/list/use/remove: several CHARMM-GUI accounts on one machine."""

import argparse


def execute(args):
    from molsysforge.cli import emit
    from molsysforge.store import accounts
    from molsysforge.store.auth import (ToolError, account_token_path, check_account_name, read_current_account,
                                           write_current_account)
    action = args.account_command
    if action == "list":
        emit(accounts.list_accounts(), command="account.list")
        return 0
    name = check_account_name(args.name)
    token_path = account_token_path(name)
    if action == "add":
        from molsysforge.commands import login
        values = dict(vars(args), account=name, token_file=token_path, save_to=None, cookies=None, web=False)
        return login.execute(argparse.Namespace(**values))
    if action == "use":
        if name != "default" and not token_path.is_file():
            raise ToolError(key="account.unknown", category="usage", params={"account": name},
                            next_step="molsysforge account add " + name)
        write_current_account(name)
        emit({"current": name, **accounts.describe(name)}, command="account.use")
        return 0
    if action == "remove":
        from molsysforge.remote.sessions import logout
        result = logout(token_path)
        directory = token_path.parent
        if name != "default" and directory.is_dir() and not directory.is_symlink():
            # logout keeps lock and cooldown files; in a removed account's own
            # directory only these known, non-secret leftovers are cleared.
            leftovers = ("session.cookies.json.lock", "session.token.account.lock", "session.token.account.renew-failure.json")
            if all(child.name in leftovers and child.is_file() and not child.is_symlink() for child in directory.iterdir()):
                for child in directory.iterdir():
                    child.unlink()
                directory.rmdir()
        reset = False
        if read_current_account() == name and name != "default":
            write_current_account("default")
            reset = True
        emit({**result, "account": name, "current_reset_to_default": reset}, command="account.remove")
        return 0
    raise ToolError(key="account.invalid_name", category="usage", params={"name": action})
