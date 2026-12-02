"""Credential, session-file and login failures that must stay recoverable."""

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import requests

from charmm_gui_cli.cli import main
from charmm_gui_cli.remote import sessions
from charmm_gui_cli.remote.api import Client, SubmissionUnknown
from charmm_gui_cli.remote.http_retry import new_session
from charmm_gui_cli.remote.web import WebClient
from charmm_gui_cli.store.auth import ToolError
from charmm_gui_cli.store.configuration import composition
from tests import test_session_renewal as renewal


class SessionRobustnessTests(unittest.TestCase):
    def setUp(self):
        self.f = renewal.SessionRenewalTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def quiet(self):
        return contextlib.redirect_stderr(io.StringIO())

    def test_netrc_never_replaces_the_token_or_adds_credentials(self):
        netrc = self.f.root / "netrc"
        netrc.write_text("default login other password unrelated\n")
        with patch.dict(os.environ, {"NETRC": str(netrc)}):
            for session in (new_session(), Client().session, WebClient().session):
                request = session.prepare_request(requests.Request("GET", "https://www.charmm-gui.org/", headers={"Authorization": "Bearer token"}))
                self.assertEqual(request.headers["Authorization"], "Bearer token")
                request = session.prepare_request(requests.Request("GET", "https://github.com/"))
                self.assertNotIn("Authorization", request.headers)

    def response(self, text="job 123"):
        response = requests.Response()
        response.status_code, response._content, response.url = 200, text.encode(), "https://www.charmm-gui.org/"
        return response

    def test_post_response_survives_a_session_file_failure(self):
        for failure in (ToolError(key="session.changed", category="authentication"), OSError(28, "full")):
            session = Mock()
            session.request.return_value = self.response()
            web = WebClient(session=session)
            with patch.object(web, "save_cookies", side_effect=failure), self.quiet() as error:
                self.assertEqual(web.request("POST", "?doc=input/pdbreader").text, "job 123")
                self.assertTrue(error.getvalue())
                with self.assertRaises((ToolError, OSError)):
                    web.request("GET", "?doc=input/pdbreader")

    def test_login_transport_failure_is_not_an_unknown_modeling_submission(self):
        web = WebClient(session=Mock())
        page = self.response('<form action="?doc=sign"><input type="password" name="password"></form>')
        error = SubmissionUnknown("unknown", cause_category="transient_network")
        with patch.object(web, "request", side_effect=[page, error]), self.assertRaises(ToolError) as caught:
            web.login("a@b.invalid", "secret")
        self.assertNotIsInstance(caught.exception, SubmissionUnknown)
        self.assertEqual((caught.exception.category, caught.exception.retryable), ("transient_network", True))

    def test_transient_renewal_failure_is_retryable_without_cooldown(self):
        manager = self.f.profile()
        self.f.login_mocks(web_error=ToolError("network", category="transient_network"))
        for _ in range(2):
            with self.quiet(), self.assertRaises(ToolError) as caught:
                manager.token(self.f.old)
            self.assertEqual((caught.exception.category, caught.exception.retryable), ("transient_network", True))
        self.assertFalse(list(self.f.root.glob("*renew-failure*")))

    def web(self, manager, value="fixture-old-cookie"):
        web = WebClient()
        web.session.cookies.set("sid", value, domain="www.charmm-gui.org", secure=True)
        web._credential_generation = manager.profile["generation"]
        return web

    def test_interrupted_cookie_refresh_keeps_a_usable_pair(self):
        manager = self.f.profile(token=self.f.new)
        before, real = self.f.cookies.read_bytes(), sessions._session_json
        def interrupted(path, value):
            if path == sessions.account_path(self.f.token):
                raise KeyboardInterrupt
            real(path, value)
        with patch.object(sessions, "_session_json", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
            manager.persist_cookies(self.web(manager, "refreshed"))
        self.assertEqual(self.f.cookies.read_bytes(), before)
        self.assertEqual(manager.token(self.f.new), self.f.new)

    def test_unchanged_cookies_are_not_rewritten(self):
        manager = self.f.profile(token=self.f.new)
        with patch.object(sessions, "_session_json") as write:
            manager.persist_cookies(self.web(manager))
        write.assert_not_called()

    def test_logout_still_works_after_a_killed_cookie_refresh(self):
        self.f.profile(token=self.f.new)
        sessions._session_json(self.f.cookies, {"version": 1, "cookies": []})
        sessions.logout(self.f.token)
        self.assertFalse(self.f.token.exists() or self.f.cookies.exists())
        self.assertEqual(self.f.vault.passwords, {})

    def login(self, email, remember):
        api, web = Mock(), self.f.stack.enter_context(contextlib.nullcontext(WebClient()))
        api.login.return_value = self.f.new
        web.login = Mock(return_value={"web_authenticated": True})
        return sessions.login_session(self.f.token, self.f.cookies, email, "fixture-secret", save_password=remember, api=api, web=web)

    def test_no_remembered_password_outlives_its_profile(self):
        with patch.object(sessions, "_backend_id", return_value="fixture"):
            for second in (("a@x.invalid", False), ("b@x.invalid", True), ("b@x.invalid", False)):
                self.login("a@x.invalid", True)
                self.login(*second)
                sessions.logout(self.f.token)
                self.assertEqual(self.f.vault.passwords, {}, second)

    def test_interrupted_login_rolls_the_password_back(self):
        with patch.object(sessions, "_backend_id", return_value="fixture"), \
                patch.object(sessions, "save_pair", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.login("a@x.invalid", True)
        self.assertEqual(self.f.vault.passwords, {})

    def test_lipid_ratios_use_plain_ascii_numbers(self):
        composition("POPC:POPE=7:3")
        for value in ("POPC:POPE=1_0:1", "POPC:POPE=１:1"):
            with self.assertRaises(ToolError):
                composition(value)


class CommandLineTests(unittest.TestCase):
    def call(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            try:
                code = main(list(args))
            except SystemExit as exit:
                code = exit.code
        return code, output.getvalue(), error.getvalue()

    def parse(self, *args):
        from charmm_gui_cli.cli import parser
        return parser().parse_args(["build", "--protein", "p.pdb", "--ligand", "l.sdf", *args])

    def test_repeated_terminal_and_drop_options_are_joined(self):
        args = self.parse("--n-terminal", "A=ACE", "--n-terminal", "B=ACE", "--drop-hetero", "ZN", "--drop-hetero", "MG")
        self.assertEqual((args.n_terminal, args.drop_hetero), ("A=ACE,B=ACE", "ZN,MG"))
        self.assertEqual(self.parse("--c-terminal", "CT2").c_terminal, "CT2")

    def test_conflicting_global_terminals_are_an_error(self):
        self.assertEqual(self.call("build", "--n-terminal", "ACE", "--n-terminal", "A=NTER", "--protein", "p", "--ligand", "l")[0], 2)

    def test_web_step_keeps_repeated_form_rows(self):
        seen = {}
        def submit(client, snapshot, out, fields, files):
            seen.update(fields=fields)
            return {}
        with patch.object(WebClient, "submit_snapshot", submit):
            code, _, _ = self.call("web-step", "s.html", "--out", "o.html", "--set", "x[]=1", "--set", "x[]=2", "--set", "x[]=3", "--set", "y=4")
        self.assertEqual((code, seen["fields"]), (0, {"x[]": ["1", "2", "3"], "y": "4"}))
        self.assertEqual(self.call("web-step", "s.html", "--out", "o.html", "--file", "a=1", "--file", "a=2")[0], 2)

    def test_email_prompt_does_not_enter_stdout(self):
        from charmm_gui_cli.presentation.prompts import ask
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error, \
                patch.object(sys, "stdin", io.StringIO("me@x.invalid\n")):
            self.assertEqual(ask("email: "), "me@x.invalid")
        self.assertEqual((output.getvalue(), error.getvalue()), ("", "email: "))

    def test_watch_log_lines_leave_piped_stdout_to_json(self):
        from charmm_gui_cli.pipeline import background
        import tempfile
        directory = Path(tempfile.mkdtemp()).resolve() / ".charmm-gui"
        directory.mkdir()
        background.log_path(directory).write_text("[12:00:00] [charmm-gui-cli] working\n")
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            background.watch(directory, json_output=True)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("working", error.getvalue())

    def run_encoded(self, encoding, value):
        from charmm_gui_cli import cli
        stream = io.TextIOWrapper(io.BytesIO(), encoding=encoding)
        with patch.object(sys, "stdout", stream):
            cli.emit(value)
            stream.flush()
        return json.loads(stream.buffer.getvalue().decode(encoding))

    def test_json_is_complete_in_every_output_encoding(self):
        value = {"text": "膜 é — 😀"}
        for encoding in ("utf-8", "ascii", "iso8859-1"):
            self.assertEqual(self.run_encoded(encoding, value), value)

    def test_closed_pipe_is_not_a_filesystem_failure(self):
        with patch("charmm_gui_cli.cli.dispatch", side_effect=BrokenPipeError):
            code, _, error = self.call("doctor")
        self.assertEqual((code, error), (141, ""))

    def test_diagnostics_never_emit_terminal_controls(self):
        code, _, error = self.call("jobs", "status", "./\x1b[31mesc")
        self.assertEqual(code, 2)
        self.assertNotIn("\x1b", error)

    def test_malformed_files_are_errors_not_tracebacks(self):
        import tempfile
        root = Path(tempfile.mkdtemp()).resolve()
        (root / "binary").write_bytes(b"\xff\xfe\x00bad")
        (root / "list.json").write_text("[]")
        (root / "good.json").write_text(json.dumps({"ligand": {"resname": "LIG"}}))
        for manifest in ("binary", "list.json"):
            code, _, error = self.call("validate", str(root), "--input-manifest", str(root / manifest), "--out", str(root / "out"))
            self.assertEqual(code, 2, error)
            self.assertFalse((root / "out").exists())
        code, _, _ = self.call("validate", str(root / "binary"), "--input-manifest", str(root / "good.json"), "--out", str(root / "out"))
        self.assertEqual(code, 2)
        self.assertEqual(self.call("--token-file", str(root / "binary"), "auth")[0], 2)
        self.assertEqual(self.call("split", str(root / "binary"), "--out", str(root / "s"), "--accept-conect-bond-orders")[0], 2)


class WorkflowTests(unittest.TestCase):
    def test_ci_cannot_hide_failures_behind_a_pipe(self):
        path = Path(__file__).resolve().parents[1] / ".github/workflows/tests.yml"
        if not path.is_file():
            self.skipTest("Workflow files are not part of the source package")
        import yaml
        job = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["test"]
        self.assertEqual(job["defaults"]["run"]["shell"], "bash")


if __name__ == "__main__":
    unittest.main()
