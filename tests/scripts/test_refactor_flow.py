"""Tests for refactor_flow.py branch-prep core flows and state walk."""

import os
import subprocess
import unittest

from refactor_flow_test_support import (
    GIT_ENV,
    LOG_REVIEW_FINDING,
    SCRIPT,
    RefactorFlowCase,
    load_script_module,
)


class RefactorFlowTest(RefactorFlowCase):
    # ------------------------------------------------------------ branch-prep
    def test_branch_prep_lists_files_sweep_and_prompt(self):
        self.branch_with({"a.py": "x = 1\n# TODO fix\n# if x:\nprint('hi')\n", "b.py": "y = 2\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- a.py", done.stdout)
        self.assertIn("- b.py", done.stdout)
        self.assertIn("a.py:2 [marker] # TODO fix", done.stdout)
        self.assertIn("a.py:3 [commented-out code]", done.stdout)
        self.assertIn("a.py:4 [marker] print('hi')", done.stdout)
        merge_base = self.git("merge-base", "main", "HEAD").strip()
        self.assertIn(f"`git diff {merge_base}`", done.stdout)
        self.assertIn("cross-phase smells", done.stdout)
        self.assertEqual(self.last_line(done)[:5], "NEXT:")

    def test_branch_prep_hands_the_plan_structure_and_deviations_to_the_smell_reviewer(self):
        # The shape of real /code plans: Changes Required entries with **File**: lines, and a Plan Deviations
        # section that records a re-export the plan kept on purpose.
        plan = (
            "# Plan\n\n## Phase Status\n\n- [x] Phase 1: package\n\n## Phase 1: package\n\n"
            "### Changes Required:\n\n#### 1. Re-exports\n\n**File**: `pkg/__init__.py`\n\n"
            "Re-export `parse` and `render` from the package root.\n\n"
            "## Plan Deviations\n\n- 2026-10-30, Phase 1: keep the `render` re-export though one caller "
            "uses it. Owner: the user.\n"
        )
        self.branch_with({"pkg/__init__.py": "from .core import parse, render\n", "docs/plans/T-1-pkg/spec.md": plan})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        prompt = done.stdout.split("## smell-reviewer dispatch prompt", 1)[1].split("\nNEXT:", 1)[0]
        self.assertIn("## Plan-required structure (`docs/plans/T-1-pkg/spec.md`)", prompt)
        self.assertIn("- pkg/__init__.py", prompt)
        self.assertIn("keep the `render` re-export though one caller uses it", prompt)
        self.assertIn("`### Ask` with the `[plan-structure]` tag, never under `### Fix`", prompt)

    def test_branch_prep_without_a_plan_on_the_branch_prints_no_plan_section(self):
        self.branch_with({"a.py": "x = 1\n"})
        done = self.flow("branch-prep")
        self.assertNotIn("Plan-required structure", done.stdout)
        self.assertNotIn("[plan-structure]` tag", done.stdout)

    def test_branch_prep_says_plan_structure_not_read_when_plans_dir_is_git_ignored(self):
        self.branch_with({".gitignore": "docs/plans/\n", "a.py": "x = 1\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Plan structure was not read", done.stdout)

    def test_branch_prep_reads_git_ignored_branch_plan_when_resolvable(self):
        self.branch_with({".gitignore": "/docs/plans/\n", "a.py": "x = 1\n"})
        plan = self.repo / "docs" / "plans" / "feature" / "plan.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\n\n## Phase 1\n- `a.py`\n")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("## Plan-required structure (`docs/plans/feature/plan.md`)", done.stdout)
        self.assertIn("- a.py", done.stdout)

    def test_branch_prep_next_names_test_audit_and_the_nothing_found_case(self):
        self.branch_with({"a.py": "x = 1\n"})
        done = self.flow("branch-prep")
        next_text = self.last_line(done)
        self.assertIn("test audit", next_text)
        self.assertIn("Nothing found", next_text)
        self.assertNotIn("--input", next_text)

    def test_every_prep_run_row_is_accepted_by_the_writer(self):
        self.branch_with({"mod/a.py": "x = 1\n"})
        env = {
            **os.environ,
            **GIT_ENV,
            "HOME": str(self.home),
            "CLAUDE_TOOLKIT_TELEMETRY": "1",
            "REVIEW_ESCAPES_FILE": str(self.escapes),
            **self.row_env,
        }
        cases = (
            (("branch-prep",), "branch-exit", "smell-reviewer"),
            (("audit-prep", "mod", "--jscpd-timeout", "1"), "standalone", "smell-reviewer"),
            (("simplify-prep", "mod"), "standalone", "complexity-reviewer"),
        )
        for verb, scope, gate in cases:
            with self.subTest(verb=verb[0]):
                row = self.run_row(self.flow(*verb))
                self.assertTrue(row.startswith("Run row: ~/.claude/skills/review/log-review-finding "), row)
                row_pairs = row.split()[3:]
                self.assertIn(f"scope={scope}", row_pairs)
                self.assertIn(f"gate={gate}", row_pairs)
                command = [
                    "bash",
                    str(LOG_REVIEW_FINDING),
                    "--check",
                    *row_pairs,
                    "lane=code",
                    "n_findings=0",
                    "result=PASS",
                ]
                checked = subprocess.run(command, cwd=self.repo, env=env, capture_output=True, text=True)
                self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_the_log_and_handoff_verbs_are_gone(self):
        for verb in ("log", "handoff"):
            with self.subTest(verb=verb):
                done = self.flow(verb, "--input", "x.json")
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn("invalid choice", done.stderr)

    def test_branch_prep_lists_the_changed_files_once_inside_the_prompt(self):
        self.branch_with({"a.py": "x = 1\n", "b.py": "y = 2\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.stdout.count("- a.py"), 1)
        self.assertIn("Changed files (2);", done.stdout)
        prompt = done.stdout.split("dispatch prompt", 1)[1]
        self.assertIn("- a.py", prompt)
        self.assertIn("- b.py", prompt)

    def pushed_feature_branch(self, files):
        origin = self.temp_root / "origin.git"
        self.git("init", "-q", "--bare", "-b", "main", str(origin), cwd=self.temp_root)
        self.git("remote", "add", "origin", str(origin))
        self.git("push", "-q", "-u", "origin", "main")
        self.git("remote", "set-head", "origin", "main")
        self.branch_with(files)
        self.git("push", "-q", "-u", "origin", "feature")

    def test_branch_prep_pushed_feature_branch_uses_the_default_branch_not_its_own_remote_copy(self):
        self.pushed_feature_branch({"a.py": "x = 1\n", "b.py": "y = 2\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("base `origin/main`", done.stdout)
        self.assertNotIn("diff is empty", done.stdout)
        self.assertIn("- a.py", done.stdout)
        self.assertIn("- b.py", done.stdout)
        named = self.flow("branch-prep", "--head", "feature")
        self.assertIn("base `origin/main`", named.stdout)
        self.assertIn("- b.py", named.stdout)

    def test_branch_prep_run_row_counts_the_whole_pushed_branch(self):
        self.pushed_feature_branch({"a.py": "x = 1\ny = 2\n"})
        done = self.flow("branch-prep")
        self.assertEqual(self.diff_loc(done), "2")

    def test_branch_prep_run_row_counts_added_and_deleted_lines_of_the_named_head(self):
        self.write("a.py", "a = 1\nb = 2\nc = 3\n")
        self.commit_all("base")
        self.branch_with({"a.py": "a = 1\nd = 4\n"})
        self.git("checkout", "-q", "main")
        done = self.flow("branch-prep", "--head", "feature")
        self.assertEqual(self.diff_loc(done), "3")

    def test_refactor_flow_is_at_most_1000_lines(self):
        self.assertLessEqual(len(SCRIPT.read_text().splitlines()), 1000)

    def test_branch_prep_with_no_base_passes_the_helper_stop_line_through(self):
        self.git("branch", "-m", "main", "work")
        self.git("checkout", "-q", "-b", "other")
        self.write("a.py", "x = 1\n")
        self.commit_all("work")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP: no base found for other", done.stdout)
        self.assertEqual(self.last_line(done)[:5], "STOP:")

    def track_origin(self):
        origin = self.temp_root / "own-origin.git"
        self.git("init", "-q", "--bare", "-b", "main", str(origin), cwd=self.temp_root)
        self.git("remote", "add", "origin", str(origin))
        self.git("push", "-q", "-u", "origin", "main")

    def test_branch_prep_on_a_tracking_default_branch_lists_the_unpushed_commits(self):
        self.track_origin()
        in_sync = self.flow("branch-prep")
        self.assertEqual(in_sync.returncode, 0, in_sync.stderr)
        self.assertIn("diff is empty", in_sync.stdout)
        self.assertEqual(self.last_line(in_sync)[:5], "STOP:")

        self.write("a.py", "x = 1\n")
        self.commit_all("unpushed")
        ahead = self.flow("branch-prep")
        self.assertIn("base `origin/main` from own-upstream", ahead.stdout)
        self.assertIn("- a.py", ahead.stdout)
        self.assertEqual(self.last_line(ahead)[:5], "NEXT:")

    def test_audit_prep_run_row_matches_the_target_literally_not_as_a_glob(self):
        self.write("mod/[ab].py", "a\nb\nc\n")
        self.write("mod/a.py", "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n")
        self.git("add", "-A")
        done = self.flow("audit-prep", "mod/[ab].py", "--jscpd-timeout", "1")
        self.assertEqual(self.diff_loc(done), "3")

    def test_simplify_prep_run_row_counts_the_lines_of_untracked_files(self):
        self.write("mod/b.py", "y = 1\nz = 2\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(self.diff_loc(done), "2")

    def test_audit_prep_run_row_ignores_diff_relative_config(self):
        config = self.temp_root / "gitconfig"
        config.write_text("[diff]\n\trelative = true\n")
        self.write("pkg/mod/a.py", "a\nb\nc\nd\n")
        self.write("top/b.py", "x\ny\n")
        self.git("add", "-A")
        done = self.flow(
            "audit-prep",
            "../top",
            "--jscpd-timeout",
            "1",
            cwd=self.repo / "pkg",
            extra_env={"GIT_CONFIG_GLOBAL": str(config)},
        )
        self.assertEqual(self.diff_loc(done), "2")

    def test_audit_prep_run_row_counts_untracked_files_outside_the_cwd(self):
        self.write("pkg/mod/a.py", "a\nb\n")
        self.write("top/u.py", "x\ny\nz\n")
        done = self.flow("audit-prep", "../top", "--jscpd-timeout", "1", cwd=self.repo / "pkg")
        self.assertEqual(self.diff_loc(done), "3")

    def test_simplify_prep_run_row_adds_tracked_and_untracked_lines_of_one_target(self):
        self.write("mod/a.py", "a = 1\n")
        self.git("add", "mod/a.py")
        self.write("mod/b.py", "y = 1\nz = 2\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(self.diff_loc(done), "3")

    def test_branch_prep_in_a_repo_with_no_commits_says_head_is_unborn(self):
        unborn = self.temp_root / "unborn"
        unborn.mkdir()
        self.git("init", "-q", "-b", "main", cwd=unborn)
        done = self.flow("branch-prep", cwd=unborn)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("unborn", done.stdout)
        self.assertEqual(self.last_line(done)[:5], "STOP:")
        named = self.flow("branch-prep", "--head", "main", cwd=unborn)
        self.assertEqual(named.returncode, 1)
        self.assertIn("not a commit", named.stderr)

    def test_binary_paths_lists_only_binary_files_and_a_renamed_one_under_its_new_path(self):
        module = load_script_module()
        numstat_text = "-\t-\tlogo.png\x00-\t-\t\x00old.bin\x00new.bin\x003\t0\ttext.py\x002\t1\t\x00a.py\x00b.py\x00"

        self.assertEqual({"logo.png", "new.bin"}, module.binary_paths(numstat_text))

    def test_binary_paths_skips_a_malformed_row_without_raising(self):
        module = load_script_module()
        numstat_text = "garbage\x00-\t-\tlogo.png\x001\t2\t\x00old.py"

        self.assertEqual({"logo.png"}, module.binary_paths(numstat_text))

    def test_branch_prep_reports_a_failing_base_helper(self):
        broken = self.temp_root / "broken-base"
        broken.write_text("#!/usr/bin/env bash\necho boom >&2\nexit 2\n")
        done = self.flow("branch-prep", extra_env={"BRANCH_BASE_SCRIPT": str(broken)})
        self.assertEqual(done.returncode, 1)
        self.assertIn("boom", done.stderr)

    def test_branch_prep_survives_diff_relative_config_from_a_subdirectory(self):
        config = self.temp_root / "gitconfig"
        config.write_text("[diff]\n\trelative = true\n")
        self.branch_with({"pkg/a.py": "# TODO here\n", "top.py": "t = 1\n"})
        done = self.flow("branch-prep", cwd=self.repo / "pkg", extra_env={"GIT_CONFIG_GLOBAL": str(config)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- top.py", done.stdout)
        self.assertIn("- pkg/a.py", done.stdout)

    def test_branch_prep_covers_committed_uncommitted_and_untracked_files(self):
        self.branch_with({"committed.py": "x = 1\n"})
        self.write("README.md", "hello\n# TODO edited\n")
        self.write("new/fresh.py", "y = 2\nprint('new')\n")
        self.write("new/blob.bin", "\0binary")
        merge_base = self.git("merge-base", "main", "HEAD").strip()
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- committed.py\n", done.stdout)
        self.assertIn("- README.md\n", done.stdout)
        self.assertIn("- new/fresh.py (untracked)\n", done.stdout)
        self.assertIn("- new/blob.bin (untracked, binary)\n", done.stdout)
        self.assertIn("Changed files (4);", done.stdout)
        self.assertIn("README.md:2 [marker] # TODO edited", done.stdout)
        self.assertIn("new/fresh.py:2 [marker] print('new')", done.stdout)
        self.assertIn(f"`git diff {merge_base}`", done.stdout)
        after_bound = done.stdout.split("review bound", 1)[1]
        bound_line = after_bound.split("\n", 1)[0]
        self.assertIn("untracked", bound_line)
        self.assertNotIn("main...HEAD", done.stdout)

    def test_branch_prep_reads_an_untracked_plan_from_the_work_tree(self):
        plan = (
            "# Plan\n\n## Phase 1: package\n\n### Changes Required:\n\n#### 1. Re-exports\n\n"
            "**File**: `pkg/__init__.py`\n\nRe-export `parse`.\n"
        )
        self.branch_with({"pkg/__init__.py": "from .core import parse\n"})
        self.write("docs/plans/T-1-pkg/spec.md", plan)
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("## Plan-required structure (`docs/plans/T-1-pkg/spec.md`)", done.stdout)

    @unittest.skipIf(os.geteuid() == 0, "root reads a mode-000 file")
    def test_branch_prep_names_an_unreadable_untracked_plan(self):
        self.branch_with({"pkg/__init__.py": "x = 1\n"})
        plan_path = "docs/plans/T-1-pkg/spec.md"
        self.write(plan_path, "# Plan\n")
        (self.repo / plan_path).chmod(0)
        self.addCleanup((self.repo / plan_path).chmod, 0o644)
        done = self.flow("branch-prep")
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn("Traceback", done.stderr)
        self.assertIn(plan_path, done.stderr)

    def test_branch_prep_lists_unreadable_and_non_text_untracked_files_as_binary(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("locked.py", "x = 1\n")
        (self.repo / "locked.py").chmod(0)
        self.addCleanup((self.repo / "locked.py").chmod, 0o644)
        self.write_bytes("latin.txt", b"caf\xe9\n")
        (self.repo / "link.py").symlink_to("latin.txt")
        self.write("plain.txt", "text\n")
        (self.repo / "text_link.py").symlink_to("plain.txt")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- latin.txt (untracked, binary)", done.stdout)
        self.assertIn("- link.py (untracked, symlink)", done.stdout)
        self.assertIn("- text_link.py (untracked, symlink)", done.stdout)
        if os.geteuid() != 0:
            self.assertIn("- locked.py (untracked, binary)", done.stdout)

    def test_branch_prep_labels_an_untracked_nested_repo_as_not_a_file(self):
        self.git("checkout", "-q", "-b", "feature")
        nested = self.repo / "nested"
        nested.mkdir()
        subprocess.run(["git", "init", "-q", str(nested)], check=True)
        self.write("nested/inner.py", "x = 1\n")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- nested/ (untracked, not a file)", done.stdout)

    def test_branch_prep_keeps_the_last_line_of_an_untracked_file_without_a_trailing_newline(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("tail.py", "a = 1\n# TODO last")
        done = self.flow("branch-prep")
        self.assertIn("tail.py:2 [marker] # TODO last", done.stdout)

    def test_branch_prep_only_untracked_files_is_not_an_empty_diff(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("new.py", "# TODO later\n")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("STOP: tell the user the branch diff is empty", done.stdout)
        self.assertIn("- new.py (untracked)", done.stdout)
        self.assertIn("new.py:1 [marker]", done.stdout)

    def test_branch_prep_with_head_ignores_the_work_tree(self):
        self.branch_with({"committed.py": "x = 1\n"})
        self.write("loose.py", "z = 3\n")
        done = self.flow("branch-prep", "--head", "feature")
        self.assertNotIn("loose.py", done.stdout)
        self.assertIn("`git diff main...feature`", done.stdout)

    # ------------------------------------------------- branch-prep census
    def test_branch_prep_prints_the_single_caller_census(self):
        source = (
            "def wrapper(value):\n    return helper(value)\n\n\n"
            "def helper(value):\n    return value + 1\n\n\n"
            "print(wrapper(1))\n"
        )
        self.branch_with({"mod.py": source})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("\nSingle-caller census (", done.stdout)
        self.assertNotIn("## Single-caller census", done.stdout)
        self.assertIn("mod.py:1 single-caller-forwarder `wrapper`", done.stdout)

    def test_branch_prep_says_none_when_the_branch_adds_no_forwarder(self):
        self.branch_with({"mod.py": "x = 1\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("judge each entry):\nnone", done.stdout)

    def test_branch_prep_with_head_says_the_census_reads_only_the_work_tree(self):
        self.branch_with({"mod.py": "x = 1\n"})
        done = self.flow("branch-prep", "--head", "feature")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("The census reads only the work tree", done.stdout)

    # -------------------------------------------------------------------- walk
    def test_walk_every_state_and_verb_ends_with_next_or_stop(self):
        def push_feature():
            origin = self.temp_root / "walk-origin.git"
            self.git("init", "-q", "--bare", "-b", "main", str(origin), cwd=self.temp_root)
            self.git("remote", "add", "origin", str(origin))
            self.git("push", "-q", "origin", "main")
            self.git("push", "-q", "-u", "origin", "feature")

        def checkout_orphan():
            self.git("checkout", "-q", "--orphan", "lone")
            self.write("lone.py", "z = 1\n")
            self.commit_all("lone")

        cases = [
            ("clean main", None),
            ("feature branch", lambda: self.branch_with({"feature.py": "x = 1\n"})),
            ("pushed feature branch", push_feature),
            ("orphan branch", checkout_orphan),
        ]
        for state, setup in cases:
            if setup:
                setup()
            self.write("src/a.py", "x = 1\n")
            self.git("add", "-A")
            verbs = [
                ("branch-prep",),
                ("audit-prep", "src"),
                ("audit-prep", "ghost"),
                ("simplify-prep", "src"),
                ("simplify-prep", "src", "ghost"),
            ]
            for verb in verbs:
                done = self.flow(*verb, extra_env={"REFACTOR_JSCPD_CMD": "/nonexistent-jscpd"})
                label = f"{state}: {' '.join(verb[:4])}"
                self.assertEqual(done.returncode, 0, f"{label}: {done.stderr}")
                self.assertRegex(self.last_line(done), r"^(NEXT|STOP): ", label)

            if state == "pushed feature branch":
                pushed = self.flow("branch-prep")
                self.assertIn("- feature.py", pushed.stdout)
                self.assertIn("base `origin/main`", pushed.stdout)

            prep = self.flow("simplify-prep", "src")
            prints_growth_check = state in ("feature branch", "pushed feature branch")
            self.assertEqual("Growth check" in prep.stdout, prints_growth_check, state)
            if prints_growth_check:
                done = self.flow("simplify-growth", *self.growth_args(prep))
                self.assertEqual(done.returncode, 0, f"{state}: {done.stderr}")
                self.assertRegex(self.last_line(done), r"^(NEXT|STOP): ", state)


if __name__ == "__main__":
    unittest.main()
