"""Shared Git repo, worktree and suite-receipt fixture for land_lane tests."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from isolated_state import GIT_ENV
from toolkit_paths import LAND_LANE_SCRIPT, LIB_DIR, TOOLS_DIR

if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

SUITE_RECEIPT_SCRIPT = TOOLS_DIR / "suite_receipt.py"


class LandLaneFixture(unittest.TestCase):
    """The repos, the lane and the helpers; it holds no test."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = pathlib.Path(temp.name)
        # pull_keep_index.py, which land_lane.py runs last, reads the session folder and id.
        config_dir = self.tmp / "claude-config"
        (config_dir / "sessions").mkdir(parents=True)
        environment = {**GIT_ENV, "CLAUDE_CONFIG_DIR": str(config_dir), "CLAUDE_CODE_SESSION_ID": "self-id"}
        patcher = unittest.mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.marker = self.tmp / "suite-ran"
        self.remote = self.tmp / "origin.git"
        self.git(self.tmp, "init", "-q", "--bare", "-b", "master", str(self.remote))
        self.main = self.clone("main")
        self.write(self.main, "shared.txt", "1\n")
        self.write(self.main, "other.txt", "1\n")
        self.git(self.main, "add", "-A")
        self.git(self.main, "commit", "-qm", "one")
        self.git(self.main, "push", "-q", "-u", "origin", "HEAD:master")
        # A lane is a worktree of the main checkout, so the two share one object store.
        self.lane = self.tmp / "lane"
        self.git(self.main, "worktree", "add", "-q", "-b", "lane", str(self.lane))
        self.write_suite(f"touch {self.marker}")

    def git(self, folder, *arguments):
        finished = subprocess.run(["git", "-C", str(folder), *arguments], capture_output=True, text=True)
        self.assertEqual(finished.returncode, 0, finished.stderr)
        return finished.stdout.strip()

    def clone(self, name):
        folder = self.tmp / name
        self.git(self.tmp, "clone", "-q", str(self.remote), str(folder))
        return folder

    def write(self, folder, name, text):
        (folder / name).write_text(text)

    def lane_commit(self, name, text):
        self.write(self.lane, name, text)
        self.git(self.lane, "add", name)
        self.git(self.lane, "commit", "-qm", f"lane {name}")

    def push_from_elsewhere(self, name, text):
        other = self.clone("elsewhere")
        self.write(other, name, text)
        self.git(other, "add", name)
        self.git(other, "commit", "-qm", f"elsewhere {name}")
        self.git(other, "push", "-q", "origin", "HEAD:master")
        shutil.rmtree(other)

    def write_suite(self, commands):
        """Commit the lane's own tests/run.sh, the suite land_lane.py runs."""
        (self.lane / "tests").mkdir(exist_ok=True)
        self.write(self.lane / "tests", "run.sh", commands + "\n")
        self.git(self.lane, "add", "tests/run.sh")
        self.git(self.lane, "commit", "-qm", "lane suite")

    def land(self, suite=None, extra_env=None, extra_arguments=()):
        if suite:
            self.write_suite(suite)
        env = {**os.environ, **(extra_env or {})}
        return subprocess.run(
            [sys.executable, str(self.land_script()), str(self.lane), *extra_arguments],
            capture_output=True,
            text=True,
            env=env,
        )

    def record_green_receipt(self, scope="full"):
        """A green suite receipt for the lane's work tree, written through suite_receipt.py record."""
        tree = subprocess.run(
            [sys.executable, str(SUITE_RECEIPT_SCRIPT), "tree", str(self.lane)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        summary = self.tmp / "summary.json"
        summary.write_text(json.dumps({"tests": 5, "failed_files": []}))
        subprocess.run(
            [
                sys.executable,
                str(SUITE_RECEIPT_SCRIPT),
                "record",
                str(self.lane),
                "--tree",
                tree,
                "--exit",
                "0",
                "--scope",
                scope,
                "--summary",
                str(summary),
            ],
            check=True,
        )

    def land_script(self):
        return LAND_LANE_SCRIPT

    def origin_master(self):
        return self.git(self.remote, "rev-parse", "master")
