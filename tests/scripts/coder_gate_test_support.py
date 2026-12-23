"""Shared script location, loader and Git identity for coder-gate tests."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
REAL_CLAUDE = pathlib.Path(os.environ.get("CODE_STEP_REAL_CLAUDE") or HERE.parent.parent / "claude" / ".claude")
GATE_SCRIPT = pathlib.Path(os.environ.get("HOOK_SCRIPTS_DIR") or REAL_CLAUDE / "scripts" / "code") / "coder_gate.py"
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}

if str(GATE_SCRIPT.parent.parent / "lib") not in sys.path:
    sys.path.insert(0, str(GATE_SCRIPT.parent.parent / "lib"))


def commands_with(coder, outcome):
    return list(importlib.import_module("script_utils").details_with_outcome(coder["commands"], outcome))


def load_check_scope():
    return importlib.import_module("check_scope")


def load_gate_module():
    spec = importlib.util.spec_from_file_location("coder_gate_under_test", GATE_SCRIPT)
    gate_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate_module)
    return gate_module


class CoderGateRepoCase(unittest.TestCase):
    """Shared temporary git repo and CLI/hook runners for coder-gate tests."""

    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.repo = pathlib.Path(temp_directory.name) / "repo"
        self.repo.mkdir()
        self.home = pathlib.Path(temp_directory.name) / "home"
        self.home.mkdir()
        self.env = {**os.environ, **GIT_IDENTITY, "HOME": str(self.home), "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        self.env.pop("GATE_PROBE", None)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True, env=self.env)

    def run_gate(self, *arguments, cwd=None, **options):
        return subprocess.run(
            [sys.executable, "-B", str(GATE_SCRIPT), *arguments],
            cwd=cwd or self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            **options,
        )

    def gate_set(self, *arguments):
        return self.run_gate("set", *arguments)

    def gate_verb(self, verb):
        return self.run_gate(verb)

    def gate_hook(self):
        event = {
            "agent_type": "coder",
            "agent_id": "a1",
            "cwd": str(self.repo),
            "tool_input": {"message": "BEHAVIOR: done"},
        }
        return self.run_gate("hook", input=json.dumps(event))

    def stored_gate(self):
        return json.loads((self.repo / ".git/coder-gate.json").read_text())


class CommandCheckScopeCase(unittest.TestCase):
    """Shared temporary project and scope helper for command-scope tests."""

    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.project = pathlib.Path(temp_directory.name)
        self.gate = load_gate_module()

    def write_makefile(self, text, folder="", name="Makefile"):
        makefile_folder = self.project / folder
        makefile_folder.mkdir(parents=True, exist_ok=True)
        (makefile_folder / name).write_text(text)

    def scope(self, command):
        return importlib.import_module("check_scan").command_check_scope(command, self.project)
