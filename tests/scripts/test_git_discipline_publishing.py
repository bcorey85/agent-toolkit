"""Checks for git_discipline_gate.py, the PreToolUse(Bash) hook enforcing the git rules in its docstring."""

import os
import subprocess
import sys
import unittest
import unittest.mock

import toolkit_paths
from git_gate_case import DESTRUCTIVE_DENIED, GateCaseBase
from merge_fixtures import git, write_and_commit

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
sys.path.insert(0, str(toolkit_paths.GATES_DIR))
sys.path.insert(0, str(toolkit_paths.REVIEW_DIR))


class LandLaneGateTest(GateCaseBase):
    """Rule 12: a step that runs land_lane.py in any but the plain form or a help call is denied; a mention that
    runs nothing passes."""

    DENIED = "[git-discipline-gate] land_lane.py runs only as"

    def test_every_form_that_runs_the_script_is_denied(self):
        forms = (
            "python3 claude/.claude/scripts/tools/land_lane.py my-lane",
            "python3 -u ~/.claude/scripts/tools/land_lane.py my-lane",
            "~/.claude/scripts/tools/land_lane.py my-lane",
            "cd /tmp && python3 tools/land_lane.py my-lane",
            "echo hi; python3 tools/land_lane.py my-lane",
            "env FOO=1 python3 tools/land_lane.py my-lane",
            "systemd-run --user --scope --quiet -p MemoryMax=8G python3 tools/land_lane.py my-lane",
            "timeout 600 python3 tools/land_lane.py my-lane",
            "(cd /x && python3 tools/land_lane.py my-lane)",
            'bash -c "python3 tools/land_lane.py x"',
            "sh -c 'python3 ~/.claude/scripts/tools/land_lane.py x'",
            'eval "python3 tools/land_lane.py x"',
            "python3 -X dev tools/land_lane.py x",
            "python3 -W ignore tools/land_lane.py x",
            "xargs python3 tools/land_lane.py",
            r"find . -name x -exec python3 tools/land_lane.py {} \;",
            "watch python3 tools/land_lane.py x",
            "parallel python3 tools/land_lane.py ::: a",
            "cd claude/.claude/scripts/tools && python3 -m land_lane ~/lane",
            "sh ~/.claude/scripts/tools/hook-python claude/.claude/scripts/tools/land_lane.py my-lane",
            "~/.claude/scripts/tools/hook-python claude/.claude/scripts/tools/land_lane.py my-lane",
        )
        for form in forms:
            with self.subTest(form=form):
                self.assert_denied(form, self.DENIED)

    def test_a_session_that_is_not_a_coder_may_run_the_plain_trusted_form(self):
        trusted_script = self.tmp / ".claude" / "scripts" / "tools" / "land_lane.py"
        trusted_script.parent.mkdir(parents=True)
        trusted_script.write_text("")
        self.assert_allowed("python3 ~/.claude/scripts/tools/land_lane.py my-lane", agent_type=None)

    def test_a_mention_that_runs_nothing_passes(self):
        mentions = (
            'echo "python3 tools/land_lane.py my-lane"',
            "rg land_lane.py claude",
            "grep -n 'land_lane.py' notes.md",
            "cat claude/.claude/scripts/tools/land_lane.py",
            "python3 tests/parallel_tests.py test_land_lane.py",
            "python3 -m unittest test_land_lane",
            "python3 tools/other.py land_lane.py",
            "git status",
            "cat <<'EOF'\npython3 tools/land_lane.py my-lane\nEOF",
            'git log --grep "python3 tools/land_lane.py"',
            "xargs rg land_lane.py",
            "flock /tmp/l xargs rg land_lane.py",
            "bash -c 'echo land_lane.py'",
            "sh ~/.claude/scripts/tools/hook-python claude/.claude/scripts/tools/other.py land_lane.py",
        )
        for mention in mentions:
            with self.subTest(mention=mention):
                self.assert_allowed(mention)

    def assert_forms_denied(self, forms):
        """Each form, with X standing for the script name, is denied with the land_lane reason."""
        for form in forms:
            command = form.replace("X", "land_lane.py")
            with self.subTest(form=form):
                self.assert_denied(command, self.DENIED)

    def test_a_script_behind_launcher_options_is_denied(self):
        self.assert_forms_denied(
            (
                "xargs -n 1 X my-lane",
                "watch -n 1 X my-lane",
                "xargs -n1 X",
                "xargs -0n 1 X",
                "xargs -rn1 X",
                "xargs -I {} X {}",
                "xargs -I{} X {}",
                "xargs -i X {}",
                "xargs -in X",
                "xargs -e X",
                "xargs -l X",
                "xargs --max-args 1 X",
                "xargs --max-args=1 X",
                "xargs --max-lines X",
                "xargs --replace X",
                "xargs -a list X",
                "xargs -n 1 -- X",
                "xargs -P2 -n 1 X",
                "/usr/bin/xargs -n 1 tools/X",
                "echo a | xargs -n 1 X",
                "timeout 5 xargs -n 1 X",
                "watch --interval 1 X",
                "watch --interval=1 X",
                "watch -d X",
                "watch -dn X",
                "watch -d -n 1 X",
                "watch -x X",
                "parallel -j 4 X ::: a",
            )
        )

    def test_a_script_behind_flock_is_denied(self):
        self.assert_forms_denied(
            (
                "flock /tmp/l X x",
                "flock -n /tmp/l X x",
                "flock -w 5 /tmp/l X",
                "flock -w5 /tmp/l X",
                "flock -nE 7 /tmp/l X",
                "flock --timeout=5 /tmp/l X",
                "flock -- /tmp/l X",
                "flock /tmp/l -c 'X x'",
                "flock /tmp/l --command 'python3 X x'",
                "flock /tmp/ssh X x",
                "flock eval X x",
            )
        )

    def test_a_launched_command_is_read_through_its_wrappers_and_text(self):
        self.assert_forms_denied(
            (
                "xargs env X",
                "xargs timeout 5 X",
                "xargs watch -n 1 X",
                "xargs -n 1 bash -c 'X x'",
                "xargs -n 1 hook-python X",
                "xargs -n 1 sh hook-python X",
                r"find . -exec env X {} \;",
                "find . -execdir X {} +",
                "watch -n 1 'X x'",
                "watch 'python3 X x'",
                "watch -n 1 'bash -c \"X x\"'",
                "watch -nx 'X x'",
                "watch -dx 'X x'",
                "watch rg 'a|X' docs",
                "parallel 'X {}' ::: a",
                "bash -c 'xargs -n 1 X x'",
                'eval "watch -n 1 X"',
                "parallel --unlisted v python3 X",
            )
        )

    def test_a_shell_text_behind_watch_or_parallel_is_denied(self):
        self.assert_forms_denied(
            (
                "watch bash -c 'X x'",
                "watch -n 1 bash -c 'python3 X x'",
                "watch eval 'X x'",
                "watch -x eval 'X x'",
                "watch -x bash -c 'python3 X x'",
                "watch --exec sh -c 'env X x'",
                "watch -tx bash -c 'timeout 5 X'",
                "watch -xn 1 X",
                "watch -xn 1 bash -c 'X x'",
                "watch -n 1 -x bash -c 'X x'",
                "parallel bash -c 'X {}' ::: a",
                "parallel -q bash -c 'X {}' ::: a",
                "parallel --quote sh -c 'env X {}' ::: a",
                "parallel -kq bash -c 'X {}' ::: a",
                "parallel -j 4 -q X ::: a",
                "parallel -q X :::: list",
            )
        )

    def test_a_launcher_that_only_names_the_script_passes(self):
        mentions = (
            'echo "xargs -n 1 X x"',
            "rg 'watch -n 1 X' docs",
            "xargs rg X",
            "xargs -n 1 rg X",
            'xargs -n 1 echo "X x"',
            "watch -n 1 rg X",
            "watch -n 1 'rg X'",
            "watch 'echo \"python3 X\"'",
            "watch bash -c 'rg X docs'",
            "watch -x bash -c 'rg X docs'",
            "watch -x rg 'a|X' docs",
            "watch -x rg '(X)' docs",
            "watch --exec rg 'a;X' docs",
            "watch -tx rg 'a|X' docs",
            "watch -xn 1 rg 'a|X' docs",
            "flock /tmp/l rg X",
            "flock /tmp/l -c 'rg X'",
            "parallel -j 4 'rg X' ::: a",
            "parallel -q rg 'a|X' {} ::: docs",
            "parallel rg {} docs ::: 'a;X'",
            "parallel rg {} docs :::+ 'a;X'",
            "parallel rg {} docs :::: 'a;X'",
            "parallel rg {} docs ::::+ 'a;X'",
        )
        for mention in mentions:
            with self.subTest(mention=mention):
                self.assert_allowed(mention.replace("X", "land_lane.py"))

    def test_over_denials_of_bare_and_nested_launchers_are_denied(self):
        self.assert_forms_denied(
            (
                "flock X rg x",
                "watch 'cat tools/X'",
                "xargs rg -e python3 X",
                "flock /tmp/l xargs -a X cat",
                "flock /tmp/l -c 'flock X rg x'",
                "xargs -a X cat",
            )
        )

    def test_launcher_forms_that_run_something_else_pass(self):
        forms = (
            "watch -n 1 'cat tools/X'",
            "xargs -r rg X",
            "xargs -0 rg X",
            "xargs -in rg X",
            "watch --differences rg X",
            "flock /tmp/l -- X",
        )
        for form in forms:
            with self.subTest(form=form):
                self.assert_allowed(form.replace("X", "land_lane.py"))

    def test_cut_off_launcher_commands_that_run_nothing_pass(self):
        forms = ("xargs -n", "flock f -c", "watch -n", "parallel -q")
        for form in forms:
            with self.subTest(form=form):
                self.assert_allowed(form)

    def test_a_script_behind_each_listed_value_option_is_denied(self):
        xargs_options = [
            "-a",
            "-d",
            "-E",
            "-I",
            "-L",
            "-n",
            "-P",
            "-s",
            "-J",
            "-R",
            "-S",
            "--arg-file",
            "--delimiter",
            "--max-args",
            "--max-procs",
            "--max-chars",
            "--process-slot-var",
        ]
        watch_options = ["-n", "-q", "-s", "--interval", "--equexit", "--shotsdir"]
        flock_options = ["-w", "-E", "--timeout", "--wait", "--conflict-exit-code", "--start", "--length"]
        parallel_options = [
            "-j",
            "-P",
            "-N",
            "-n",
            "-L",
            "-I",
            "-a",
            "-S",
            "-d",
            "-C",
            "-E",
            "-s",
            "-U",
            "--jobs",
            "--max-procs",
            "--max-replace-args",
            "--max-args",
            "--arg-file",
            "--sshlogin",
            "--sshloginfile",
            "--delimiter",
            "--colsep",
            "--max-chars",
            "--delay",
            "--timeout",
            "--joblog",
            "--results",
            "--workdir",
            "--wd",
            "--tmpdir",
            "--load",
            "--memfree",
            "--retries",
            "--halt",
            "--tagstring",
            "--block",
            "--nice",
            "--env",
            "--header",
            "--recstart",
            "--recend",
        ]
        forms = [f"xargs {option} 4 X" for option in xargs_options]
        forms += [f"watch {option} 4 X" for option in watch_options]
        forms += [f"flock {option} 5 /tmp/l X" for option in flock_options]
        forms += [f"parallel {option} 4 X ::: a" for option in parallel_options]
        self.assert_forms_denied(forms)


