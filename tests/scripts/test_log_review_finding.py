"""Checks that log-review-finding saves a dirty reviewed tree as a commit and leaves the user's tree alone.

A row logged on a dirty tree carries `snapshot`, a commit on HEAD of the working tree kept under
refs/review-snapshots/<id>. Every case runs in a temp git repo with the row files in a temp folder.

Script location: LOG_REVIEW_FINDING_SCRIPT, defaulting to the script in this tree.
"""

import json
import os
import pathlib
import re
import shlex
import subprocess
import tempfile
import unittest

import row_files
import toolkit_paths
from isolated_state import GIT_ENV

LOG_REVIEW_FINDING = pathlib.Path(
    os.environ.get("LOG_REVIEW_FINDING_SCRIPT") or toolkit_paths.CLAUDE_DIR / "skills" / "review" / "log-review-finding"
)
REVIEW_CREDIT = pathlib.Path(os.environ.get("REVIEW_CREDIT_SCRIPT") or toolkit_paths.LIB_DIR / "review_credit.py")
FINDING_ROW_RULE = toolkit_paths.CLAUDE_DIR / "skills" / "_shared" / "refactor-rows.md"
TEST_AUDIT_SKILL = toolkit_paths.CLAUDE_DIR / "skills" / "test-audit" / "SKILL.md"
CODE_SKILL = toolkit_paths.CLAUDE_DIR / "skills" / "code" / "SKILL.md"
RUN_ARGS = ["kind=run", "gate=code-reviewer", "n_findings=1", "lane=none"]
FINDING_ARGS = ["kind=finding", "gate=code-reviewer", "disposition=ask", "class=bug", "lane=none", "actioned=ask"]


