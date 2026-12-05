"""molsysforge mcp: JSON-RPC over stdio, tools built from the CLI's own options."""

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from molsysforge import mcp_server
from molsysforge.cli import main, parser


class MCPServerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="cgui-mcp-")).resolve()
        environment = {key: value for key, value in os.environ.items()
                       if key not in ("MOLSYSFORGE_TOKEN", "MOLSYSFORGE_ACCOUNT")}
        environment.update(XDG_DATA_HOME=str(self.root / "data"), XDG_CONFIG_HOME=str(self.root / "config"))
        for context in (patch.dict(os.environ, environment, clear=True),
                        patch("pathlib.Path.home", return_value=self.root / "home"),
                        patch("requests.Session.request", side_effect=AssertionError("No network in unit tests"))):
            context.start()
            self.addCleanup(context.stop)

    def exchange(self, *messages):
        stdin = io.StringIO("".join((message if isinstance(message, str) else json.dumps(message)) + "\n"
                                    for message in messages))
        stdout = io.StringIO()
        with contextlib.redirect_stderr(io.StringIO()):  # progress lines of the commands
            self.assertEqual(mcp_server.serve(None, stdin=stdin, stdout=stdout), 0)
        return [json.loads(line) for line in stdout.getvalue().splitlines()]

    def call(self, name, arguments):
        response, = self.exchange({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                   "params": {"name": name, "arguments": arguments}})
        result = response["result"]
        return result["isError"], json.loads(result["content"][0]["text"])

    def test_handshake_listing_and_protocol_errors(self):
        responses = self.exchange(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"},
            {"jsonrpc": "2.0", "id": 4, "method": "resources/list"},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "login", "arguments": {}}},
            "not json")
        self.assertEqual([response.get("id") for response in responses], [1, 2, 3, 4, 5, None])  # no reply to the notification
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("tools", responses[0]["result"]["capabilities"])
        names = [tool["name"] for tool in responses[1]["result"]["tools"]]
        self.assertEqual(names, list(mcp_server.TOOLS))
        self.assertFalse({"login", "logout", "account", "clean", "forget", "restore"} & set(names))
        self.assertEqual(responses[2]["result"], {})
        self.assertEqual([responses[3]["error"]["code"], responses[4]["error"]["code"], responses[5]["error"]["code"]],
                         [-32601, -32602, -32700])
        newest, = self.exchange({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(newest["result"]["protocolVersion"], mcp_server.PROTOCOL_VERSIONS[0])

    def test_schemas_follow_the_command_options_and_leave_out_unsafe_ones(self):
        tools = {tool["name"]: tool["inputSchema"] for tool in mcp_server.tool_list()}
        build = tools["start_build"]["properties"]
        self.assertEqual(build["builder"], {**build["builder"], "type": "string", "enum": ["api", "web"]})
        self.assertEqual((build["hmr"]["type"], build["length"]["type"], build["dry_run"]["type"]), ("boolean", "number", "boolean"))
        self.assertTrue(build["salt_concentration"]["description"])
        for hidden in ("wait", "json", "lang", "foreground", "token_file", "cookies"):
            self.assertNotIn(hidden, build)
        self.assertEqual(tools["task_status"]["required"], ["target"])
        # jobs resume defaults to the latest task; an agent must still name the task it resumes.
        self.assertIsNone(parser().parse_args(["jobs", "resume"]).target)
        self.assertEqual(tools["resume_task"]["required"], ["target"])
        self.assertNotIn("confirm_not_submitted", tools["reconcile_task"]["properties"])
        for schema in tools.values():
            self.assertFalse(schema["additionalProperties"])
            self.assertIn("account", schema["properties"])

    def test_tool_arguments_parse_exactly_like_the_command_line(self):
        arguments = {"protein": "protein.pdb", "ligand": "bound.sdf", "name": "receptor-a", "builder": "web", "size": "length",
                     "upper": "POPE:POPG=7:3", "lower": "POPE:POPG=7:3", "length": 110, "hmr": False, "wyf": True,
                     "engines": ["gromacs", "openmm"], "dry_run": True, "config": "system.yaml", "account": "lab"}
        via_tool = parser().parse_args(mcp_server._argv("start_build", arguments))
        direct = parser().parse_args(["--account", "lab", "--json", "build", "system.yaml", "--protein", "protein.pdb",
                                      "--ligand", "bound.sdf", "--name", "receptor-a", "--builder", "web", "--size", "length",
                                      "--upper", "POPE:POPG=7:3", "--lower", "POPE:POPG=7:3", "--length", "110", "--no-hmr",
                                      "--wyf", "--engines", "gromacs,openmm", "--dry-run"])
        self.assertEqual(vars(via_tool), vars(direct))
        for bad in ({"bogus": 1}, {"hmr": "yes"}, {"dry_run": "yes"}, {"name": True}):
            with self.subTest(arguments=bad), self.assertRaises(ValueError):
                mcp_server._argv("start_build", bad)

    def test_results_and_errors_are_the_commands_json(self):
        self.assertEqual(self.call("list_tasks", {}), (False, {"jobs": [], "next_step": "molsysforge jobs resume NAME"}))
        failed, value = self.call("task_status", {"target": "missing"})
        self.assertTrue(failed)
        self.assertEqual((value["error"]["message_key"], value["error"]["next_step"], value["exit_code"]),
                         ("jobs.unknown", "molsysforge jobs list", 2))
        failed, value = self.call("task_status", {"bogus": 1})
        self.assertEqual((failed, value["error"]["category"]), (True, "invalid_arguments"))
        failed, value = self.call("start_build", {"protein": "a.pdb", "ligand": "b.sdf", "builder": "web", "box": "octagon"})
        self.assertTrue(failed)
        self.assertIn("--box", value["error"]["message"])

    def test_commands_cannot_read_or_write_the_protocol_streams(self):
        def noisy(argv):
            print("stray output")
            input()  # end of file, never the next request
        with patch("molsysforge.cli.main", side_effect=noisy):
            responses = self.exchange({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                       "params": {"name": "list_tasks", "arguments": {}}},
                                      {"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertEqual([response["id"] for response in responses], [1, 2])
        self.assertTrue(responses[0]["result"]["isError"])

    def test_server_account_is_forwarded_unless_the_call_names_one(self):
        seen = []
        with patch("molsysforge.cli.main", side_effect=lambda argv: seen.append(argv) or 0):
            mcp_server.call_tool("list_tasks", {}, server_options={"account": "lab", "lang": "en"})
            mcp_server.call_tool("list_tasks", {"account": "other"}, server_options={"account": "lab"})
        self.assertEqual(seen[0][:4], ["--lang", "en", "--account", "lab"])
        self.assertEqual(seen[1].count("--account"), 1)
        self.assertIn("other", seen[1])

    def test_cli_json_mode_prints_errors_as_json(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["--json", "jobs", "status", "missing"])
        self.assertEqual(code, 2)
        error = json.loads(out.getvalue())["error"]
        self.assertEqual((error["message_key"], error["category"]), ("jobs.unknown", "operation_error"))
        self.assertTrue(error["localized_message"])


if __name__ == "__main__":
    unittest.main()
