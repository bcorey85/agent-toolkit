"""Runs open_page.py against a stub herdr-api that records its call."""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

import toolkit_paths
from stubs import write_stub

OPEN_PAGE = pathlib.Path(os.environ.get("OPEN_PAGE_SCRIPT", toolkit_paths.TOOLS_DIR / "open_page.py"))


class OpenPageTest(unittest.TestCase):
    def test_a_lane_shows_the_page_in_its_orchestrators_pane_and_hears_the_answer_in_its_own(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = pathlib.Path(os.path.realpath(scratch.name))
        (root / "claude/sessions").mkdir(parents=True)
        row = {"pid": os.getpid(), "sessionId": "s-lead", "name": "lead"}
        (root / f"claude/sessions/{os.getpid()}.json").write_text(json.dumps(row))
        agents = {"agents": [{"agent": "claude", "pane_id": "p-lead", "agent_session": {"value": "s-lead"}}]}
        listed = json.dumps({"result": agents})
        (root / "bin").mkdir()
        write_stub(
            root / "bin/herdr-api",
            f"if [ \"$1\" = agent ]; then echo '{listed}'; else printf '%s\\n' \"$@\" > '{root}/call'; fi",
        )
        page = root / "breakdown.md"
        page.write_text("The page\n")
        env = {
            **os.environ,
            "CLAUDE_CONFIG_DIR": str(root / "claude"),
            "HERDR_PANE_ID": "p-lane",
            "PATH": f"{root}/bin:{os.environ['PATH']}",
        }

        opened = subprocess.run(["python3", str(OPEN_PAGE), str(page), "lead"], env=env, capture_output=True, text=True)

        self.assertEqual(opened.stdout, f"opened: {page}\n", opened.stderr)
        call = (root / "call").read_text().splitlines()
        self.assertEqual(call[call.index("--target-pane") + 1], "p-lead")
        self.assertIn("PLANNOTATOR_TUI_DELIVER_TO=p-lane", call)
        self.assertIn(f"PLANNOTATOR_TUI_FILE={page}", call)


if __name__ == "__main__":
    unittest.main()