class MergeGateRuleTest(GateCaseBase):
    """Rule 12: only the plain merge_gate.py form of the main checkout, or a help call of it, passes, and never for a
    coder."""

    TRUSTED = "~/.claude/scripts/tools/merge_gate.py"
    DENIED = "[git-discipline-gate] merge_gate.py runs only as"

    def setUp(self):
        super().setUp()
        self.claude_dir = self.tmp / "dotfiles" / "claude" / ".claude"
        self.gate_file = self.claude_dir / "scripts" / "tools" / "merge_gate.py"
        self.gate_file.parent.mkdir(parents=True)
        self.gate_file.write_text("")
        (self.tmp / ".claude").symlink_to(self.claude_dir)
        self.lane_copy = self.tmp / "lane" / "claude" / ".claude" / "scripts" / "tools" / "merge_gate.py"
        self.lane_copy.parent.mkdir(parents=True)
        self.lane_copy.write_text("")

    def test_the_plain_form_of_the_main_checkout_passes(self):
        forms = (
            f"python3 {self.TRUSTED} /lane",
            f"python3 {self.TRUSTED} /lane --base master --remote origin",
            f"python3 {self.gate_file} /lane",
            f"cd /x && python3 {self.TRUSTED} /lane",
        )
        for form in forms:
            with self.subTest(form=form):
                self.assert_allowed(form)

    def test_every_other_form_is_denied(self):
        forms = (
            f"python3 {self.lane_copy} /lane",
            "python3 claude/.claude/scripts/tools/merge_gate.py /lane",
            "python3 $HOME/.claude/scripts/tools/merge_gate.py /lane",
            f"env A=1 python3 {self.TRUSTED} /lane",
            f"A=1 python3 {self.TRUSTED} /lane",
            f"timeout 600 python3 {self.TRUSTED} /lane",
            f"systemd-run --user --scope python3 {self.TRUSTED} /lane",
            f'bash -c "python3 {self.TRUSTED} /lane"',
            f'eval "python3 {self.TRUSTED} /lane"',
            f"xargs python3 {self.TRUSTED}",
            rf"find . -name x -exec python3 {self.TRUSTED} {{}} \;",
            "python3 -m merge_gate /lane",
            f"python3 -X dev {self.TRUSTED} /lane",
            f"/tmp/x/python3 {self.TRUSTED} /lane",
            f"python3 {self.TRUSTED} /lane\ngit push origin HEAD:feature",
            f"python3 {self.TRUSTED} /lane && git push origin HEAD:feature",
            f"python3 {self.TRUSTED} /lane || git push origin HEAD:feature",
            f"python3 {self.TRUSTED} /lane # note\ngit push origin HEAD:feature",
            f"python3 {self.TRUSTED} /lane & git push origin HEAD:feature",
            f"python3 {self.TRUSTED} /lane ; git push origin HEAD:feature",
            f'python3 {self.TRUSTED} "/lane"',
            f"python3 {self.TRUSTED} /lane > /tmp/log",
            f"python3 {self.TRUSTED} /lane | cat",
            f"echo hi && python3 {self.TRUSTED} /lane",
            f"cd $D && python3 {self.TRUSTED} /lane",
        )
        for form in forms:
            with self.subTest(form=form):
                self.assert_denied(form, self.DENIED)
        self.assert_denied(
            f"python3 {self.TRUSTED} '/lane",
            "[git-discipline-gate] command could not be parsed",
        )

    def test_a_missing_target_is_denied(self):
        self.gate_file.unlink()
        self.assert_denied(f"python3 {self.TRUSTED} /lane", self.DENIED)

    def test_a_coder_is_denied_the_allowed_form(self):
        self.assert_denied(
            f"python3 {self.TRUSTED} /lane",
            "[git-discipline-gate] merge_gate.py pushes to master; a coder never runs it.",
            agent_type="coder",
        )

    def test_a_mention_that_runs_nothing_passes(self):
        mentions = (
            "rg merge_gate.py claude",
            "cat claude/.claude/scripts/tools/merge_gate.py",
            "python3 tests/parallel_tests.py test_merge_gate.py",
        )
        for mention in mentions:
            with self.subTest(mention=mention):
                self.assert_allowed(mention)

    def test_a_direct_master_push_stays_denied(self):
        main = self.repo_on("feature")
        self.assert_denied(
            "git push origin HEAD:master", f"{DESTRUCTIVE_DENIED}a push that names main or master", cwd=main
        )


