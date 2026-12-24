"""Tests for git_preflight.py: read-only pre-flight checks before user-facing git commands."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

PREFLIGHT = toolkit_paths.TOOLS_DIR / "git_preflight.py"
GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


class GitPreflightTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.origin = self.root / "origin.git"
        self.repo = self.root / "repo"
        subprocess.run(["git", "init", "--bare", "-q", str(self.origin)], check=True)
        subprocess.run(["git", "init", "-b", "master", "-q", str(self.repo)], check=True)
        self.git("remote", "add", "origin", str(self.origin))
        (self.repo / "a.txt").write_text("line1\nline2\n")
        self.git("add", "a.txt")
        self.git(*GIT_ID, "commit", "-q", "-m", "init")
        self.git("push", "-q", "-u", "origin", "master")

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", "-C", str(cwd or self.repo), *args],
            capture_output=True,
            text=True,
            check=True,
        )

    def run_preflight(self, *args):
        return subprocess.run(
            [sys.executable, str(PREFLIGHT), "--repo", str(self.repo), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_patch_check_passes_valid_and_rejects_corrupt_patch(self):
        good = self.root / "good.patch"
        good.write_text("--- a/a.txt\n+++ b/a.txt\n@@ -1,2 +1,2 @@\n-line1\n+LINE1\n line2\n")
        bad = self.root / "bad.patch"
        bad.write_text("--- a/a.txt\n+++ b/a.txt\n@@ -1,99 +1,2 @@\n-nope\n+yes\n")

        ok = self.run_preflight("--patch", str(good))
        fail = self.run_preflight("--patch", str(bad))

        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(fail.returncode, 1)
        self.assertIn("git apply --check failed", fail.stderr)

    def test_missing_repo_fails_every_check_without_a_traceback(self):
        patch = self.root / "any.patch"
        patch.write_text("")
        self.repo = self.root / "missing"

        done = self.run_preflight("--patch", str(patch), "--commit", "--push", "--no-direct-trunk")

        self.assertEqual(done.returncode, 1)
        self.assertIn("PREFLIGHT FAIL: ", done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def test_no_direct_trunk_rejects_master_and_allows_feature_branch(self):
        on_master = self.run_preflight("--no-direct-trunk")
        self.git("checkout", "-q", "-b", "feat/demo")
        on_branch = self.run_preflight("--no-direct-trunk")

        self.assertEqual(on_master.returncode, 1)
        self.assertIn("directly on 'master'", on_master.stderr)
        self.assertEqual(on_branch.returncode, 0, on_branch.stderr)

    def test_push_conflict_dry_run_catches_remote_conflict_without_mutating_tree(self):
        other = self.root / "other"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(other)], check=True)
        (other / "a.txt").write_text("remote-change\nline2\n")
        self.git(*GIT_ID, "commit", "-q", "-am", "remote", cwd=other)
        self.git("push", "-q", "origin", "master", cwd=other)

        (self.repo / "a.txt").write_text("local-change\nline2\n")
        self.git(*GIT_ID, "commit", "-q", "-am", "local")

        done = self.run_preflight("--push")

        self.assertEqual(done.returncode, 1)
        self.assertIn("would conflict in: a.txt", done.stderr)
        self.assertEqual((self.repo / "a.txt").read_text(), "local-change\nline2\n")

    def test_commit_check_catches_githooks_change_file_check_failure(self):
        hooks = self.repo / ".githooks"
        hooks.mkdir()
        hook = hooks / "change-file-check"
        hook.write_text("#!/bin/sh\necho 'missing change note' >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        (self.repo / "a.txt").write_text("changed\n")

        done = self.run_preflight("--commit")

        self.assertEqual(done.returncode, 1)
        self.assertIn("missing change note", done.stderr)

    def test_push_refuses_feature_branch_when_remote_has_no_trunk_and_allows_initialized_remote(self):
        empty_origin = self.root / "empty-origin.git"
        fresh = self.root / "fresh"
        subprocess.run(["git", "init", "--bare", "-q", str(empty_origin)], check=True)
        subprocess.run(["git", "init", "-b", "main", "-q", str(fresh)], check=True)
        self.git("remote", "add", "origin", str(empty_origin), cwd=fresh)
        (fresh / "a.txt").write_text("hi\n")
        self.git("add", "a.txt", cwd=fresh)
        self.git(*GIT_ID, "commit", "-q", "-m", "init", cwd=fresh)
        self.git("checkout", "-q", "-b", "feat/first", cwd=fresh)

        refused = subprocess.run(
            [sys.executable, str(PREFLIGHT), "--repo", str(fresh), "--push", "--no-direct-trunk"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(refused.returncode, 1)
        self.assertIn("no trunk branch", refused.stderr)

        trunk_ok = subprocess.run(
            [sys.executable, str(PREFLIGHT), "--repo", str(fresh), "--push", "--branch", "main"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(trunk_ok.returncode, 0, trunk_ok.stderr)

        self.git("push", "-q", "origin", "main", cwd=fresh)
        feature_ok = subprocess.run(
            [sys.executable, str(PREFLIGHT), "--repo", str(fresh), "--push", "--no-direct-trunk"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(feature_ok.returncode, 0, feature_ok.stderr)


if __name__ == "__main__":
    unittest.main()
