"""Several CHARMM-GUI accounts: account add/list/use/remove, --account and task binding.

No network: HTTP is mocked to fail, and the home directory is a temporary one.
"""

import argparse
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import time
import unittest
from unittest.mock import patch

from charmm_gui_cli.cli import main
from charmm_gui_cli.store.accounts import mask_email
from charmm_gui_cli.store.auth import (ToolError, account_identity, account_token_path, apply_account, bind_task_account,
                                      current_account_path, default_token_path, load_token, read_current_account)
import test_input_policy as fixtures


def jwt(subject="account-a", lifetime=3600):
    def part(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()
    claims = {"exp": int(time.time()) + lifetime}
    if subject is not None:
        claims["sub"] = subject
    return part({"alg": "HS256", "typ": "JWT"}) + "." + part(claims) + ".c2lnbmF0dXJl"


def save_account(name, subject="account-a", email="someone@example.org", lifetime=3600):
    token = account_token_path(name)
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(jwt(subject, lifetime) + "\n")
    cookies = token.with_name("session.cookies.json")
    cookies.write_text(json.dumps(
        {"version": 1, "cookies": [{"name": "PHPSESSID", "value": "x", "domain": "www.charmm-gui.org", "path": "/",
                                    "secure": True, "expires": None, "rest": {}}]}))
    # The same complete record that a real login writes (validated strictly).
    from charmm_gui_cli.remote.sessions import _digest
    token.with_name("session.token.account.json").write_text(json.dumps(
        {"version": 1, "email": email, "credential_source": None, "credential_backend": None,
         "cookie_file": str(cookies), "generation": "g" * 32,
         "token_hash": _digest(token.read_bytes()), "cookie_hash": _digest(cookies.read_bytes())}))
    return token


class Isolated(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-accounts-")).resolve()
        self.home = self.root / "home"
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch("pathlib.Path.home", return_value=self.home))
        environment = {key: value for key, value in os.environ.items()
                       if key not in ("CHARMMGUI_TOKEN", "CHARMM_GUI_ACCOUNT", "CHARMM_GUI_PASSWORD_COMMAND")}
        environment["XDG_DATA_HOME"] = str(self.root / "xdg")
        stack.enter_context(patch.dict("os.environ", environment, clear=True))
        stack.enter_context(patch("requests.Session.request", side_effect=AssertionError("No live network")))

    def call(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = main(["--lang", "en", *args])
        return code, output.getvalue(), errors.getvalue()

    def namespace(self, **values):
        return argparse.Namespace(**{"account": None, "token_file": None, **values})


class AccountSelectionTests(Isolated):
    def test_named_accounts_live_under_the_config_directory(self):
        self.assertEqual(account_token_path("default"), default_token_path())
        self.assertEqual(account_token_path("senior"), self.home / ".config/charmm-gui-cli/accounts/senior/session.token")

    def test_unsafe_names_are_refused(self):
        for name in ("", "../x", "a/b", ".hidden", "-x", "x" * 65, "a b", "é"):
            with self.subTest(name=name), self.assertRaises(ToolError) as error:
                account_token_path(name)
            self.assertEqual(error.exception.key, "account.invalid_name")

    def test_ambiguous_selections_are_refused(self):
        for values, environ, key in (({"account": "lab", "token_file": Path("x")}, {}, "account.with_token_file"),
                                     ({"account": "lab", "save_to": Path("x")}, {}, "account.with_save_to"),
                                     ({}, {"CHARMM_GUI_ACCOUNT": "lab", "CHARMMGUI_TOKEN": jwt()}, "account.env_conflict")):
            with self.subTest(key=key), self.assertRaises(ToolError) as error:
                apply_account(self.namespace(**values), environ)
            self.assertEqual(error.exception.key, key)

    def test_precedence(self):
        current_account_path().parent.mkdir(parents=True)
        current_account_path().write_text("current\n")
        cases = (
            ({}, {}, "current", account_token_path("current")),                                   # account use
            ({}, {"CHARMMGUI_TOKEN": jwt()}, None, None),                                         # env token beats it
            ({}, {"CHARMM_GUI_ACCOUNT": "hpc"}, "hpc", account_token_path("hpc")),                 # env account beats it
            ({"account": "lab"}, {"CHARMM_GUI_ACCOUNT": "hpc"}, "lab", account_token_path("lab")),  # option beats env
            ({"account": "lab"}, {"CHARMMGUI_TOKEN": jwt()}, "lab", account_token_path("lab")),
            ({"token_file": Path("t")}, {"CHARMM_GUI_ACCOUNT": "hpc"}, None, Path("t")),          # explicit file wins
            ({"account": "default"}, {}, "default", default_token_path()),                        # back to own account
        )
        for values, environ, name, token_file in cases:
            with self.subTest(values=values, environ=list(environ)):
                args = self.namespace(**values)
                self.assertEqual(apply_account(args, environ), name)
                self.assertEqual(args.token_file, token_file)

    def test_without_any_choice_nothing_changes(self):
        args = self.namespace()
        self.assertIsNone(apply_account(args, {}))
        self.assertIsNone(args.token_file)
        self.assertEqual(read_current_account(), "default")

    def test_option_works_before_or_after_the_command(self):
        target = save_account("senior")
        for argv in (["--account", "senior", "doctor", "--json"], ["doctor", "--account", "senior", "--json"],
                     ["doctor", "--json", "--account=senior"]):
            with self.subTest(argv=argv):
                code, output, errors = self.call(*argv)
                self.assertEqual(code, 0, errors)
                session = json.loads(output)["session"]
                self.assertEqual((session["account"], session["source"], session["expired"]), ("senior", str(target), False))

    def test_missing_account_says_not_logged_in(self):
        args = self.namespace(account="senior")
        apply_account(args, {})
        with self.assertRaises(ToolError) as error:
            load_token(args.token_file)
        self.assertEqual(error.exception.key, "account.not_logged_in")
        self.assertEqual(error.exception.next_step, "charmm-gui-cli account add senior")


class AccountCommandTests(Isolated):
    def test_add_logs_in_into_an_owner_only_directory(self):
        seen = {}

        def fake_login(token_path, cookie_path, email, password, **kwargs):
            seen.update(token=Path(token_path), cookies=Path(cookie_path), remember=kwargs.get("save_password"))
            return {"web_authenticated": True, "reused_session": False}

        with patch("charmm_gui_cli.remote.sessions.login_session", side_effect=fake_login), \
                patch("getpass.getpass", return_value="not-a-real-password"):
            code, output, errors = self.call("account", "add", "senior", "--email", "someone@example.org", "--remember", "--json")
        self.assertEqual(code, 0, errors)
        target = account_token_path("senior")
        self.assertEqual((seen["token"], seen["cookies"], seen["remember"]), (target, target.with_name("session.cookies.json"), True))
        self.assertEqual(json.loads(output)["account"], "senior")
        for directory in (target.parent, target.parent.parent):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        self.assertNotIn("not-a-real-password", output + errors)
        self.assertEqual(read_current_account(), "default")  # adding does not switch

    def test_list_use_and_remove(self):
        save_account("default", email="zhang.example@uni.example")
        save_account("senior", subject="account-b", email="li@lab.example")
        save_account("old", lifetime=-60)
        code, output, errors = self.call("account", "list", "--json")
        self.assertEqual(code, 0, errors)
        listed = {entry["name"]: entry for entry in json.loads(output)["accounts"]}
        self.assertEqual(list(listed), ["default", "old", "senior"])
        self.assertEqual((listed["default"]["email"], listed["default"]["state"], listed["default"]["current"]),
                         ("zha***@uni.example", "valid", True))
        self.assertEqual(listed["old"]["state"], "expired")
        self.assertNotIn("li@lab.example", output)

        code, _, errors = self.call("account", "use", "senior", "--json")
        self.assertEqual(code, 0, errors)
        self.assertEqual(read_current_account(), "senior")
        code, output, _ = self.call("doctor", "--json")  # later commands follow the current account
        self.assertEqual(json.loads(output)["session"]["source"], str(account_token_path("senior")))
        code, output, _ = self.call("--account", "default", "doctor", "--json")  # one-off override
        self.assertEqual(json.loads(output)["session"]["source"], str(default_token_path()))

        code, _, errors = self.call("account", "use", "nobody")
        self.assertEqual(code, 2)
        self.assertIn("account add nobody", errors)

        code, output, errors = self.call("account", "remove", "senior", "--json")
        self.assertEqual(code, 0, errors)
        self.assertTrue(json.loads(output)["current_reset_to_default"])
        self.assertFalse(account_token_path("senior").parent.exists())
        self.assertEqual(read_current_account(), "default")
        self.assertTrue(default_token_path().is_file())

    def test_logout_and_login_act_on_the_current_account(self):
        save_account("default")
        save_account("senior", subject="account-b")
        self.call("account", "use", "senior")
        code, _, errors = self.call("logout", "--json")
        self.assertEqual(code, 0, errors)
        self.assertFalse(account_token_path("senior").exists())
        self.assertTrue(default_token_path().exists())

    def test_terminal_list_is_readable(self):
        save_account("default", email="zhang.example@uni.example")
        output = io.StringIO()
        output.isatty = lambda: True
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            main(["--lang", "zh", "account", "list"])
        text = output.getvalue()
        self.assertIn("登录有效期", text)
        self.assertIn("* default", text)
        self.assertIn("已登录", text)
        self.assertRegex(text, r"还剩 0 小时 (59|60) 分|还剩 1 小时 0 分")


class TaskAccountBindingTests(Isolated):
    def test_first_use_binds_and_other_accounts_are_refused(self):
        task = self.root / "task"
        task.mkdir()
        self.assertEqual(bind_task_account(task, jwt("account-a"), "senior")["account"], "senior")
        record = (task / "account.json").read_text()
        self.assertNotIn("account-a", record)  # only a hash is stored
        self.assertEqual(json.loads(record)["identity_sha256"], account_identity(jwt("account-a")))
        self.assertEqual(bind_task_account(task, jwt("account-a", lifetime=7200), None)["account"], "senior")
        with self.assertRaises(ToolError) as error:
            bind_task_account(task, jwt("account-b"), "default")
        self.assertEqual((error.exception.key, error.exception.category), ("account.mismatch", "authentication"))
        self.assertIn("--account senior", error.exception.next_step)

    def test_tokens_without_subject_do_not_bind(self):
        task = self.root / "task"
        task.mkdir()
        self.assertIsNone(bind_task_account(task, jwt(None)))
        self.assertFalse((task / "account.json").exists())

    def test_corrupt_or_unsafe_records_stop_before_any_request(self):
        task = self.root / "task"
        task.mkdir()
        (task / "account.json").write_text("{not json")
        with self.assertRaises(ToolError) as error:
            bind_task_account(task, jwt())
        self.assertEqual(error.exception.key, "account.record_invalid")
        (task / "account.json").unlink()
        (task / "elsewhere.json").write_text("{}")
        (task / "account.json").symlink_to(task / "elsewhere.json")
        with self.assertRaises(ToolError) as error:
            bind_task_account(task, jwt())
        self.assertEqual(error.exception.key, "account.record_invalid")

    def test_mask_email(self):
        self.assertEqual(mask_email("zhang.boy@example.org"), "zha***@example.org")
        self.assertEqual(mask_email("li@example.org"), "l***@example.org")
        self.assertIsNone(mask_email(None))


class BuildAccountBindingTests(unittest.TestCase):
    """Resuming a real task with another account fails locally, before HTTP."""

    def setUp(self):
        self.fixture = fixtures.InputPolicyTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        code, output, errors = self.fixture.call(["build", "--protein", str(self.fixture.protein), "--ligand",
            str(self.fixture.ligand), "--out", str(self.root / "task"), "--dry-run", "--no-preview", "--json"])
        self.assertEqual(code, 0, errors)
        self.directory = Path(json.loads(output)["directory"])
        save_account("default", "account-a")
        save_account("other", "account-b")
        bind_task_account(self.directory, jwt("account-a"), "default")

    def test_foreground_and_background_resume_refuse_another_account(self):
        for extra in (["--foreground"], []):
            with self.subTest(mode=extra or "background"), \
                    patch("charmm_gui_cli.pipeline.background.subprocess.Popen") as spawn:
                code, _, errors = self.fixture.call([*extra, "--account", "other", "build-resume", str(self.directory),
                                                     "--no-preview", "--json"])
                self.assertEqual(code, 2, errors)
                self.assertIn("belongs to another CHARMM-GUI account", errors)
                self.assertIn("--account default", errors)
                spawn.assert_not_called()
        self.assertEqual(json.loads((self.directory / "account.json").read_text())["account"], "default")


if __name__ == "__main__":
    unittest.main()