class PushChainedAndExpansionTest(GateCaseBase):
    def setUp(self):
        super().setUp()
        patched = unittest.mock.patch.dict(os.environ, {"HOME": str(self.tmp)})
        patched.start()
        self.addCleanup(patched.stop)
        self.repo = self.tmp / "repo"
        subprocess.run(["git", "init", "-q", "-b", "feature", str(self.repo)], check=True)
        write_and_commit(self.repo, "app.py", "v = 1\n", "base")
        git(self.repo, "update-ref", "refs/remotes/origin/master", "HEAD")

    def test_expanding_refspec_is_denied_in_main_checkout(self):
        for command in (
            "git push origin $(echo master)",
            "git push origin $BRANCH",
            'git push origin "$BRANCH"',
            "git push origin HEAD:$TARGET",
        ):
            with self.subTest(command=command):
                self.assert_denied(
                    command, "[git-discipline-gate] a push whose refspec holds a shell expansion", cwd=self.repo
                )
        self.assert_allowed("git push origin feature", cwd=self.repo)

    def test_quoted_and_process_substitutions_running_land_lane_or_merge_gate_are_denied(self):
        for script in ("~/.claude/scripts/tools/land_lane.py", "~/.claude/scripts/tools/merge_gate.py"):
            for command in (
                f'out="$(python3 {script} /x)"',
                f'echo "$(python3 {script} /x)"',
                f"cat <(python3 {script} /x)",
            ):
                with self.subTest(command=command):
                    self.assert_denied(command, "[git-discipline-gate]", cwd=self.repo)
        self.assert_allowed("diff <(git show HEAD:tools/merge_gate.py) y", cwd=self.repo)
        self.assert_allowed('echo "$(cat land_lane.py)"', cwd=self.repo)

    def test_pr_create_and_push_on_unreviewed_branch_are_quiet(self):
        write_and_commit(self.repo, "app.py", "v = 2\n", "unreviewed change")
        self.assert_allowed('gh pr create --title "t" --body "b"', cwd=self.repo)
        self.assert_allowed("git push origin feature", cwd=self.repo)


if __name__ == "__main__":
    unittest.main()
