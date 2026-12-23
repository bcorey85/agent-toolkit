"""Checks for code/phase_scope.py: the phase-end check for tracked files that no phase names."""

import os
import pathlib
import subprocess
import sys

import toolkit_paths
from phase_start_test_support import PhaseStartFixture, git

SCRIPT = pathlib.Path(os.environ.get("PHASE_SCOPE_SCRIPT") or toolkit_paths.CODE_DIR / "phase_scope.py")
PLAN = "docs/plans/s/plan.md"
LOCKFILE = "pnpm-lock.yaml"
DATA_FILES = [f"cfg/a{number:02d}.json" for number in range(21)]
PLAN_TEXT = """# Plan

## Phase Status

- [ ] Phase 1: Edit the module (risk: low)
- [ ] Phase 2: Close pass (risk: high)

## Phase 1: Edit the module

**Files**:
- `mine.py`

#### Automated Verification:

- [ ] **Test-verified**: it runs — `python3 mine.py`

## Phase 2: Close pass

**Close pass** (risk: high) — `/close-branch`.
"""


class PhaseScopeTest(PhaseStartFixture):
    def setUp(self):
        super().setUp()
        self.write(PLAN, PLAN_TEXT)
        self.write(LOCKFILE, "lockfileVersion: 1\n")
        for data_file in DATA_FILES:
            self.write(data_file, "{}\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "plan and data")
        self.write("theirs.py", "# dirty before the run\n")
        started = self.phase_start_with("--new-run", "--phase", PLAN, "1")
        self.assertEqual(started.returncode, 0, started.stderr)

    def write(self, relative_path, text):
        target = self.repo / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def run_script(self, *arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments], cwd=self.repo, capture_output=True, text=True, check=False
        )

    def test_an_unnamed_lockfile_refuses_the_phase_and_is_the_only_file_listed(self):
        self.write("mine.py", "# the phase change\n")
        self.write(PLAN, PLAN_TEXT + "\nA note.\n")
        self.write(LOCKFILE, "lockfileVersion: 2\n")
        result = self.run_script(PLAN, "1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(LOCKFILE, result.stdout)
        self.assertNotIn("mine.py", result.stdout)
        self.assertNotIn("theirs.py", result.stdout)
        self.assertNotIn("plan.md", result.stdout)

    def test_a_named_folder_never_allows_a_manifest_under_it(self):
        self.write("mine.py", "# the phase change\n")
        self.write(PLAN, PLAN_TEXT.replace("- `mine.py`", "- `mine.py`\n- `sub/`"))
        self.write("sub/package.json", "{}\n")
        self.write("sub/other.py", "# under the named folder\n")
        git(self.repo, "add", "sub")
        git(self.repo, "commit", "-q", "-m", "sub files")
        self.write("sub/package.json", '{"changed": true}\n')
        self.write("sub/other.py", "# changed\n")
        result = self.run_script(PLAN, "1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("sub/package.json (dependency file)", result.stdout)
        self.assertNotIn("sub/other.py", result.stdout)

    def test_extensionless_and_base_relative_names_cover_their_files(self):
        extensionless = "install/stow"
        below_base = "claude/scripts/code/tool.py"
        self.write(extensionless, "#!/bin/sh\n")
        self.write(below_base, "# a tool\n")
        git(self.repo, "add", "install", "claude")
        git(self.repo, "commit", "-q", "-m", "named files")

        named = "- `mine.py`\n- `install/stow`\n- `code/tool.py:1-2`"
        self.write(PLAN, PLAN_TEXT.replace("- `mine.py`", named))
        self.write(extensionless, "#!/bin/bash\n")
        self.write(below_base, "# changed\n")
        self.write(DATA_FILES[0], '{"changed": true}\n')

        result = self.run_script(PLAN, "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [DATA_FILES[0]])

    def test_more_than_twenty_unnamed_files_refuse_the_phase_and_are_listed(self):
        self.write("mine.py", "# the phase change\n")
        for data_file in DATA_FILES:
            self.write(data_file, '{"formatted": true}\n')
        result = self.run_script(PLAN, "1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(DATA_FILES[0], result.stdout)
        self.assertNotIn("mine.py", result.stdout)
