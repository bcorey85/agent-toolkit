"""Checks for lib/review_credit.py: merge-base code-path review credit across merges and doc commits."""

import importlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

SCRIPT = pathlib.Path(os.environ.get("REVIEW_CREDIT_SCRIPT") or toolkit_paths.LIB_DIR / "review_credit.py")
sys.path.insert(0, str(SCRIPT.parent))
import review_credit  # noqa: E402


class ReviewCreditCli(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.state_dir = pathlib.Path(self.directory) / "state"
        self.state_dir.mkdir()
        self.remote = pathlib.Path(self.directory) / "remote.git"
        self.repo = pathlib.Path(self.directory) / "repo"
        self.env = {
            **os.environ,
            "HOME": str(pathlib.Path(self.directory) / "home"),
            "REVIEW_GATE_DIR": str(self.state_dir),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        }
        pathlib.Path(self.env["HOME"]).mkdir()

        self.run_git(self.directory, "init", "--bare", "-q", str(self.remote))
        self.run_git(self.directory, "clone", "-q", str(self.remote), str(self.repo))
        self.run_git(self.repo, "checkout", "-q", "-b", "master")
        self.write_file("app.py", "base\n")
        self.write_file("other.py", "other-base\n")
        self.run_git(self.repo, "add", ".")
        self.run_git(self.repo, "commit", "-q", "-m", "base")
        self.run_git(self.repo, "push", "-q", "-u", "origin", "master")
        self.run_git(self.repo, "remote", "set-head", "origin", "master")

        self.run_git(self.repo, "checkout", "-q", "-b", "feature/work")
        self.write_file("app.py", "feature\n")
        self.run_git(self.repo, "add", "app.py")
        self.run_git(self.repo, "commit", "-q", "-m", "feature change")

    def run_git(self, cwd, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=cwd,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        )

    def write_file(self, rel_path, content):
        target = self.repo / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def run_cli(self, *args):
        finished = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        return finished.returncode, json.loads(finished.stdout)

    def seed_credit(self, *, base=None, target="HEAD", by="review"):
        with mock.patch.dict(os.environ, self.env):
            row = review_credit.write_credit(self.repo, base_ref=base, target=target, by=by, by_label=True)
        self.assertIsNotNone(row)
        return row

    def advance_origin_master(self, rel_path="other.py", content="other-updated\n"):
        other = pathlib.Path(self.directory) / "other-clone"
        self.run_git(self.directory, "clone", "-q", str(self.remote), str(other))
        self.run_git(other, "checkout", "-q", "master")
        (other / rel_path).write_text(content, encoding="utf-8")
        self.run_git(other, "add", rel_path)
        self.run_git(other, "commit", "-q", "-m", "upstream master change")
        self.run_git(other, "push", "-q", "origin", "master")
        self.run_git(self.repo, "fetch", "-q", "origin")

    def test_direct_record_cannot_grant_review_credit(self):
        attempt = subprocess.run(
            [sys.executable, str(SCRIPT), "record", str(self.repo)], env=self.env, capture_output=True, text=True
        )

        self.assertEqual(attempt.returncode, 2)
        _, checked = self.run_cli("check", str(self.repo), "--worktree")
        self.assertEqual(checked["status"], "no-record")

    def test_committing_reviewed_new_file_keeps_credit_with_mnemonic_prefixes(self):
        self.run_git(self.repo, "config", "diff.mnemonicPrefix", "true")
        self.write_file("new.py", "reviewed\n")
        self.seed_credit(target=None)
        self.run_git(self.repo, "add", "new.py")
        self.run_git(self.repo, "commit", "-q", "-m", "add reviewed file")

        _, checked = self.run_cli("check", str(self.repo))
        self.assertEqual(checked["status"], "matched")

    def test_clean_merge_of_base_keeps_credit(self):
        self.seed_credit(by="agy")

        self.advance_origin_master()
        self.run_git(self.repo, "merge", "-q", "--no-edit", "origin/master")

        code, chk = self.run_cli("check", str(self.repo))
        self.assertEqual(code, 0)
        self.assertEqual(chk["status"], "matched")

    def last_reviewed(self):
        with mock.patch.dict(os.environ, self.env):
            return review_credit.last_reviewed_commit(self.repo)

    def head_sha(self):
        return self.run_git(self.repo, "rev-parse", "HEAD").stdout.strip()

    def test_last_reviewed_commit_is_none_with_no_credit_row(self):
        self.assertIsNone(self.last_reviewed())

    def test_last_reviewed_commit_is_the_newest_commit_a_credit_matches(self):
        self.seed_credit()
        first = self.head_sha()
        self.write_file("app.py", "feature-two\n")
        self.run_git(self.repo, "commit", "-q", "-am", "second")
        self.seed_credit()
        second = self.head_sha()
        self.write_file("other.py", "other-two\n")
        self.run_git(self.repo, "commit", "-q", "-am", "unreviewed")

        found = self.last_reviewed()

        self.assertEqual(found, second)
        self.assertNotEqual(found, first)

    def test_last_reviewed_commit_is_none_when_no_commit_matches_a_credit(self):
        self.seed_credit()
        self.write_file("app.py", "feature-edited-after-review\n")
        self.run_git(self.repo, "commit", "-q", "--amend", "-a", "-m", "feature change, edited")

        self.assertIsNone(self.last_reviewed())

    def test_hand_edit_inside_merge_commit_voids_credit(self):
        self.seed_credit()

        self.advance_origin_master()
        self.run_git(self.repo, "merge", "-q", "--no-commit", "origin/master")
        self.write_file("app.py", "feature-plus-sneaky-edit\n")
        self.run_git(self.repo, "add", "app.py")
        self.run_git(self.repo, "commit", "-q", "-m", "merge with edit")

        code, chk = self.run_cli("check", str(self.repo))
        self.assertEqual(code, 1)
        self.assertEqual(chk["status"], "changed")

    def test_post_review_change_note_keeps_credit(self):
        self.seed_credit()

        self.write_file("docs/changes/notes/2026-12-06-note.md", "# change note\n")
        self.run_git(self.repo, "add", "docs/changes/notes/2026-12-06-note.md")
        self.run_git(self.repo, "commit", "-q", "-m", "add change note")

        code, chk = self.run_cli("check", str(self.repo))
        self.assertEqual(code, 0)
        self.assertEqual(chk["status"], "matched")

    def test_a_work_tree_check_after_a_committed_credit_reports_matched(self):
        self.seed_credit()

        code, chk = self.run_cli("check", str(self.repo), "--worktree")
        self.assertEqual(code, 0)
        self.assertEqual(chk["status"], "matched")

    def test_a_narrow_credit_matches_after_its_folded_commit_is_pruned(self):
        first = self.run_git(self.repo, "rev-parse", "HEAD").stdout.strip()
        self.write_file("app.py", "second\n")
        self.run_git(self.repo, "commit", "-q", "-am", "second")
        second_tree = self.run_git(self.repo, "rev-parse", "HEAD^{tree}").stdout.strip()
        self.write_file("other.py", "third\n")
        self.run_git(self.repo, "commit", "-q", "-am", "third")
        folded = self.run_git(self.repo, "commit-tree", second_tree, "-p", first, "-m", "folded").stdout.strip()

        rec = self.seed_credit(base=folded)
        self.assertEqual(rec["base_ref"], first)

        self.run_git(self.repo, "reflog", "expire", "--expire=now", "--all")
        self.run_git(self.repo, "gc", "-q", "--prune=now")
        pruned = subprocess.run(
            ["git", "cat-file", "-e", folded], cwd=self.repo, env=self.env, check=False, capture_output=True
        )
        self.assertNotEqual(pruned.returncode, 0)

        code, chk = self.run_cli("check", str(self.repo))
        self.assertEqual(code, 0)
        self.assertEqual(chk["status"], "matched")

    def test_a_row_whose_stored_merge_base_is_off_head_history_is_skipped(self):
        self.seed_credit()

        master_tree = self.run_git(self.repo, "rev-parse", "master^{tree}").stdout.strip()
        side = self.run_git(self.repo, "commit-tree", master_tree, "-p", "master", "-m", "side").stdout.strip()
        self.run_git(self.repo, "branch", "side", side)
        store_path = self.state_dir / "credits.json"
        store = json.loads(store_path.read_text(encoding="utf-8"))
        for rows in store.values():
            for row in rows:
                row["merge_base"] = side
        store_path.write_text(json.dumps(store), encoding="utf-8")

        code, chk = self.run_cli("check", str(self.repo))
        self.assertEqual(code, 1)
        self.assertEqual(chk["status"], "changed")

    def test_split_commits_of_reviewed_worktree_keeps_credit(self):
        self.write_file("a.py", "part-a\n")
        self.write_file("b.py", "part-b\n")
        self.seed_credit(target=None)

        self.run_git(self.repo, "add", "a.py")
        self.run_git(self.repo, "commit", "-q", "-m", "part a")
        self.run_git(self.repo, "add", "b.py")
        self.run_git(self.repo, "commit", "-q", "-m", "part b")

        code, chk = self.run_cli("check", str(self.repo))
        self.assertEqual(code, 0)
        self.assertEqual(chk["status"], "matched")


class WholeBranchBaseRefTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        home = pathlib.Path(self.directory) / "home"
        home.mkdir()
        self.repo = pathlib.Path(self.directory) / "repo"
        self.repo.mkdir()
        self.env = {**os.environ, "HOME": str(home), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        patched = mock.patch.dict(os.environ, self.env)
        patched.start()
        self.addCleanup(patched.stop)
        self.git("init", "-q")
        self.write("a.txt", "a\n")
        self.write("b.txt", "b\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.git("branch", "-M", "master")
        self.git("checkout", "-q", "-b", "feature")
        self.write("a.txt", "one\n")
        self.git("commit", "-q", "-am", "first")
        self.write("a.txt", "two\n")
        self.git("commit", "-q", "-am", "second")

    def git(self, *args):
        finished = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        )
        return finished.stdout.strip()

    def write(self, name, content):
        (self.repo / name).write_text(content)

    def test_a_base_at_the_branch_start_gives_the_default_ref(self):
        found = review_credit.whole_branch_base_ref(self.repo, "HEAD~2")
        self.assertEqual(found, "master")

    def test_a_base_after_the_branch_start_gives_itself(self):
        found = review_credit.whole_branch_base_ref(self.repo, "HEAD~1")
        self.assertEqual(found, "HEAD~1")

    def test_no_base_gives_the_default_ref(self):
        found = review_credit.whole_branch_base_ref(self.repo, None)
        self.assertEqual(found, "master")

    def test_a_narrow_base_folded_with_a_later_master_merge_gives_itself(self):
        self.git("checkout", "-q", "master")
        self.write("m.txt", "master\n")
        self.git("add", "m.txt")
        self.git("commit", "-q", "-m", "master moves")
        self.git("checkout", "-q", "feature")
        self.git("merge", "-q", "--no-edit", "master")
        narrow_tree = self.git("rev-parse", "HEAD~1^{tree}")
        folded = self.git("commit-tree", narrow_tree, "-p", "HEAD~2", "-p", "master", "-m", "folded")

        found = review_credit.whole_branch_base_ref(self.repo, folded)

        self.assertEqual(found, folded)


class StandaloneBaseTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.repo = pathlib.Path(self.directory) / "repo"
        self.repo.mkdir()
        environment = {
            **os.environ,
            "HOME": str(pathlib.Path(self.directory) / "home"),
            "REVIEW_GATE_DIR": str(pathlib.Path(self.directory) / "state"),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        }
        patcher = mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        sys.path.insert(0, str(toolkit_paths.TOOLS_DIR))
        self.merge_gate = importlib.import_module("merge_gate")
        self.first = self.commit_file("app.py", "a + b\n", "init")
        self.git("update-ref", "refs/remotes/origin/master", "HEAD")

    def git(self, *args):
        finished = subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True, text=True)
        return finished.stdout.strip()

    def write(self, name, content):
        (self.repo / name).write_text(content)

    def commit_file(self, name, content, message):
        self.write(name, content)
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def base(self):
        found, _reason = review_credit.standalone_base(self.repo)
        return found

    def changed_since(self, commit):
        return self.git("diff", "--name-only", commit).splitlines()

    def review_work_tree(self):
        """Credit the work tree as a standalone review of it would."""
        self.assertIsNotNone(review_credit.write_credit(self.repo, base_ref=self.base(), target=None))

    def review_then_commit(self, name, content, message):
        self.write(name, content)
        self.review_work_tree()
        return self.commit_file(name, content, message)

    def test_a_commit_holding_more_than_the_reviewed_tree_gives_the_branch_merge_base(self):
        self.write("app.py", "a - b\n")
        self.review_work_tree()
        self.commit_file("second.py", "VALUE = 2\n", "second")

        self.assertEqual(self.base(), self.first)

    def test_a_branch_with_no_credit_covers_its_commits_and_the_uncommitted_work(self):
        self.commit_file("second.py", "VALUE = 2\n", "second")
        self.write("app.py", "a - b\n")

        base = self.base()

        self.assertEqual(base, self.first)
        self.assertEqual(self.changed_since(base), ["app.py", "second.py"])

    def test_after_a_conflicted_merge_of_master_the_base_is_the_branch_merge_base(self):
        self.git("checkout", "-q", "-b", "feature")
        self.commit_file("app.py", "a * b\n", "feature change")
        self.assertIsNotNone(review_credit.write_credit(self.repo, target="HEAD"))
        self.git("checkout", "-q", "-b", "upstream", self.first)
        self.commit_file("app.py", "a - b\n", "master change")
        self.git("update-ref", "refs/remotes/origin/master", "HEAD")
        self.git("checkout", "-q", "feature")
        merged = subprocess.run(
            ["git", "merge", "-q", "--no-edit", "origin/master"], cwd=self.repo, capture_output=True
        )
        self.assertNotEqual(merged.returncode, 0)
        self.commit_file("app.py", "a % b\n", "resolve the conflict")
        merge_base = self.git("merge-base", "origin/master", "HEAD")
        self.assertEqual(review_credit.check_credit(self.repo).status, review_credit.CREDIT_CHANGED)

        found, reason = review_credit.standalone_base(self.repo)

        self.assertIn("cannot be folded", reason)
        # The fold writes a new commit on each call, so its sha varies with the commit time: compare what is measured.
        expected = review_credit.merge_free_base.merge_free_base(self.repo, merge_base)
        self.assertEqual(self.git("rev-parse", f"{found}^{{tree}}"), self.git("rev-parse", f"{expected}^{{tree}}"))
        self.assertEqual(self.changed_since(found), self.changed_since(expected))

    def test_a_clean_merge_of_master_leaves_the_merged_and_reviewed_files_out(self):
        self.git("checkout", "-q", "-b", "feature")
        self.review_then_commit("app.py", "a - b\n", "reviewed")
        self.git("checkout", "-q", "-b", "upstream", self.first)
        self.commit_file("master_only.py", "VALUE = 9\n", "master change")
        self.git("update-ref", "refs/remotes/origin/master", "HEAD")
        self.git("checkout", "-q", "feature")
        self.git("merge", "-q", "--no-edit", "origin/master")
        self.commit_file("after.py", "VALUE = 4\n", "after the merge")

        self.assertEqual(self.changed_since(self.base()), ["after.py"])

    def test_after_a_credited_review_only_the_commits_since_the_reviewed_commit_are_covered(self):
        reviewed = self.review_then_commit("app.py", "a - b\n", "reviewed")
        head = self.commit_file("second.py", "VALUE = 2\n", "second")

        base = self.base()

        self.assertEqual(base, reviewed)
        self.assertEqual(self.changed_since(base), ["second.py"])
        self.review_work_tree()
        credit = self.merge_gate.read_branch_credit(self.repo)
        checked = self.merge_gate.check_verify_branch(credit, head, str(self.repo), "origin/master", head)
        self.assertEqual(len(checked.details), 1)
        self.assertIn("does not contain", checked.details[0])
        self.assertEqual(review_credit.check_credit(self.repo).status, review_credit.CREDIT_MATCHED)

    def test_two_credited_reviews_measure_from_the_newest_reviewed_commit(self):
        self.review_then_commit("app.py", "a - b\n", "first")
        second = self.review_then_commit("second.py", "VALUE = 2\n", "second")
        self.commit_file("third.py", "VALUE = 3\n", "third")

        base = self.base()

        self.assertEqual(base, second)
        self.assertEqual(self.changed_since(base), ["third.py"])

    def test_committed_work_records_credit_measured_from_the_branch_merge_base(self):
        self.commit_file("second.py", "VALUE = 2\n", "second")

        self.review_work_tree()

        rows = review_credit.credit_rows(self.repo)
        self.assertEqual([row["merge_base"] for row in rows], [self.first])


if __name__ == "__main__":
    unittest.main()
