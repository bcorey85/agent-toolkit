"""The installed copy of adr_flow, the throwaway repository and the helpers shared by its tests."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import toolkit_paths

CLAUDE_DIR = toolkit_paths.CLAUDE_DIR
SCRIPT = pathlib.Path(os.environ.get("ADR_FLOW_PATH") or CLAUDE_DIR / "skills" / "adr" / "scripts" / "adr_flow.py")
SCRIPT_UTILS = pathlib.Path(
    os.environ.get("ADR_SCRIPT_UTILS_PATH") or CLAUDE_DIR / "scripts" / "lib" / "script_utils.py"
)
RESOLVE_SCRIPT = pathlib.Path(
    os.environ.get("ADR_RESOLVE_SCRIPT") or CLAUDE_DIR / "scripts" / "tools" / "resolve-task-dir.sh"
)
TEMPLATE = pathlib.Path(os.environ.get("ADR_TEMPLATE") or CLAUDE_DIR / "skills" / "adr" / "adr-template.md")
LIB_DIR = SCRIPT_UTILS.parent
PLANS = "docs/plans"
DECISIONS = "docs/decisions"


def install_into_home(home):
    """Lay the script and what it reads out as the install does, and return the installed script path."""
    installed = home / ".claude" / "skills" / "adr" / "scripts" / "adr_flow.py"
    for source, target in (
        (SCRIPT, installed),
        (SCRIPT.parent / "task_dir_delete.py", installed.parent / "task_dir_delete.py"),
        (SCRIPT_UTILS, home / ".claude" / "scripts" / "lib" / "script_utils.py"),
        *[(module, home / ".claude" / "scripts" / "lib" / module.name) for module in LIB_DIR.glob("*.py")],
        (RESOLVE_SCRIPT, home / ".claude" / "scripts" / "tools" / "resolve-task-dir.sh"),
        (TEMPLATE, home / ".claude" / "skills" / "adr" / "adr-template.md"),
    ):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target)
    return installed


GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}

GOOD_ADR = """# LED-5: Yield view

- **Status**: Accepted
- **PR**: `(pending)`
- **Date**: 2026-10-20
- **Reversibility**: two-way door — cheap to undo

## TL;DR

One sentence. Two sentences.

## Problem

Line one.

## Decision

Line one.

## Alternatives rejected

- **Other** — why not.

## Assumptions

- valid while single-region

## Watch out for

- drift
"""

TEMPLATE_SKELETON = """# ABC-XXX: [Feature name from ticket]

- **Status**: Accepted
- **Supersedes**: [ABC-YYY](link) — omit if none
- **Ticket**: [ABC-XXX](jira-url)
- **PR**: `(pending)` — normal at creation
- **Date**: YYYY-MM-DD
- **Reversibility**: two-way door — [one clause] | one-way door — [one clause]

## TL;DR

[≤3 sentences. Written last.]

## Problem

[1–2 paras]

## Decision

[1–2 paras]

## Alternatives rejected

- **[Option]** — [why not, 1–3 sentences]

## Assumptions

- [Checkable condition: "valid while …" / "revisit if …"]

## Watch out for

- [Latent risk, drift, hidden coupling, deliberate non-goal, or an anti-pattern this work uncovered]
"""

FAKE_GH_FOUND = """#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ["pr", "view"]:
    sys.exit(1)
print('[{"url": "https://github.com/o/r/pull/7"}]')
"""

FAKE_GH_VIEW = """#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ["pr", "view"]:
    print("https://github.com/o/r/pull/3")
    sys.exit(0)
sys.exit(1)
"""

FAKE_GH_EMPTY = """#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ["pr", "view"]:
    sys.exit(1)
print("[]")
"""

FAKE_GH_FAILS = """#!/usr/bin/env python3
import sys
sys.exit(1)
"""

FAKE_GH_LOGS_AND_FINDS = """#!/usr/bin/env python3
import json, sys
with open({log_path!r}, "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["pr", "view"]:
    sys.exit(1)
print('[{{"url": "https://github.com/o/r/pull/7"}}]')
"""


class AdrFlowTestCase(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name).resolve()
        self.home = self.temp_root / "home"
        self.installed_script = install_into_home(self.home)
        self.repo = self.temp_root / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "feature/yield-view")
        self.write("README.md", "hello\n")
        self.commit_paths("init", "README.md")
        self.gh = self.fake_gh(FAKE_GH_FAILS)

    def git(self, *args, cwd=None):
        env = {**os.environ, **GIT_ENV}
        return subprocess.run(
            ["git", *args], cwd=cwd or self.repo, env=env, check=True, capture_output=True, text=True
        ).stdout

    def write(self, rel_path, body):
        path = self.repo / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        return path

    def fake_gh(self, body):
        path = self.temp_root / f"gh{len(list(self.temp_root.glob('gh*')))}"
        path.write_text(body)
        path.chmod(0o755)
        return path

    def use_logging_gh(self):
        log_path = self.temp_root / "gh-calls.log"
        self.gh = self.fake_gh(FAKE_GH_LOGS_AND_FINDS.format(log_path=str(log_path)))
        return log_path

    def commit_paths(self, message, *paths, at=None):
        self.git("add", *paths)
        if at:
            self.commit_at(message, at)
        else:
            self.git("commit", "-q", "-m", message)

    def make_task_dir(self, name="LED-5-yield-view", commit=True):
        for file_name in ("00-ticket.md", "01-questions.md", "02-research.md", "03-decisions.md", "spec.md"):
            body = (
                "# t\n**URL:** https://jira.example/LED-5\n"
                if file_name == "00-ticket.md"
                else f"body of {file_name}\n"
            )
            self.write(f"{PLANS}/{name}/{file_name}", body)
        if commit:
            self.commit_paths("plan", PLANS)
        return f"{PLANS}/{name}"

    def make_task_dir_and_draft(self, draft_name="LED-5-yield-view.md"):
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/{draft_name}", GOOD_ADR)
        return task_dir, adr

    def commit_at(self, message, iso_time):
        env = {**os.environ, **GIT_ENV, "GIT_COMMITTER_DATE": iso_time, "GIT_AUTHOR_DATE": iso_time}
        subprocess.run(["git", "commit", "-q", "-m", message], cwd=self.repo, env=env, check=True, capture_output=True)

    def make_draft_newest(self, adr):
        future = time.time() + 1000
        os.utime(adr, (future, future))

    def absolute(self, rel_path):
        return str(self.repo / rel_path)

    def run_flow(self, *args, cwd=None, interpreter=sys.executable):
        env = {key: value for key, value in os.environ.items() if not key.startswith("ADR_") and key != "PYTHONPATH"}
        env.update({**GIT_ENV, "HOME": str(self.home), "ADR_GH": str(self.gh)})
        return subprocess.run(
            [interpreter, str(self.installed_script), *args],
            cwd=cwd or self.repo,
            env=env,
            capture_output=True,
            text=True,
        )

    def check_adr(self, body, name="c.md"):
        adr = self.write(f"{DECISIONS}/{name}", body)
        return self.run_flow("check", str(adr))
