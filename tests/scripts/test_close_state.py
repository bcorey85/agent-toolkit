"""CLI checks for lib/close_state.py: AC13 (ADR default and plan yes/no) and AC14 (done refused before cleanup)."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

SCRIPT = pathlib.Path(os.environ.get("CLOSE_STATE_SCRIPT") or toolkit_paths.LIB_DIR / "close_state.py")
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}


class CloseStateTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.tmp = pathlib.Path(temp_dir.name).resolve()
        self.home = self.tmp / "home"
        self.home.mkdir()
        self._repo_count = 0

    def new_repo(self, name=None, branch="feature/close-check"):
        self._repo_count += 1
        repo = self.tmp / (name or f"repo{self._repo_count}")
        repo.mkdir()
        self.git(repo, "init", "-q", "-b", branch)
        self.write_and_commit(repo, "app.py", "x = 1\n", "init")
        return repo

    def git(self, repo, *args):
        return subprocess.run(
            ["git", *args],
            cwd=repo,
            env={**os.environ, **GIT_ENV},
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def write_and_commit(self, repo, rel_path, body, msg="commit"):
        path = repo / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        self.git(repo, "add", rel_path)
        self.git(repo, "commit", "-q", "-m", msg)
        return path

    def set_local_md(self, body):
        local = self.home / ".claude/CLAUDE.local.md"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(body)

    def run_state(self, repo, *args):
        env = {**os.environ, **GIT_ENV, "HOME": str(self.home)}
        res = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
        )
        return res.returncode, json.loads(res.stdout), res.stderr

    def test_adr_default_and_plan_yes_no(self):
        repo = self.new_repo("my-app")
        rc, out, _ = self.run_state(repo, "adr-default", ".")
        self.assertEqual((rc, out), (0, {"adr": "yes"}))

        self.set_local_md("- ADR default (my-app): no\n")
        rc, out, _ = self.run_state(repo, "adr-default", ".")
        self.assertEqual((rc, out), (0, {"adr": "no"}))

        # Linked worktree resolves the main checkout name for ADR default.
        wt = self.tmp / "my-app-linked"
        self.git(repo, "worktree", "add", "-q", "-b", "feature/wt", str(wt))
        rc, out, _ = self.run_state(wt, "adr-default", ".")
        self.assertEqual((rc, out), (0, {"adr": "no"}))

        # check-plan validates explicit yes/no and refuses missing ADR header.
        for label, header, expected_rc, expected_adr in (
            ("yes", "# Plan\n\n> ADR: yes\n\n## Goal\n\nShip.\n", 0, "yes"),
            ("no", "# Plan\n\n> ADR: no\n\n## Goal\n\nShip.\n", 0, "no"),
            ("missing", "# Plan\n\n## Goal\n\nShip.\n", 1, None),
        ):
            with self.subTest(plan_header=label):
                plan = self.write_and_commit(repo, f"docs/plans/t-{label}/spec.md", header, f"plan {label}")
                rc, out, _ = self.run_state(repo, "check-plan", ".", "--plan", str(plan))
                self.assertEqual(rc, expected_rc)
                if expected_adr is not None:
                    self.assertEqual(out, {"adr": expected_adr})
                else:
                    self.assertIn("stop", out)

        # Plan ADR: yes overrides repo default no; plan ADR: no overrides repo default yes.
        for label, opt_out, plan_adr, expected_adr in (
            ("plan_yes_over_repo_no", True, "yes", "yes"),
            ("plan_no_over_repo_yes", False, "no", "no"),
            ("no_plan_repo_yes", False, None, "yes"),
            ("no_plan_repo_no", True, None, "no"),
        ):
            with self.subTest(prepare=label):
                r = self.new_repo(f"proj-{label}")
                self.set_local_md(f"- ADR default (proj-{label}): no\n" if opt_out else "")
                extra = ["--no-task"]
                if plan_adr is not None:
                    plan = self.write_and_commit(
                        r, "docs/plans/task-1/spec.md", f"# Plan\n\n> ADR: {plan_adr}\n\n## Goal\n\nWork.\n", "plan"
                    )
                    extra = ["--task-dir", str(plan.parent), "--plan", str(plan)]
                tree = self.git(r, "rev-parse", "HEAD^{tree}")
                rc, out, _ = self.run_state(r, "prepare-cleanup", ".", "--reviewed-tree", tree, *extra)
                self.assertEqual(rc, 0, out)
                self.assertEqual(out["action"], "cleanup")
                self.assertEqual(out["adr"], expected_adr)

    def test_done_refused_before_cleanup_for_adr_yes(self):
        repo = self.new_repo("adr-yes-repo")
        plan = self.write_and_commit(
            repo, "docs/plans/task-1/spec.md", "# Plan\n\n> ADR: yes\n\n## Goal\n\nShip.\n", "plan"
        )
        task_dir = plan.parent

        # done before prepare-cleanup is refused.
        rc, out, _ = self.run_state(repo, "done", ".")
        self.assertEqual(rc, 1)
        self.assertIn("stop", out)

        tree = self.git(repo, "rev-parse", "HEAD^{tree}")
        rc, prep, _ = self.run_state(
            repo, "prepare-cleanup", ".", "--reviewed-tree", tree, "--task-dir", str(task_dir), "--plan", str(plan)
        )
        self.assertEqual((rc, prep["adr"]), (0, "yes"))

        # Refused while task folder still exists.
        rc, out, _ = self.run_state(repo, "done", ".")
        self.assertEqual(rc, 1)
        self.assertIn("task folder remains", out["stop"])

        # Delete task folder and commit deletion, but omit ADR: still refused.
        shutil.rmtree(task_dir)
        self.git(repo, "add", "-A", "docs/plans")
        self.git(repo, "commit", "-q", "-m", "remove plan")
        rc, out, _ = self.run_state(repo, "done", ".")
        self.assertEqual(rc, 1)
        self.assertIn("ADR", out["stop"])

        # Uncommitted ADR is still refused.
        adr = repo / "docs/decisions/task-1.md"
        adr.parent.mkdir(parents=True, exist_ok=True)
        adr.write_text("# Task 1\n")
        rc, out, _ = self.run_state(repo, "done", ".", "--adr", str(adr))
        self.assertEqual(rc, 1)
        self.assertIn("commit the ADR", out["stop"])

        # Committed ADR + deleted task folder succeeds and records done.
        self.write_and_commit(repo, "docs/decisions/task-1.md", "# Task 1\n", "add adr")
        rc, out, _ = self.run_state(repo, "done", ".", "--adr", str(adr))
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["action"], "done")
        rc, status_out, _ = self.run_state(repo, "status", ".")
        self.assertEqual((rc, status_out["action"]), (0, "done"))

    def test_done_refused_before_cleanup_for_adr_no(self):
        repo = self.new_repo("adr-no-repo")
        plan = self.write_and_commit(
            repo, "docs/plans/task-2/spec.md", "# Plan\n\n> ADR: no\n\n## Goal\n\nShip.\n", "plan"
        )
        task_dir = plan.parent
        tree = self.git(repo, "rev-parse", "HEAD^{tree}")
        rc, prep, _ = self.run_state(
            repo, "prepare-cleanup", ".", "--reviewed-tree", tree, "--task-dir", str(task_dir), "--plan", str(plan)
        )
        self.assertEqual((rc, prep["adr"]), (0, "no"))

        # Refused while task folder still exists.
        rc, out, _ = self.run_state(repo, "done", ".")
        self.assertEqual(rc, 1)
        self.assertIn("task folder remains", out["stop"])

        # After removing and committing task folder, passing --adr is refused; plain done succeeds.
        shutil.rmtree(task_dir)
        self.git(repo, "add", "-A", "docs/plans")
        self.git(repo, "commit", "-q", "-m", "remove plan")
        rc, out, _ = self.run_state(repo, "done", ".", "--adr", "docs/decisions/x.md")
        self.assertEqual(rc, 1)
        self.assertIn("ADR: no", out["stop"])

        rc, out, _ = self.run_state(repo, "done", ".")
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["action"], "done")

    def prepared_then_cleaned(self, adr, files):
        """A branch that commits `files` beside its plan, with cleanup prepared and the task folder removed."""
        repo = self.new_repo(branch="master")
        self.git(repo, "checkout", "-q", "-b", "feature/close-check")
        plan = self.write_and_commit(
            repo, "docs/plans/task-3/spec.md", f"# Plan\n\n> ADR: {adr}\n\n## Goal\n\nShip.\n", "plan"
        )
        for rel_path, body in files.items():
            self.write_and_commit(repo, rel_path, body)
        tree = self.git(repo, "rev-parse", "HEAD^{tree}")
        rc, prep, _ = self.run_state(
            repo, "prepare-cleanup", ".", "--reviewed-tree", tree, "--task-dir", str(plan.parent)
        )
        self.assertEqual(rc, 0, prep)
        self.git(repo, "rm", "-r", "-q", "docs/plans/task-3")
        self.git(repo, "commit", "-q", "-m", "remove plan")
        return repo

    def test_done_refuses_a_note_that_changed_while_moving_out_of_the_task_folder(self):
        repo = self.prepared_then_cleaned("no", {"docs/plans/task-3/vendor-notes.md": "reviewed\n"})
        self.write_and_commit(repo, "docs/vendor-notes.md", "changed\n")

        rc, out, _ = self.run_state(repo, "done", ".")

        self.assertEqual(rc, 1, out)
        self.assertIn("docs/vendor-notes.md", out["stop"])

    def test_done_refuses_a_second_record_beside_the_reviewed_one(self):
        repo = self.prepared_then_cleaned("yes", {"docs/decisions/task-3.md": "# Reviewed\n"})
        self.write_and_commit(repo, "docs/decisions/other.md", "# Unreviewed\n")

        rc, out, _ = self.run_state(repo, "done", ".", "--adr", "docs/decisions/task-3.md")

        self.assertEqual(rc, 1, out)
        self.assertIn("docs/decisions/other.md", out["stop"])


if __name__ == "__main__":
    unittest.main()
