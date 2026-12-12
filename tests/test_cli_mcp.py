"""Unit tests for CLI flags, subcommands, reports, and stdio MCP server."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from devils_advocate.cli import main
from devils_advocate.mcp_server import MCPServer


class TestCliAndMcp(unittest.TestCase):
    def test_cli_doctor_and_demo_formats(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--no-color", "doctor"])
        self.assertEqual(rc, 0)
        self.assertIn("Status:   ready", buf.getvalue())

        with tempfile.TemporaryDirectory() as tmp:
            html_out = Path(tmp) / "dossier.html"
            rc = main(["--format", "html", "--output", str(html_out), "--quiet", "demo"])
            self.assertEqual(rc, 0)
            self.assertTrue(html_out.exists())
            content = html_out.read_text(encoding="utf-8")
            self.assertIn("ASPIC+", content)
            self.assertIn("Preferred", content)

            # Dry-run must not write file
            dry_out = Path(tmp) / "should_not_exist.json"
            rc = main(["--dry-run", "--format", "json", "--output", str(dry_out), "--quiet", "demo"])
            self.assertEqual(rc, 0)
            self.assertFalse(dry_out.exists())

    def test_mcp_initialize_tools_list_and_verdict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            server = MCPServer(root / "mcp.db", workspace_root=root)

            init_resp = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "devils-advocate")

            list_resp = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            tool_names = [t["name"] for t in list_resp["result"]["tools"]]
            self.assertIn("devil_verdict", tool_names)
            self.assertIn("devil_attack", tool_names)

            call_resp = server.handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "devil_verdict", "arguments": {}},
                }
            )
            self.assertFalse(call_resp["result"]["isError"])
            verdict_data = json.loads(call_resp["result"]["content"][0]["text"])
            self.assertEqual(verdict_data["grounded_in"], ["A2", "A4", "A7"])


if __name__ == "__main__":
    unittest.main()
