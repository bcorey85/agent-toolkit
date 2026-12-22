"""Shared fixtures and synthetic transcript builders for hillclimb_reads tests."""

import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

from toolkit_paths import TOOLS_DIR

SCRIPT = pathlib.Path(os.environ.get("HILLCLIMB_READS_PATH") or TOOLS_DIR / "hillclimb_reads.py")
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
SESSION = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
LANE_ONE = "33333333-3333-4333-8333-333333333333"
LANE_TWO = "44444444-4444-4444-8444-444444444444"
BENCH = "55555555-5555-4555-8555-555555555555"
LONG_LINE = "the quick brown fox jumps over the lazy dog, again and again"
CHANGED_LINE = "a different line of text, long enough to be quoted whole"
SUB_LINE = "the subagent said this long enough line to quote"
EARLY = "2026-01-01T09:00:00.000Z"
PERSISTED = (
    "<persisted-output>\nOutput too large. Full output saved to: "
    "/home/u/.claude/projects/-proj/S/tool-results/{name}\n</persisted-output>"
)


def load_script_module():
    spec = importlib.util.spec_from_file_location("hillclimb_reads_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stamp_at(second):
    return f"2026-11-29T10:00:{second:02d}.000Z"


def session_id(number):
    digit = str(number)
    return f"{digit * 8}-{digit * 4}-4{digit * 3}-8{digit * 3}-{digit * 12}"


def user_row(text, stamp="2026-11-29T10:00:00.000Z"):
    return {"type": "user", "timestamp": stamp, "message": {"role": "user", "content": text}}


def assistant_row(text, stamp="2026-11-29T10:00:01.000Z"):
    return {
        "type": "assistant",
        "timestamp": stamp,
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }


def result_row(text, stamp="2026-11-29T10:00:02.000Z"):
    return {
        "type": "user",
        "timestamp": stamp,
        "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t", "content": text}]},
    }


def call_row(command, stamp=EARLY):
    return {
        "type": "assistant",
        "timestamp": stamp,
        "message": {
            "role": "assistant",
            "content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}],
        },
    }


def lane_row(branch):
    return {
        "type": "user",
        "gitBranch": branch,
        "timestamp": EARLY,
        "message": {"role": "user", "content": f"lane work on {branch}"},
    }


def append_row(file, row):
    with open(file, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")


def child_rows(parent, title=None):
    """The rows of a subprocess child of `parent`; a title that starts `child of ` makes it a worker."""
    session = {"id": parent, "type": "claude_code_session", "started": EARLY, "via": "subprocess"}
    rows = [{"type": "derived-from", "sessions": [session]}]
    if title:
        rows.append({"type": "custom-title", "customTitle": title})
    work_row = user_row("child work", stamp_at(0))
    return [*rows, work_row]


class HillclimbReadsCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = pathlib.Path(self.tmp.name)
        self.config = root / "config"
        self.state = root / "state"
        self.project = self.config / "projects" / "-proj"
        self.project.mkdir(parents=True)
        self.env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.config), "XDG_CACHE_HOME": str(self.state)}
        self.env.pop(SESSION_ENV, None)

    def write(self, name, rows, raw=None, project=None):
        file = (project or self.project) / name
        file.parent.mkdir(parents=True, exist_ok=True)
        text = raw if raw is not None else "".join(json.dumps(row) + "\n" for row in rows)
        file.write_text(text, encoding="utf-8")
        return file

    def run_script(self, *args, stdin="", env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env=env or self.env,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=60,
            start_new_session=True,
        )

    def start(self, rows=None, *extra):
        self.write(f"{SESSION}.jsonl", rows or [user_row("hello"), assistant_row(LONG_LINE)])
        result = self.run_script("list", SESSION, *extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.split()[1], result

    def run_dir(self, run):
        return self.state / "hillclimb-reads" / run

    def state_rows(self, run):
        text = (self.run_dir(run) / "reads.jsonl").read_text()
        return [json.loads(line) for line in text.splitlines()]

    def project_files(self):
        return {str(file): file.read_bytes() for file in self.config.rglob("*") if file.is_file()}

    def page_total(self, listed):
        found = re.search(r"(\d+) pages group t1", listed.stdout)
        if found is None:
            self.fail(listed.stdout)
        return int(found.group(1))

    def big_rows(self):
        return [user_row(LONG_LINE), result_row("x" * 60000)]

    def read_all_pages(self, run, group, total):
        """Print and quote every page of a big_rows group with `next`; returns the last output."""
        out = self.run_script("next", run, group)
        for page in range(1, total + 1):
            self.assertIn(f"· page {page} of {total}", out.stdout)
            out = self.run_script("next", run, group, "--quote", LONG_LINE if page == 1 else "x" * 40)
            self.assertEqual(out.returncode, 0, out.stderr)
        return out

    def save_done(self, run, *groups, env=None):
        """Save the done row of each group with no moment, so `check` can pass."""
        for group in groups or ("t1",):
            saved = self.run_script("moments", run, group, "--done", env=env)
            self.assertEqual(saved.returncode, 0, saved.stderr)
