"""Shared fixtures and helpers for the review/review_core.py test files."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_driver_test_support import write_text
from toolkit_paths import LIB_DIR, REVIEW_DIR

SCRIPT = os.environ.get("REVIEW_CORE_SCRIPT", str(REVIEW_DIR / "review_core.py"))
GRADES = {"advisory": ("nit", "core:N", "other")}
DEFAULT_GRADE = ("should-fix", "core:S4", "bug")
IMPORTS_APP = f"{sys.executable} -B -c 'import app'"
BROKEN_ADD = "def add(a, b):\n    return a - b\n"
WRONG_OP = {"file": "app.py", "line": 2, "severity": "fix", "title": "Wrong op", "detail": "+"}
FLOATS_ASK = {"file": "app.py", "line": 1, "severity": "ask", "title": "Floats?", "detail": "?"}
GUARDED_SAVE = "def save(order):\n    with transaction.atomic():\n        put(order)\n"


def run_core(*args):
    proc = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)
    payload = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc.returncode, payload, proc.stderr


def graded(finding):
    level, rule_id, finding_class = GRADES.get(finding["severity"], DEFAULT_GRADE)
    return {"level": level, "rule_id": rule_id, "class": finding_class, **finding}


def write_findings(path, findings):
    write_text(path, json.dumps({"findings": [graded(finding) for finding in findings]}))


def write_skips(root, skipped, name="skips.json"):
    path = os.path.join(root, name)
    write_text(path, json.dumps({"skipped": skipped}))
    return path


def read_state(state):
    with open(state, encoding="utf-8") as handle:
        return json.load(handle)


def receipt_check_command(
    root,
    repo,
    *,
    script_name="fake_check.py",
    cmd_label="make test",
    result="passed",
    exit_code=0,
    satisfied=True,
    skipped=False,
    step_runs_tests=None,
):
    """Write a check script that emits a full_check_receipt row and return its --check command."""
    check_script = os.path.join(root, script_name)
    lines = [
        "import sys",
        f"sys.path.insert(0, {str(LIB_DIR)!r})",
        "import full_check_receipt",
        "repo = sys.argv[1]",
        f"run_id = full_check_receipt.write_started_row(repo, {cmd_label!r}, {cmd_label!r})",
    ]
    if step_runs_tests is not None:
        lines.append(f"full_check_receipt.write_step_row(repo, run_id, 0, {cmd_label!r}, {step_runs_tests!r}, 'whole')")
    lines.append("tree = full_check_receipt.current_tree(repo)")
    lines.append(
        f"full_check_receipt.write_finished_row(repo, run_id, {result!r}, {exit_code!r}, False, False,"
        f" {satisfied!r}, tree, '', skipped={skipped!r})"
    )
    if exit_code:
        lines.append(f"sys.exit({exit_code!r})")
    write_text(check_script, "\n".join(lines) + "\n")
    return f"{sys.executable} -B {check_script} {repo}"


class ReviewCoreHelpers:
    def make_repo(self, extra_files=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = os.path.join(tmp.name, "repo")
        os.makedirs(repo)
        self.git(repo, "init", "-q")
        self.git(repo, "config", "user.email", "test@example.com")
        self.git(repo, "config", "user.name", "Test")
        files = {"app.py": "def add(a, b):\n    return a + b\n", "other.py": "VALUE = 1\n"}
        if extra_files:
            files.update(extra_files)
        for rel_path, content in files.items():
            write_text(os.path.join(repo, rel_path), content)
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-q", "-m", "init")
        return tmp.name, repo

    def git(self, repo, *args):
        return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True)

    def record_findings(self, root, state, findings, name="f.json"):
        fpath = os.path.join(root, name)
        write_findings(fpath, findings)
        return run_core("record", "--state", state, "--in", fpath)

    def start_recorded(self, findings=None, *, edit=None, extra_files=None, start_args=()):
        """Create a repo, apply edits, run `start`, and record findings; return (root, repo, state, rec)."""
        root, repo = self.make_repo(extra_files)
        for rel_path, content in ({"app.py": BROKEN_ADD} if edit is None else edit).items():
            write_text(os.path.join(repo, rel_path), content)
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, *start_args)
        _rc, rec, _ = self.record_findings(root, state, [WRONG_OP] if findings is None else findings)
        return root, repo, state, rec
