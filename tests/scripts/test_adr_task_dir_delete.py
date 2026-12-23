import os
import time
import unittest

from adr_flow_test_support import DECISIONS, GOOD_ADR, PLANS, AdrFlowTestCase


class AdrTaskDirDeleteTest(AdrFlowTestCase):
    def test_refuses_a_plan_file_moved_into_the_task_dir_after_the_draft(self):
        task_dir = self.make_task_dir()
        outside = self.write("notes/05-plan-review-r2.md", "moved in\n")
        os.utime(outside, (50, 50))
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)
        time.sleep(0.05)
        moved = self.repo / task_dir / "05-plan-review-r2.md"
        outside.rename(moved)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("05-plan-review-r2.md", result.stdout)
        self.assertTrue(moved.exists())

    def test_refuses_an_ignored_plan_file_written_after_the_committed_draft(self):
        self.write(".gitignore", "05-plan-review-r*.md\n")
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("adr", ".gitignore", DECISIONS)
        review = self.write(f"{task_dir}/05-plan-review-r2.md", "ignored review\n")

        refused = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(refused.returncode, 2, refused.stdout)
        self.assertIn("newer than the draft", refused.stdout)
        self.assertTrue(review.exists())

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--draft-is-current")

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_refuses_an_ignored_plan_file_after_a_rebase_rewrote_the_committed_draft(self):
        self.write(".gitignore", "05-plan-review-r*.md\n")
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("adr", ".gitignore", DECISIONS, at="2020-01-01T00:00:00Z")
        review = self.write(f"{task_dir}/05-plan-review-r2.md", "ignored review\n")
        self.git("branch", "main", "HEAD~2")
        self.git("checkout", "-q", "main")
        self.write("other.txt", "moved main\n")
        self.commit_paths("main moved", "other.txt")
        self.git("checkout", "-q", "feature/yield-view")
        self.git("rebase", "-q", "main")
        self.assertGreater(adr.stat().st_mtime_ns, review.stat().st_mtime_ns)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("newer than the draft", result.stdout)
        self.assertTrue(review.exists())

    def test_refuses_when_a_plan_file_is_newer_than_an_untracked_draft(self):
        task_dir = self.make_task_dir()
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)
        late = self.write(f"{task_dir}/05-plan-review-r2.md", "late\n")
        os.utime(adr, (100, 100))
        os.utime(late, (200, 200))

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("newer than the draft", result.stdout)
        self.assertTrue(late.exists())

    def test_refuses_untracked_plan_file_when_git_hides_untracked_files(self):
        task_dir, adr = self.make_task_dir_and_draft()
        self.commit_paths("adr", DECISIONS)
        self.git("config", "status.showUntrackedFiles", "no")
        review = self.write(f"{task_dir}/05-plan-review-r2.md", "new review\n")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir), "--draft-is-current")

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("task dir has uncommitted changes", result.stdout)
        self.assertTrue(review.exists())

    def test_refuses_hand_written_names_that_only_look_like_plan_files(self):
        for name in (
            "slices.md",
            "04-acceptance-criteria.md",
            "plan-review-shard-.md",
            "review-shard-1.md",
            "backend-plan.md",
            "06-api-plan.md",
            "review-round-shard-a.md",
            "review-round1-shard-.md",
        ):
            with self.subTest(name=name):
                task_dir = self.make_task_dir(f"LED-5-{name.split('.')[0]}")
                self.write(f"{task_dir}/{name}", "mine\n")

                self.assert_refused(task_dir, name)
                self.assertTrue((self.repo / task_dir / name).exists())

    def test_refuses_task_dir_of_a_different_ticket_than_the_draft(self):
        task_dir = self.make_task_dir("LED-9-health-doctor")
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("LED-5", result.stdout)
        self.assertIn("LED-9", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_an_old_committed_draft_as_proof_of_a_new_one(self):
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("old adr", DECISIONS, at="2020-01-01T00:00:00Z")
        task_dir = self.make_task_dir()

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("already committed and unchanged", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_a_draft_committed_in_the_same_second_before_the_task_dir(self):
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("old adr", DECISIONS, at="2030-01-01T00:00:00Z")
        task_dir = self.make_task_dir(commit=False)
        self.commit_paths("plan", PLANS, at="2030-01-01T00:00:00Z")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("already committed and unchanged", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_an_older_draft_after_a_rebase_put_the_task_dir_commit_on_top(self):
        self.git("checkout", "-q", "-b", "other")
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("old adr", DECISIONS, at="2099-01-01T00:00:00Z")
        self.git("checkout", "-q", "feature/yield-view")
        task_dir = self.make_task_dir()
        self.git("rebase", "-q", "other")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("already committed and unchanged", result.stdout)
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_a_committed_draft_when_the_task_dir_has_uncommitted_changes(self):
        task_dir, adr = self.make_task_dir_and_draft()
        self.commit_paths("adr", DECISIONS)
        review = self.write(f"{task_dir}/05-plan-review-r2.md", "new review\n")
        spec = self.write(f"{task_dir}/spec.md", "edited spec\n")

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("uncommitted changes", result.stdout)
        self.assertTrue(review.exists())
        self.assertEqual(spec.read_text(), "edited spec\n")

    def test_finish_close_dates_the_branch_record_against_the_decision_log_only(self):
        task_dir = self.make_task_dir()
        self.git("branch", "master")
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.commit_paths("adr", DECISIONS, at="2030-01-01T00:00:00Z")
        self.write(f"{task_dir}/03-decisions.md", "a later ruling\n")
        self.commit_paths("ruling", PLANS, at="2030-02-01T00:00:00Z")
        command = ("finish-close", str(adr), "--task-dir", self.absolute(task_dir))

        refused = self.run_flow(*command)

        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertIn("03-decisions.md", refused.stdout)
        self.assertTrue((self.repo / task_dir / "03-decisions.md").exists())

        self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR + "- the later ruling\n")
        self.commit_paths("fold", DECISIONS, at="2030-03-01T00:00:00Z")
        self.write(f"{task_dir}/spec.md", "ticked\n")
        self.commit_paths("tick", PLANS, at="2030-04-01T00:00:00Z")

        finished = self.run_flow(*command)

        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertFalse((self.repo / task_dir).exists())

    def assert_refused(self, task_dir_argument, expected_text=None, absolute=True):
        adr = self.repo / DECISIONS / "a.md"
        if not adr.exists():
            self.write(f"{DECISIONS}/a.md", GOOD_ADR)
        argument = task_dir_argument
        if absolute and not os.path.isabs(argument):
            argument = self.absolute(argument)

        result = self.run_flow("finish", str(adr), "--task-dir", argument)

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("REFUSED delete", result.stdout)
        if expected_text:
            self.assertIn(expected_text, result.stdout)
        self.assertTrue(adr.exists())

    def test_refuses_a_relative_or_empty_task_dir(self):
        task_dir = self.make_task_dir()

        for argument, expected in ((task_dir, "is relative"), ("", "--task-dir is empty")):
            with self.subTest(argument=argument):
                self.assert_refused(argument, expected, absolute=False)
                self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_task_dir_of_another_checkout_when_draft_is_elsewhere(self):
        other_repo = self.temp_root / "other"
        other_repo.mkdir()
        self.git("init", "-q", "-b", "main", cwd=other_repo)
        other_task = other_repo / PLANS / "LED-5-yield-view"
        other_task.mkdir(parents=True)
        (other_task / "04-exploration.md").write_text("uncommitted exploration\n")
        adr = self.write(f"{DECISIONS}/a.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", str(other_task), cwd=other_repo)

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("not exactly one slug", result.stdout)
        self.assertTrue((other_task / "04-exploration.md").exists())

    def test_refuses_path_not_directly_under_plans_dir(self):
        self.make_task_dir()
        self.write(f"{DECISIONS}/keep.md", "keep\n")

        paths = (
            DECISIONS,
            f"{PLANS}/LED-5-yield-view/sub",
            PLANS,
            ".",
            "docs",
            f"{PLANS}/../decisions",
            f"{PLANS}/LED-5-yield-view/..",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assert_refused(path, "not exactly one slug")
        self.assertTrue((self.repo / DECISIONS / "keep.md").exists())
        self.assertTrue((self.repo / PLANS / "LED-5-yield-view" / "spec.md").exists())

    def test_refuses_path_outside_repo(self):
        outside = self.temp_root / "outside" / "x"
        outside.mkdir(parents=True)
        (outside / "f.md").write_text("x\n")

        self.assert_refused(str(outside), "not exactly one slug")
        self.assertTrue((outside / "f.md").exists())

    def test_refuses_plans_dir_of_another_repo(self):
        other_repo = self.temp_root / "other"
        (other_repo / PLANS / "LED-9-x").mkdir(parents=True)

        self.assert_refused(str(other_repo / PLANS / "LED-9-x"), "not exactly one slug")
        self.assertTrue((other_repo / PLANS / "LED-9-x").exists())

    def test_refuses_slug_outside_grammar(self):
        for bad_slug in (".hidden", "has space", "a;b", "-lead", "a$b", "a.b"):
            with self.subTest(slug=bad_slug):
                (self.repo / PLANS / bad_slug).mkdir(parents=True, exist_ok=True)

                self.assert_refused(f"{PLANS}/{bad_slug}", "task-dir grammar")
                self.assertTrue((self.repo / PLANS / bad_slug).exists())

    def test_refuses_symlink_task_dir(self):
        victim = self.repo / "victim"
        victim.mkdir()
        (victim / "precious.txt").write_text("x\n")
        (self.repo / PLANS).mkdir(parents=True)
        (self.repo / PLANS / "LED-5-link").symlink_to(victim)

        self.assert_refused(f"{PLANS}/LED-5-link", "symlink")
        self.assertTrue((victim / "precious.txt").exists())
        self.assertTrue((self.repo / PLANS / "LED-5-link").is_symlink())

    def test_refuses_when_plans_dir_is_symlink(self):
        victim = self.repo / "victim"
        (victim / "LED-5-x").mkdir(parents=True)
        (self.repo / "docs").mkdir()
        (self.repo / PLANS).symlink_to(victim)

        self.assert_refused(f"{PLANS}/LED-5-x", "symlink")
        self.assertTrue((victim / "LED-5-x").exists())

    def test_refuses_uncommitted_file_outside_plan_files(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/notes.txt", "scratch\n")

        self.assert_refused(task_dir, "not plan files: " + f"{task_dir}/notes.txt")
        self.assertTrue((self.repo / task_dir / "notes.txt").exists())

    def test_refuses_numbered_user_note(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/07-my-rollout-notes.md", "keep me\n")

        self.assert_refused(task_dir, "07-my-rollout-notes.md")
        self.assertTrue((self.repo / task_dir / "07-my-rollout-notes.md").exists())

    def test_refuses_committed_clean_non_plan_file(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/diagram.png", "v1\n")
        self.commit_paths("diagram", PLANS)

        self.assert_refused(task_dir, "diagram.png")
        self.assertTrue((self.repo / task_dir / "diagram.png").exists())

    def test_refuses_deleted_committed_non_plan_file(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/diagram.png", "v1\n")
        self.commit_paths("diagram", PLANS)
        (self.repo / task_dir / "diagram.png").unlink()

        self.assert_refused(task_dir, "diagram.png")
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_uncommitted_nested_file(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/sub/05-plan-review-r1.md", "nested\n")

        self.assert_refused(task_dir, "not plan files")

    def test_refuses_modified_tracked_non_plan_file(self):
        self.write(f"{PLANS}/LED-5-x/diagram.png", "v1\n")
        self.write(f"{PLANS}/LED-5-x/spec.md", "s\n")
        self.commit_paths("plan", PLANS)
        self.write(f"{PLANS}/LED-5-x/diagram.png", "v2\n")

        self.assert_refused(f"{PLANS}/LED-5-x", "diagram.png")

    def test_refuses_ignored_file(self):
        task_dir = self.make_task_dir()
        self.write(".gitignore", "*.log\n")
        self.commit_paths("ignore", ".gitignore")
        self.write(f"{task_dir}/run.log", "log\n")

        self.assert_refused(task_dir, "run.log")

    def test_refuses_task_dir_that_is_its_own_git_repo(self):
        task_dir = self.make_task_dir(commit=False)
        self.git("init", "-q", cwd=self.repo / task_dir)

        self.assert_refused(task_dir, "belongs to the git repository")
        self.assertTrue((self.repo / task_dir / "spec.md").exists())

    def test_refuses_when_plans_dir_is_its_own_git_repo(self):
        self.write(f"{PLANS}/LED-5-x/spec.md", "s\n")
        self.git("init", "-q", cwd=self.repo / PLANS)
        self.write(f"{PLANS}/LED-5-x/04-exploration.md", "uncommitted\n")

        self.assert_refused(f"{PLANS}/LED-5-x", "belongs to the git repository")
        self.assertTrue((self.repo / PLANS / "LED-5-x" / "04-exploration.md").exists())

    def test_refuses_when_docs_dir_is_its_own_git_repo(self):
        self.write(f"{PLANS}/LED-5-x/spec.md", "s\n")
        self.git("init", "-q", cwd=self.repo / "docs")
        adr = self.write("ADR.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(f"{PLANS}/LED-5-x"))

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("belongs to the git repository", result.stdout)
        self.assertTrue((self.repo / PLANS / "LED-5-x" / "spec.md").exists())

    def test_refuses_skip_worktree_and_assume_unchanged_files_hidden_from_git_status(self):
        task_dir = self.make_task_dir()
        self.git("update-index", "--skip-worktree", f"{task_dir}/spec.md")
        self.write(f"{task_dir}/spec.md", "edits git status cannot see\n")

        self.assert_refused(task_dir, "hidden from git status")
        self.assertEqual((self.repo / task_dir / "spec.md").read_text(), "edits git status cannot see\n")

        self.git("update-index", "--no-skip-worktree", f"{task_dir}/spec.md")
        self.git("checkout", "--", f"{task_dir}/spec.md")
        self.git("update-index", "--assume-unchanged", f"{task_dir}/01-questions.md")

        self.assert_refused(task_dir, "hidden from git status")

    def test_refuses_a_staged_new_file_or_rename_and_names_the_new_path(self):
        task_dir = self.make_task_dir()
        staged = f"STOP: staged entries in the task dir: {task_dir}/04-exploration.md"
        self.write(f"{task_dir}/04-exploration.md", "new\n")
        self.git("add", f"{task_dir}/04-exploration.md")

        self.assert_refused(task_dir, staged)
        self.assertEqual(self.git("diff", "--cached", "--name-only").split(), [f"{task_dir}/04-exploration.md"])
        self.assertTrue((self.repo / task_dir / "04-exploration.md").exists())

        self.git("rm", "-q", "--cached", f"{task_dir}/04-exploration.md")
        (self.repo / task_dir / "04-exploration.md").unlink()
        self.git("mv", f"{task_dir}/02-research.md", f"{task_dir}/04-exploration.md")

        self.assert_refused(task_dir, staged)
        self.assertTrue((self.repo / task_dir / "04-exploration.md").exists())

    def test_an_intent_to_add_rename_is_not_reported_as_a_staged_entry(self):
        task_dir = self.make_task_dir()
        (self.repo / task_dir / "02-research.md").rename(self.repo / task_dir / "04-exploration.md")
        self.git("add", "-N", f"{task_dir}/04-exploration.md")
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)

        result = self.run_flow("finish", str(adr), "--task-dir", self.absolute(task_dir))

        self.assertNotIn("STOP: staged entries", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_refuses_missing_dir(self):
        self.assert_refused(f"{PLANS}/LED-5-gone", "not a directory")

    def test_finish_close_checks_draft_before_deleting_generated_plan_files(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/prior-work.md", "# Prior work\n")
        adr = self.write(f"{DECISIONS}/bad.md", GOOD_ADR.replace("- valid while single-region\n", ""))
        command = ("finish-close", str(adr), "--task-dir", self.absolute(task_dir))

        rejected = self.run_flow(*command)
        self.assertEqual(rejected.returncode, 1, rejected.stdout + rejected.stderr)
        self.assertTrue((self.repo / task_dir / "spec.md").is_file())

        self.write(f"{DECISIONS}/bad.md", GOOD_ADR)
        finished = self.run_flow(*command)
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertFalse((self.repo / task_dir).exists())

    def test_finish_close_keeps_a_named_extra_file_that_has_uncommitted_edits(self):
        task_dir = self.make_task_dir()
        notes = self.write(f"{task_dir}/vendor-notes.md", "committed\n")
        self.commit_paths("notes", PLANS)
        notes.write_text("edited\n")
        adr = self.write(f"{DECISIONS}/LED-5-yield-view.md", GOOD_ADR)
        self.make_draft_newest(adr)

        result = self.run_flow(
            "finish-close", str(adr), "--task-dir", self.absolute(task_dir), "--extra-file", "vendor-notes.md"
        )

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(notes.read_text(), "edited\n")

    def test_finish_close_does_not_accept_the_standalone_no_adr_flag(self):
        task_dir = self.make_task_dir()

        result = self.run_flow("finish-close", "--no-adr", "--task-dir", self.absolute(task_dir))

        self.assertNotEqual(result.returncode, 0)
        self.assertTrue((self.repo / task_dir / "spec.md").is_file())

    def test_finish_no_adr_deletes_valid_task_dir_without_adr_file(self):
        task_dir = self.make_task_dir()

        result = self.run_flow("finish", "--no-adr", "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.repo / task_dir).exists())
        self.assertIn(f"deleted task dir: {task_dir}", result.stdout)

    def test_finish_no_adr_refuses_non_plan_file_and_leaves_task_dir(self):
        task_dir = self.make_task_dir()
        self.write(f"{task_dir}/notes.txt", "keep\n")

        result = self.run_flow("finish", "--no-adr", "--task-dir", self.absolute(task_dir))

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertTrue((self.repo / task_dir / "notes.txt").exists())
        self.assertIn("REFUSED delete:", result.stdout)


if __name__ == "__main__":
    unittest.main()
