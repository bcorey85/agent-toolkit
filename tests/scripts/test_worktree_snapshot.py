"""Tests for worktree_snapshot.py: a git work tree's dirty files, a file's hash, and the whole tree as one object."""

import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import worktree_snapshot


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class WorktreeSnapshotTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "T")
        (self.repo / "generated.ts").write_text("generated v1\n")
        (self.repo / "app.py").write_text("app v1\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "files")

    def test_a_file_that_cannot_be_read_hashes_to_a_stable_sentinel(self):
        (self.repo / "secret.txt").write_text("hidden\n")
        real_open = pathlib.Path.open

        def refuse(path, *args, **kwargs):
            if path.name == "secret.txt":
                raise PermissionError("denied")
            return real_open(path, *args, **kwargs)

        with mock.patch.object(pathlib.Path, "open", refuse):
            found = worktree_snapshot.file_hash(self.repo, "secret.txt")

        self.assertEqual(worktree_snapshot.UNREADABLE, found)

    def test_an_untracked_file_in_a_new_folder_is_named_by_its_own_path(self):
        (self.repo / "dist").mkdir()
        (self.repo / "dist" / "bundle.js").write_text("built\n")

        codes = worktree_snapshot.status_codes(self.repo)

        self.assertEqual({"dist/bundle.js": worktree_snapshot.UNTRACKED}, codes)

    def test_work_tree_tree_raises_outside_a_git_work_tree(self):
        with (
            tempfile.TemporaryDirectory() as bare_folder,
            self.assertRaises(worktree_snapshot.WorkTreeTreeError),
        ):
            worktree_snapshot.work_tree_tree(bare_folder)

    def test_work_tree_tree_names_the_git_call_that_failed(self):
        (self.repo / ".git" / "index").write_bytes(b"not an index")

        with self.assertRaises(worktree_snapshot.WorkTreeTreeError) as raised:
            worktree_snapshot.work_tree_tree(self.repo)

        self.assertIn("git add -A", str(raised.exception))

    def test_work_tree_tree_works_in_a_repo_with_no_index_file_yet(self):
        with tempfile.TemporaryDirectory() as fresh_folder:
            fresh = pathlib.Path(fresh_folder)
            git(fresh, "init", "-q", "-b", "main")
            (fresh / "a.txt").write_text("a\n")

            tree = worktree_snapshot.work_tree_tree(fresh)

            self.assertEqual(["a.txt"], git(fresh, "ls-tree", "-r", "--name-only", tree).splitlines())

    def test_work_tree_tree_leaves_out_a_tracked_file_deleted_in_the_work_tree(self):
        (self.repo / "app.py").unlink()

        tree = worktree_snapshot.work_tree_tree(self.repo)

        listed = git(self.repo, "ls-tree", "-r", "--name-only", tree).splitlines()
        self.assertNotIn("app.py", listed)
        self.assertIn("generated.ts", listed)

    def test_work_tree_tree_holds_an_untracked_file_and_leaves_the_real_index_bytes_alone(self):
        (self.repo / "app.py").write_text("app staged\n")
        git(self.repo, "add", "app.py")
        (self.repo / "fresh.py").write_text("fresh\n")
        (self.repo / ".gitignore").write_text("skipped.log\n")
        (self.repo / "skipped.log").write_text("noise\n")
        index_file = self.repo / ".git" / "index"
        index_before = index_file.read_bytes()

        tree = worktree_snapshot.work_tree_tree(self.repo)

        self.assertEqual(index_before, index_file.read_bytes())
        listed = git(self.repo, "ls-tree", "-r", "--name-only", tree).splitlines()
        self.assertIn("fresh.py", listed)
        self.assertNotIn("skipped.log", listed)

    def test_a_rename_is_one_moved_path_whatever_the_status_renames_setting(self):
        (self.repo / "big.py").write_text("".join(f"line {number}\n" for number in range(50)))
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "big")
        git(self.repo, "config", "status.renames", "false")
        git(self.repo, "mv", "big.py", "moved.py")

        codes = worktree_snapshot.status_codes(self.repo)

        self.assertEqual(["moved.py"], list(codes))

    def test_a_rename_in_the_worktree_column_is_one_moved_path_with_its_old_path_skipped(self):
        (self.repo / "big.py").write_text("".join(f"line {number}\n" for number in range(50)))
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "big")
        (self.repo / "moved.py").write_text((self.repo / "big.py").read_text())
        git(self.repo, "add", "-N", "moved.py")
        (self.repo / "big.py").unlink()
        status = subprocess.run(
            ["git", "status", "--porcelain", "--find-renames"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertEqual(" R big.py -> moved.py\n", status)

        codes = worktree_snapshot.status_codes(self.repo)

        self.assertEqual(["moved.py"], list(codes))


if __name__ == "__main__":
    unittest.main()