class LoggerRepoCase(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name).resolve()
        self.repo = self.temp_root / "planted-repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "kept.txt").write_text("one\n")
        self.git("add", "kept.txt")
        self.git("commit", "-q", "-m", "base")
        self.row_env = row_files.install(self.temp_root)

    def git(self, *args, extra_env=None):
        git_env = {**os.environ, **GIT_ENV, **(extra_env or {})}
        done = subprocess.run(["git", *args], cwd=self.repo, env=git_env, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def logger_env(self, extra_env=None):
        caller_env = {key: value for key, value in os.environ.items() if not key.startswith(("CLAUDE_", "REVIEW_"))}
        return {
            **caller_env,
            **GIT_ENV,
            "HOME": str(self.temp_root),
            "REVIEW_FINDINGS_FILE": self.row_env["REVIEW_FINDINGS_FILE"],
            "REVIEW_METRICS_FILE": self.row_env["REVIEW_METRICS_FILE"],
            "FINDING_TEXT_FILE": self.row_env["FINDING_TEXT_FILE"],
            **(extra_env or {}),
        }

    def log(self, args, extra_env=None, expected_exit=0, cwd=None):
        env = self.logger_env(extra_env)
        command = ["bash", str(LOG_REVIEW_FINDING), *args]
        done = subprocess.run(command, cwd=cwd or self.repo, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, expected_exit, done.stderr)
        return done

    def make_dirty(self):
        """An unstaged edit, a staged new file and an untracked file."""
        (self.repo / "kept.txt").write_text("two\n")
        (self.repo / "staged.txt").write_text("staged\n")
        self.git("add", "staged.txt")
        (self.repo / "untracked.txt").write_text("untracked\n")

    def user_tree_state(self):
        file_texts = {path.name: path.read_text() for path in sorted(self.repo.glob("*.txt"))}
        return self.git("ls-files", "--stage"), self.git("status", "--porcelain"), file_texts

    def snapshot_refs(self):
        return self.git("for-each-ref", "--format=%(refname)", "refs/review-snapshots/").splitlines()


class ExplicitReviewBaseTest(LoggerRepoCase):
    def test_a_partial_explicit_base_is_logged_as_an_addendum_with_its_commit(self):
        self.git("checkout", "-q", "-b", "feature")
        for text in ("first", "second"):
            (self.repo / "kept.txt").write_text(f"{text}\n")
            self.git("commit", "-qam", text)

        done = subprocess.run(
            ["python3", str(REVIEW_CREDIT), "explicit-base", str(self.repo), "HEAD~1"],
            env=self.logger_env(),
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        selected = json.loads(done.stdout)
        self.log([*RUN_ARGS, f"scope={selected['scope']}", f"diff_base={selected['base']}"])

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual((run_row["scope"], run_row["diff_base"]), ("addendum", self.git("rev-parse", "HEAD~1")))


class ReviewSnapshotTest(LoggerRepoCase):
    def test_a_dirty_tree_is_saved_as_a_commit_on_head_and_the_index_and_working_tree_do_not_change(self):
        self.make_dirty()
        before = self.user_tree_state()
        done = self.log(RUN_ARGS)

        self.assertEqual(self.user_tree_state(), before)
        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        snapshot = run_row["snapshot"]
        self.assertEqual(done.stdout.strip(), f"run_id={run_row['run_id']}")
        self.assertEqual(self.git("rev-parse", f"refs/review-snapshots/{run_row['run_id']}"), snapshot)
        self.assertEqual(self.git("rev-parse", f"{snapshot}^"), self.git("rev-parse", "HEAD"))
        file_names = ("kept.txt", "staged.txt", "untracked.txt")
        saved_files = {name: self.git("show", f"{snapshot}:{name}") for name in file_names}
        self.assertEqual(saved_files, {"kept.txt": "two", "staged.txt": "staged", "untracked.txt": "untracked"})

    def test_a_clean_tree_sends_no_snapshot_and_saves_no_ref(self):
        self.log(RUN_ARGS)

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertNotIn("snapshot", run_row)
        self.assertEqual(self.snapshot_refs(), [])

    def test_a_later_row_for_the_same_finding_sends_the_commit_its_first_row_saved(self):
        self.make_dirty()
        done = self.log(FINDING_ARGS)
        finding_id = done.stdout.strip().removeprefix("finding_id=")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "fixed")
        self.log([*FINDING_ARGS, f"finding_id={finding_id}", "ask_outcome=accepted"])

        ask_row, outcome_row = row_files.local_rows(self.row_env, "review_finding")
        self.assertEqual(outcome_row["dirty"], "0")
        self.assertEqual(outcome_row["snapshot"], ask_row["snapshot"])

    def test_a_new_snapshot_prunes_the_refs_older_than_90_days(self):
        old_date = {"GIT_COMMITTER_DATE": "2020-01-01T00:00:00Z"}
        tree = self.git("rev-parse", "HEAD^{tree}")
        old_commit = self.git("commit-tree", tree, "-m", "old snapshot", extra_env=old_date)
        self.git("update-ref", "refs/review-snapshots/old", old_commit)
        self.make_dirty()
        self.log(RUN_ARGS)

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual(self.snapshot_refs(), [f"refs/review-snapshots/{run_row['run_id']}"])


REFLECT_RUN_ARGS = ["kind=run", "gate=reflect", "run_id=0123456789abcdef", "n_findings=1"]
REFLECT_FINDING_ARGS = [
    "kind=finding",
    "gate=reflect",
    "run_id=0123456789abcdef",
    "category=naming",
    "component=agent/coder",
    "file=kept.txt",
    "line=1",
    "outcome=open",
]


class ReflectRowTest(LoggerRepoCase):
    def refs_and_objects(self):
        refs = self.git("for-each-ref")
        objects = self.git("cat-file", "--batch-all-objects", "--batch-check")
        return refs, objects

    def test_reflect_rows_on_a_dirty_tree_have_their_own_kinds_and_add_no_ref_or_git_object(self):
        self.make_dirty()
        before = self.refs_and_objects()
        self.log(REFLECT_RUN_ARGS)
        self.log(REFLECT_FINDING_ARGS)

        self.assertEqual(self.refs_and_objects(), before)
        rows = row_files.file_rows(self.row_env, "REVIEW_FINDINGS_FILE")
        stored_kinds = [(row["kind"], row["schema_version"]) for row in rows]
        self.assertEqual(stored_kinds, [("reflect-run", 1), ("reflect-finding", 1)])


LOG_REVIEW_METRICS = LOG_REVIEW_FINDING.parent / "log-review-metrics"
METRICS_ARGS = ["iter=1", "result=PASS"]


class DetachedHeadBranchTest(LoggerRepoCase):
    def detach_with_a_tied_branch(self):
        self.git("branch", "twin", "main")
        self.git("checkout", "-q", "--detach", "main")

    def log_metrics(self, args):
        command = ["bash", str(LOG_REVIEW_METRICS), *args]
        env = self.logger_env({"CLAUDE_TOOLKIT_TELEMETRY": "1"})
        done = subprocess.run(command, cwd=self.repo, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_an_unresolved_branch_writes_the_run_row_with_failed_branch_and_exits_0(self):
        self.detach_with_a_tied_branch()
        self.log(RUN_ARGS)

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual(run_row["failed"], ["branch"])
        self.assertNotIn("branch", run_row)

    def test_a_caller_branch_settles_the_branch_and_drops_the_failure_marker(self):
        self.detach_with_a_tied_branch()
        self.log([*RUN_ARGS, "branch=caller-branch"])

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual(run_row["branch"], "caller-branch")
        self.assertNotIn("failed", run_row)

    def test_a_detached_head_resolves_to_its_branch_in_a_run_row_and_a_metrics_row(self):
        self.git("checkout", "-q", "--detach", "main")
        self.log(RUN_ARGS)
        self.log_metrics(METRICS_ARGS)

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        (metrics_row,) = row_files.local_rows(self.row_env, "review_metrics")
        self.assertEqual((run_row["branch"], metrics_row["branch"]), ("main", "main"))
        self.assertNotIn("failed", metrics_row)

    def test_an_unresolved_branch_writes_the_metrics_row_with_failed_branch(self):
        self.detach_with_a_tied_branch()
        self.log_metrics(METRICS_ARGS)

        (metrics_row,) = row_files.local_rows(self.row_env, "review_metrics")
        self.assertEqual(metrics_row["failed"], ["branch"])
        self.assertNotIn("branch", metrics_row)


TEST_AUDIT_RUN_ARGS = ["kind=run", "gate=test-intent-reviewer", "n_findings=2", "lane=test-audit", "scope=branch-exit"]
TEST_AUDIT_FINDING_ARGS = [
    "kind=finding",
    "gate=test-intent-reviewer",
    "disposition=fix",
    "class=weak-assertion",
    "lane=test-audit",
    "scope=branch-exit",
    "actioned=fixed",
]


class TestAuditRowTest(LoggerRepoCase):
    def make_branch_with_uncommitted_fixes(self, start_point="HEAD"):
        """A branch commit of 2 added lines, then an unstaged 1-line edit and an untracked 3-line file."""
        self.git("checkout", "-q", "-b", "feature", start_point)
        (self.repo / "branch.txt").write_text("a\nb\n")
        self.git("add", "branch.txt")
        self.git("commit", "-q", "-m", "branch work")
        (self.repo / "kept.txt").write_text("fixed\n")
        (self.repo / "added_test.txt").write_text("x\ny\nz\n")

    def test_diff_base_measures_the_branch_and_the_working_tree_and_stores_the_merge_base(self):
        self.git("commit", "-q", "--allow-empty", "-m", "main moves past the branch point")
        branch_point = self.git("rev-parse", "main~1")
        self.make_branch_with_uncommitted_fixes(start_point=branch_point)
        before = self.user_tree_state()
        self.log([*TEST_AUDIT_RUN_ARGS, "diff_base=main"])

        self.assertEqual(self.user_tree_state(), before)
        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual(run_row["diff_loc"], 7)
        self.assertNotEqual(branch_point, self.git("rev-parse", "main"))
        self.assertEqual(run_row["diff_base"], branch_point)

    def test_a_run_logged_after_the_fixes_measures_and_keeps_the_tree_the_reviewer_read(self):
        self.make_branch_with_uncommitted_fixes()
        self.log([*TEST_AUDIT_RUN_ARGS, "diff_base=main"])
        (before_fix,) = row_files.local_rows(self.row_env, "review_run")
        read_tree = self.git("rev-parse", f"{before_fix['snapshot']}^{{tree}}")
        (self.repo / "kept.txt").write_text("fixed\nafter the review\n")

        self.log([*TEST_AUDIT_RUN_ARGS, "diff_base=main", f"read_tree={read_tree}"])

        after_fix = row_files.local_rows(self.row_env, "review_run")[-1]
        self.assertEqual(after_fix["diff_loc"], before_fix["diff_loc"])
        self.assertEqual(self.git("rev-parse", f"{after_fix['snapshot']}^{{tree}}"), read_tree)

    def test_diff_base_with_a_typed_diff_loc_is_refused(self):
        done = self.log([*TEST_AUDIT_RUN_ARGS, "diff_base=main", "diff_loc=40"], expected_exit=1)

        self.assertIn("not both", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env, "review_run"), [])

    def test_diff_base_naming_no_ref_is_refused(self):
        done = self.log([*TEST_AUDIT_RUN_ARGS, "diff_base=planted-missing-ref"], expected_exit=1)

        self.assertIn("cannot measure", done.stderr)
        self.assertIn(f"names no commit in {self.repo}", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env, "review_run"), [])

    def test_root_logs_a_run_on_a_dirty_tree_from_another_folder_with_a_base_of_the_form_ref_tilde_n(self):
        (self.repo / "kept.txt").write_text("one\ntwo\n")
        self.git("commit", "-q", "-am", "integration work")
        self.git("checkout", "-q", "-b", "integration-base", "main~1")
        self.make_branch_with_uncommitted_fixes()
        outside = self.temp_root / "outside"
        outside.mkdir()

        self.log([*TEST_AUDIT_RUN_ARGS, f"root={self.repo}", "diff_base=main~1"], cwd=outside)

        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual((run_row["diff_loc"], run_row["head"]), (7, self.git("rev-parse", "HEAD")))
        self.assertEqual(run_row["branch"], "feature")
        self.assertNotIn("root", run_row)
        self.assertEqual(self.git("rev-parse", f"refs/review-snapshots/{run_row['run_id']}"), run_row["snapshot"])

    def test_a_root_that_cannot_be_entered_is_refused_and_no_row_is_sent(self):
        done = self.log([*TEST_AUDIT_RUN_ARGS, f"root={self.temp_root / 'planted-missing'}"], expected_exit=1)

        self.assertIn("cannot enter root=", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_an_unlocated_finding_is_sent_with_no_file_and_no_line(self):
        self.log([*TEST_AUDIT_FINDING_ARGS, "file=unlocated"])

        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        self.assertNotIn("file", finding_row)
        self.assertNotIn("line", finding_row)

    def test_an_unlocated_finding_with_a_line_is_sent_without_the_line_and_warns(self):
        done = self.log([*TEST_AUDIT_FINDING_ARGS, "file=unlocated", "line=4"])

        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        self.assertNotIn("file", finding_row)
        self.assertNotIn("line", finding_row)
        self.assertIn("line=4 dropped", done.stderr)

    def test_a_test_intent_finding_with_line_0_or_no_file_is_refused(self):
        for location_args in (["file=src/app.test.ts", "line=0"], ["line=12"]):
            with self.subTest(location_args=location_args):
                done = self.log([*TEST_AUDIT_FINDING_ARGS, *location_args], expected_exit=1)

                self.assertIn("file=unlocated", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env, "review_finding"), [])

    def test_a_test_intent_finding_with_its_test_file_and_line_is_sent(self):
        self.log([*TEST_AUDIT_FINDING_ARGS, "file=src/app.test.ts", "line=12"])

        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        self.assertEqual((finding_row["file"], finding_row["line"]), ("src/app.test.ts", 12))

    def test_an_unquoted_spaced_result_is_refused_and_no_row_is_sent(self):
        done = self.log([*RUN_ARGS, "result=NEEDS", "CHANGES"], expected_exit=1)

        self.assertIn("'CHANGES' is not key=value", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_an_empty_or_non_numeric_int_field_is_refused_and_no_row_is_sent(self):
        int_cases = (
            [*FINDING_ARGS, "file=src/app.ts", "line="],
            [*FINDING_ARGS, "file=src/app.ts", "line=$4"],
            [*RUN_ARGS, "iter="],
            [*RUN_ARGS, "diff_loc=many"],
        )
        for args in int_cases:
            with self.subTest(args=args):
                done = self.log(args, expected_exit=1)

                self.assertIn("is not a whole number", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_whole_number_int_fields_and_a_null_n_findings_are_sent(self):
        self.log([*FINDING_ARGS, "file=src/app.ts", "line=12", "iter=2"])
        self.log([*RUN_ARGS, "n_findings=null", "diff_loc=40"])

        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        (run_row,) = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual((finding_row["line"], finding_row["iter"]), (12, 2))
        self.assertEqual((run_row["n_findings"], run_row["diff_loc"]), (None, 40))

    def test_a_deferred_standalone_fix_row_with_no_source_is_refused_for_either_code_gate(self):
        for gate in ("code-reviewer", "docs-reviewer"):
            with self.subTest(gate=gate):
                args = [
                    "kind=finding",
                    f"gate={gate}",
                    "disposition=fix",
                    "class=bug",
                    "lane=none",
                    "scope=standalone",
                    "actioned=deferred",
                ]
                done = self.log(args, expected_exit=1)

                self.assertIn("refusing to log", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env, "review_finding"), [])

    def test_a_result_outside_the_verdicts_is_refused_and_no_row_is_sent(self):
        done = self.log([*RUN_ARGS, "result=plan-impact"], expected_exit=1)

        self.assertIn("result=plan-impact is not PASS", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_each_verdict_token_is_sent_as_given(self):
        for verdict in ("PASS", "PASS_WITH_WARNINGS", "NEEDS_CHANGES", "NOT_DISPATCHED"):
            with self.subTest(verdict=verdict):
                self.log([*RUN_ARGS, f"result={verdict}"])

        run_rows = row_files.local_rows(self.row_env, "review_run")
        self.assertEqual(
            [run_row["result"] for run_row in run_rows],
            ["PASS", "PASS WITH WARNINGS", "NEEDS CHANGES", "NOT DISPATCHED"],
        )

    def test_help_prints_usage_and_writes_nothing(self):
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                done = self.log([flag])
                self.assertEqual(done.stderr, "")
                self.assertIn("usage: log-review-finding kind=run|finding", done.stdout)
                self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_a_finding_logged_under_zsh_as_the_log_rule_writes_it_takes_a_bracketed_path(self):
        log_rule_text = FINDING_ROW_RULE.read_text()
        (file_argument,) = set(re.findall(r"'?file=<path>'?", log_rule_text))
        bracketed_path = "app/[id]/route.ts"
        bracketed_argument = file_argument.replace("<path>", bracketed_path)
        logger_command = " ".join(
            ["bash", shlex.quote(str(LOG_REVIEW_FINDING)), *FINDING_ARGS, bracketed_argument, "line=3"]
        )

        done = subprocess.run(
            ["zsh", "-f", "-c", logger_command], cwd=self.repo, env=self.logger_env(), capture_output=True, text=True
        )

        self.assertEqual(done.returncode, 0, done.stderr)
        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        self.assertEqual(finding_row["file"], bracketed_path)

    def test_desc_dash_with_empty_stdin_is_refused_and_no_row_is_sent(self):
        command = ["bash", str(LOG_REVIEW_FINDING), *FINDING_ARGS, "desc=-"]
        done = subprocess.run(command, cwd=self.repo, env=self.logger_env(), input="", capture_output=True, text=True)

        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("desc=- read nothing from stdin", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_wrong_shaped_finding_or_run_id_is_refused_and_no_row_is_sent(self):
        cases = (
            [*FINDING_ARGS, "finding_id=finding_id=dd4814e3d2a71196", "ask_outcome=accepted"],
            [*FINDING_ARGS, "finding_id="],
            [*RUN_ARGS, "run_id=run_id=dd4814e3d2a71196"],
            [*RUN_ARGS, "run_id=not-hex"],
        )
        for args in cases:
            with self.subTest(args=args):
                done = self.log(args, expected_exit=1)

                self.assertIn("hex", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])


class ValueSpacingTest(LoggerRepoCase):
    def test_a_space_in_lane_or_severity_or_a_swallowed_pair_in_file_is_refused_and_no_row_is_sent(self):
        args_without_lane = [arg for arg in FINDING_ARGS if not arg.startswith("lane=")]
        cases = {
            "lane=two words": args_without_lane,
            "severity=very high": FINDING_ARGS,
            "file=a.py lane=code": FINDING_ARGS,
        }
        for pair, base_args in cases.items():
            with self.subTest(pair=pair):
                self.log([*base_args, pair], expected_exit=1)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_a_file_path_with_spaces_and_a_spaced_desc_are_sent_whole(self):
        self.log([*FINDING_ARGS, "file=a b.py", "desc=free text, with spaces"])

        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        self.assertEqual(finding_row["file"], "a b.py")

    def test_a_file_path_with_whitespace_then_a_name_or_a_line_break_is_refused_and_no_row_is_sent(self):
        swallowing = ("a.py\tlane=code", "a.py\nlane=code", "a.py\rb.py", "a.py\nb.py", "a.py \tlane=code")
        for file_path in swallowing:
            with self.subTest(file_path=file_path):
                done = self.log([*FINDING_ARGS, f"file={file_path}", "desc=x"], expected_exit=1)

                self.assertIn("file= holds a line break or whitespace then a name=", done.stderr)
        self.assertEqual(row_files.local_rows(self.row_env), [])

    def test_an_out_redirect_sends_one_row_while_telemetry_is_on_and_none_while_it_is_off(self):
        sink = self.temp_root / "sink.jsonl"
        row_args = [*FINDING_ARGS, "file=a.py", f"out={sink}"]

        self.log(row_args, extra_env={"CLAUDE_TOOLKIT_TELEMETRY": "1"})
        (finding_row,) = row_files.local_rows(self.row_env)
        self.assertEqual((finding_row["_type"], finding_row["file"]), ("review_finding", "a.py"))

        self.log(row_args, extra_env={"CLAUDE_TOOLKIT_TELEMETRY": "0"})
        self.assertEqual(len(row_files.local_rows(self.row_env)), 1)


FINDING_TEXT_ARGS = [*FINDING_ARGS, "file=src/a.py", "line=3"]
FINDING_TEXT = "Title with `ticks`\n\nBody says \"quoted\" and 'single', then $(not run); done."


class FindingTextRowTest(LoggerRepoCase):
    def log_with_text(self, args, extra_env=None, text=FINDING_TEXT):
        env = self.logger_env({"CLAUDE_TOOLKIT_TELEMETRY": "1", **(extra_env or {})})
        command = ["bash", str(LOG_REVIEW_FINDING), *args]
        done = subprocess.run(command, cwd=self.repo, env=env, input=text, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done

    def text_rows(self):
        return row_files.file_rows(self.row_env, "FINDING_TEXT_FILE")

    def test_a_finding_with_desc_writes_one_text_row_joined_by_the_finding_id(self):
        done = self.log_with_text([*FINDING_TEXT_ARGS, "level=must-fix", "rule_id=core:M3", "desc=-"])

        printed_id = done.stdout.strip().removeprefix("finding_id=")
        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        (text_row,) = self.text_rows()
        self.assertEqual(text_row["finding_id"], printed_id)
        self.assertEqual(finding_row["finding_id"], printed_id)
        self.assertEqual(text_row["file"], "src/a.py")
        self.assertEqual(text_row["line"], 3)
        self.assertEqual(
            (text_row["gate"], text_row["class"], text_row["level"], text_row["rule_id"]),
            ("code-reviewer", "bug", "must-fix", "core:M3"),
        )
        self.assertEqual(text_row["text"], FINDING_TEXT)
        self.assertNotIn("desc", finding_row)

    def test_a_text_over_the_argv_limit_still_logs_the_finding_row(self):
        done = self.log_with_text([*FINDING_TEXT_ARGS, "desc=-"], text="x" * 140_000)

        printed_id = done.stdout.strip().removeprefix("finding_id=")
        (finding_row,) = row_files.local_rows(self.row_env, "review_finding")
        self.assertEqual(finding_row["finding_id"], printed_id)

    def test_a_finding_with_no_desc_writes_the_finding_row_and_no_text_row(self):
        self.log_with_text(FINDING_TEXT_ARGS)

        self.assertEqual(len(row_files.local_rows(self.row_env, "review_finding")), 1)
        self.assertEqual(self.text_rows(), [])

    def test_a_finding_with_the_telemetry_switch_off_writes_the_finding_row_and_no_text_row(self):
        self.log_with_text([*FINDING_TEXT_ARGS, "desc=-"], extra_env={"CLAUDE_TOOLKIT_TELEMETRY": "0"})

        self.assertEqual(len(row_files.local_rows(self.row_env, "review_finding")), 1)
        self.assertEqual(self.text_rows(), [])


class PathQuotingTest(unittest.TestCase):
    def test_every_path_the_review_loop_templates_pass_to_a_command_is_single_quoted(self):
        unquoted_path = re.compile(r"(?<!')(?:file=<path>|root=<[^>]+>)|\bcd <|full_check\.py <|--(?:log|plan) [/<]")
        for template in (FINDING_ROW_RULE, TEST_AUDIT_SKILL, CODE_SKILL):
            with self.subTest(template=template.name):
                unquoted = [line for line in template.read_text().splitlines() if unquoted_path.search(line)]
                self.assertEqual(unquoted, [])


if __name__ == "__main__":
    unittest.main()
