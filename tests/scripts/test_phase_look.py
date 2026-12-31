"""Runs phase_look.py in a repo with one phase in its work tree and reads the repo it lays out for the reader."""

import os
import pathlib
import subprocess
import tempfile
import unittest

import toolkit_paths

PHASE_LOOK = pathlib.Path(os.environ.get("PHASE_LOOK_SCRIPT", toolkit_paths.SCRIPTS_DIR / "code/phase_look.py"))


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class PhaseLookTest(unittest.TestCase):
    def test_the_reader_sees_edited_and_new_app_code_alone_as_the_phase(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        repo = pathlib.Path(scratch.name)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.email", "t@example.com")
        git(repo, "config", "user.name", "T")
        for folder in ("app/migrations", "tests", "docs/plans/loans"):
            (repo / folder).mkdir(parents=True)
        (repo / "app/loans.py").write_text("LIMIT = 3\n")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "before")
        (repo / "app/loans.py").write_text("LIMIT = 4\n")
        (repo / "app/returns.py").write_text("LIMIT = 4\n")
        (repo / "app/migrations/0002_limit.py").write_text("limit = 4\n")
        (repo / "tests/test_loans.py").write_text("assert True\n")
        (repo / "docs/plans/loans/breakdown.md").write_text("The page\n")

        laid = subprocess.run(
            ["python3", str(PHASE_LOOK), "lay", "docs/plans/loans"], cwd=repo, capture_output=True, text=True
        )

        self.assertEqual(laid.returncode, 0, laid.stderr)
        folder = pathlib.Path(laid.stdout.strip())
        self.assertEqual((folder / "breakdown.md").read_text(), "The page\n")
        shown = git(folder / "repo", "diff", "--name-only", "main...phase").splitlines()
        self.assertEqual(shown, ["app/loans.py", "app/returns.py"])
        self.assertEqual((folder / "repo/tests/test_loans.py").read_text(), "assert True\n")


if __name__ == "__main__":
    unittest.main()
