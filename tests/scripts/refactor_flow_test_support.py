"""Shared repo, git and refactor-flow harness for refactor_flow tests."""

import importlib.machinery
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import fake_jscpd
import row_files
import toolkit_paths
from isolated_state import GIT_ENV

SCRIPT = pathlib.Path(
    os.environ.get("REFACTOR_FLOW_PATH")
    or toolkit_paths.CLAUDE_DIR / "skills" / "refactor" / "scripts" / "refactor_flow.py"
)
REAL_CLAUDE_DIR = os.environ.get("REFACTOR_CLAUDE_DIR") or str(toolkit_paths.CLAUDE_DIR)
REAL_SCRIPTS_DIR = pathlib.Path(REAL_CLAUDE_DIR) / "scripts"
BRANCH_BASE = os.environ.get("BRANCH_BASE_SCRIPT") or str(REAL_SCRIPTS_DIR / "tools" / "branch-base")
LOG_REVIEW_FINDING = pathlib.Path(REAL_CLAUDE_DIR) / "skills" / "review" / "log-review-finding"

# The duplicate a real jscpd 5.4.3 JSON report holds for src/a.js and "src/sub dir/b copy.js": names are
# relative to the target, and one name has a space.
JSCPD_REAL = [fake_jscpd.duplicate(("a.js", 1, 48), ("sub dir/b copy.js", 1, 48), "javascript")]


def load_script_module():
    sys.path.insert(0, str(SCRIPT.parent))
    loader = importlib.machinery.SourceFileLoader("refactor_flow_under_test", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class RefactorFlowCase(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name)
        self.home = self.temp_root / "home"
        self.row_env = row_files.install(self.temp_root)
        self.escapes = pathlib.Path(self.row_env["REVIEW_ESCAPES_FILE"])
        (self.home / ".claude").mkdir(parents=True)
        self.repo = self.make_repo("myrepo")

    def make_repo(self, name):
        repo = self.temp_root / name
        repo.mkdir()
        self.git("init", "-q", "-b", "main", cwd=repo)
        (repo / "README.md").write_text("hello\n")
        self.git("add", "-A", cwd=repo)
        self.git("commit", "-q", "-m", "init", cwd=repo)
        return repo

    def git(self, *args, cwd=None):
        env = {**os.environ, **GIT_ENV}
        return subprocess.run(
            ["git", *args], cwd=cwd or self.repo, env=env, check=True, capture_output=True, text=True
        ).stdout

    def write(self, rel, body):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)

    def write_bytes(self, rel, body):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    def commit_all(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def branch_with(self, files):
        self.git("checkout", "-q", "-b", "feature")
        for rel, body in files.items():
            self.write(rel, body)
        self.commit_all("work")

    def flow(self, *args, extra_env=None, cwd=None):
        env = {
            **os.environ,
            **GIT_ENV,
            "HOME": str(self.home),
            "CLAUDE_TOOLKIT_TELEMETRY": "1",
            "REFACTOR_CLAUDE_DIR": REAL_CLAUDE_DIR,
            "BRANCH_BASE_SCRIPT": BRANCH_BASE,
            "REVIEW_ESCAPES_FILE": str(self.escapes),
            # No test reaches the real jscpd (npx) unless it names a stub.
            "REFACTOR_JSCPD_CMD": "/nonexistent-jscpd",
            **self.row_env,
            **(extra_env or {}),
        }
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=cwd or self.repo, env=env, capture_output=True, text=True
        )

    def last_line(self, done):
        return [line for line in done.stdout.splitlines() if line.strip()][-1]

    def run_row(self, done):
        """The one `Run row:` line a prep verb printed."""
        self.assertEqual(done.returncode, 0, done.stderr)
        rows = [line for line in done.stdout.splitlines() if line.startswith("Run row: ")]
        self.assertEqual(len(rows), 1, done.stdout)
        return rows[0]

    def run_writer(self, row, *flags):
        env = {**os.environ, **GIT_ENV, **self.row_env, "HOME": str(self.home), "CLAUDE_TOOLKIT_TELEMETRY": "1"}
        command = [
            "bash",
            str(LOG_REVIEW_FINDING),
            *flags,
            *row.split()[3:],
            "lane=code",
            "n_findings=0",
            "result=PASS",
        ]
        logged = subprocess.run(command, cwd=self.repo, env=env, capture_output=True, text=True)
        self.assertEqual(logged.returncode, 0, logged.stderr)

    def diff_loc(self, done):
        row = self.run_row(done)
        if "diff_loc=" in row:
            return row.rsplit("diff_loc=", 1)[1]
        self.run_writer(row)
        return str(row_files.file_rows(self.row_env, "REVIEW_FINDINGS_FILE")[-1]["diff_loc"])

    def growth_args(self, prep):
        """The --merge-base and --before-tree arguments of the growth check a simplify-prep run printed."""
        lines = [line for line in prep.stdout.splitlines() if line.startswith("Growth check")]
        self.assertEqual(len(lines), 1, prep.stdout)
        command = "python3 ~/.claude/skills/refactor/scripts/refactor_flow.py simplify-growth "
        self.assertTrue(lines[0].startswith(f"Growth check after the fixes: {command}"), lines[0])
        words = lines[0].split()
        merge_base = words[words.index("--merge-base") + 1]
        before_tree = words[words.index("--before-tree") + 1]
        return ["--merge-base", merge_base, "--before-tree", before_tree]
