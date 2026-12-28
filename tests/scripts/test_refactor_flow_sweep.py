"""Tests for refactor_flow.py clone pairs, diff sweep markers and audit-prep."""

import os
import re
import sys
import tempfile
import unittest

import fake_jscpd
from refactor_flow_test_support import JSCPD_REAL, RefactorFlowCase, load_script_module


class RefactorFlowSweepTest(RefactorFlowCase):
    # ----------------------------------------------- branch-prep clone pairs
    def clone_stub(self, pairs, exit_code=0):
        """A jscpd stand-in that writes a JSON report of `pairs` (two (name, start, end) sites each) into its
        --output folder and records its argv and cwd."""
        duplicates = [fake_jscpd.duplicate(first, second) for first, second in pairs]
        return {"REFACTOR_JSCPD_CMD": fake_jscpd.stub_command(self.temp_root, duplicates, exit_code)}

    def branch_with_old_sibling(self, line_count=6, edit=lambda body: body.replace("line 5", "edited 5")):
        """Main holds old_a.py and old_b.py of `line_count` lines; the branch rewrites old_a.py with `edit(body)`."""
        body = "".join(f"line {number}\n" for number in range(1, line_count + 1))
        self.write("old_a.py", body)
        self.write("old_b.py", body)
        self.commit_all("siblings")
        self.git("checkout", "-q", "-b", "feature")
        self.write("old_a.py", edit(body))
        self.commit_all("edit")

    def test_branch_prep_lists_a_clone_pair_that_touches_a_changed_line(self):
        self.branch_with_old_sibling()
        env = self.clone_stub([(("old_a.py", 4, 6), ("old_b.py", 4, 6))])
        done = self.flow("branch-prep", extra_env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- 1 clone pair(s) on changed lines; 1 listed", done.stdout)
        prompt = done.stdout.split("dispatch prompt", 1)[1]
        self.assertIn("Candidate clone pairs (jscpd):", prompt)
        self.assertIn("- old_a.py [4 - 6]", prompt)
        self.assertIn("- old_b.py [4 - 6]", prompt)
        call = (self.temp_root / "jscpd_call.txt").read_text()
        self.assertIn("--min-tokens 40", call)
        self.assertEqual(call.splitlines()[1], str(self.repo.resolve()))

    def test_branch_prep_drops_a_clone_pair_on_unchanged_lines(self):
        self.branch_with_old_sibling()
        env = self.clone_stub([(("old_a.py", 1, 3), ("old_b.py", 1, 3))])
        done = self.flow("branch-prep", extra_env=env)
        self.assertIn("- jscpd found no clone pair on changed lines", done.stdout)
        self.assertNotIn("Candidate clone pairs", done.stdout)

    def test_branch_prep_keeps_a_pair_whose_other_site_is_a_file_the_branch_did_not_touch(self):
        self.write("lib/shared.py", "def helper():\n    return 1\n")
        self.commit_all("shared")
        self.branch_with({"tool/helper.py": "def helper():\n    return 1\n"})
        env = self.clone_stub([(("tool/helper.py", 1, 2), ("lib/shared.py", 1, 2))])
        done = self.flow("branch-prep", extra_env=env)
        self.assertIn("- tool/helper.py [1 - 2]", done.stdout)
        self.assertIn("- lib/shared.py [1 - 2]", done.stdout)

    def test_branch_prep_counts_every_line_of_an_untracked_file_as_changed(self):
        self.write("lib/shared.py", "def helper():\n    return 1\n")
        self.commit_all("shared")
        self.git("checkout", "-q", "-b", "feature")
        self.write("tool/new.py", "def helper():\n    return 1\n")
        env = self.clone_stub([(("tool/new.py", 1, 2), ("lib/shared.py", 1, 2))])
        done = self.flow("branch-prep", extra_env=env)
        self.assertIn("- 1 clone pair(s) on changed lines", done.stdout)
        self.assertIn("- tool/new.py [1 - 2]", done.stdout)

    def test_branch_prep_survives_a_failing_detector(self):
        self.branch_with({"a.py": "x = 1\n"})
        env = self.clone_stub([], exit_code=3)
        done = self.flow("branch-prep", extra_env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- no mechanical detection — agent prior-art search only", done.stdout)
        self.assertEqual(self.last_line(done)[:5], "NEXT:")

    # ----------------------------------------------- branch-prep shape clones
    SHAPE_FIND = (
        "def find_by_key(items, wanted):\n    if not items:\n        return None\n"
        "    for item in items:\n        if item.id == wanted:\n            return item\n    return None\n"
    )
    SHAPE_COPY = (
        "def get_node_from_plan(plan_nodes, node_id):\n    if not plan_nodes:\n        return None\n"
        "    for node in plan_nodes:\n        if node.key == node_id:\n            return node\n"
        "    return None\n"
    )

    def test_branch_prep_lists_a_renamed_copy_of_an_existing_function(self):
        self.write("lib/finders.py", self.SHAPE_FIND)
        self.commit_all("finders")
        self.branch_with({"plan/nodes.py": self.SHAPE_COPY})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- 1 renamed-copy and 0 near-match pair(s) on changed functions", done.stdout)
        prompt = done.stdout.split("dispatch prompt", 1)[1]
        self.assertIn(
            "plan/nodes.py:1-7 get_node_from_plan(plan_nodes, node_id) ~ lib/finders.py:1-7 find_by_key(items, wanted)",
            prompt,
        )
        self.assertLess(prompt.index("Candidate shape clones"), prompt.index("NEXT:"))

    def test_branch_prep_with_head_skips_shape_clones_and_says_so(self):
        self.write("lib/finders.py", self.SHAPE_FIND)
        self.commit_all("finders")
        self.branch_with({"plan/nodes.py": self.SHAPE_COPY})
        done = self.flow("branch-prep", "--head", "feature")
        self.assertIn("- shape clones: clone detection reads the work tree only; skipped with --head", done.stdout)
        self.assertNotIn("Candidate shape clones", done.stdout)

    def test_branch_prep_with_head_skips_clone_detection_and_says_so(self):
        self.branch_with({"a.py": "x = 1\n"})
        env = self.clone_stub([(("a.py", 1, 1), ("b.py", 1, 1))])
        done = self.flow("branch-prep", "--head", "feature", extra_env=env)
        self.assertIn("clone detection reads the work tree only", done.stdout)
        self.assertFalse((self.temp_root / "jscpd_call.txt").exists())

    def test_branch_prep_cuts_the_clone_list_at_the_cap(self):
        self.write("lib/shared.py", "x = 1\n")
        self.commit_all("shared")
        self.branch_with({"new.py": "x = 1\n"})
        pairs = [(("new.py", 1, 1), ("lib/shared.py", 1, 1)) for _ in range(45)]
        done = self.flow("branch-prep", extra_env=self.clone_stub(pairs))
        self.assertIn("45 clone pair(s) on changed lines; 40 listed", done.stdout)
        self.assertIn("5 more pair(s) not listed", done.stdout)
        prompt = done.stdout.split("dispatch prompt", 1)[1]
        self.assertEqual(prompt.count("Clone found"), 40)

    def test_branch_prep_says_so_when_the_jscpd_report_does_not_parse(self):
        self.branch_with({"a.py": "x = 1\n"})
        stub_dir = self.temp_root / "misshapen"
        stub_dir.mkdir()
        command = fake_jscpd.stub_command(stub_dir, [], report_text='{"duplicates": [{"format": "python"}]}')
        done = self.flow("branch-prep", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- jscpd output did not parse: ", done.stdout)
        self.assertIn("jscpd-report.json", done.stdout)
        self.assertNotIn("found no clone pair", done.stdout)

    def test_branch_prep_drops_prose_format_pairs(self):
        self.branch_with_old_sibling()
        duplicates = [
            fake_jscpd.duplicate(("old_a.py", 4, 6), ("old_b.py", 4, 6), clone_format)
            for clone_format in ("markdown", "text", "txt")
        ]
        command = fake_jscpd.stub_command(self.temp_root, duplicates)
        done = self.flow("branch-prep", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertIn("- jscpd found no clone pair on changed lines", done.stdout)

    def test_branch_prep_counts_a_pair_whose_only_changed_line_is_the_last_or_first_line(self):
        self.branch_with_old_sibling(line_count=8)
        for first, last in ((3, 5), (5, 7)):
            with self.subTest(first=first, last=last):
                env = self.clone_stub([(("old_a.py", first, last), ("old_b.py", first, last))])
                done = self.flow("branch-prep", extra_env=env)
                self.assertIn("- 1 clone pair(s) on changed lines", done.stdout)

    def test_branch_prep_reads_a_second_hunk_and_ignores_deleted_lines(self):
        self.branch_with_old_sibling(
            line_count=20, edit=lambda body: body.replace("line 2\n", "").replace("line 18", "edited 18")
        )
        cases = [
            ("on the second hunk", (17, 19), "- 1 clone pair(s)"),
            ("on a deletion only", (1, 1), "found no clone pair"),
        ]
        for label, (first, last), expected in cases:
            with self.subTest(label):
                env = self.clone_stub([(("old_a.py", first, last), ("old_b.py", first, last))])
                done = self.flow("branch-prep", extra_env=env)
                self.assertIn(expected, done.stdout)

    def test_branch_prep_empty_diff_stops(self):
        self.git("checkout", "-q", "-b", "feature")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0)
        self.assertIn("is empty and no file is untracked", done.stdout)
        self.assertIn("STOP:", done.stdout)
        self.assertNotIn("dispatch prompt", done.stdout)

    def test_branch_prep_empty_diff_with_head_keeps_the_old_message(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("loose.py", "z = 3\n")
        done = self.flow("branch-prep", "--head", "feature")
        self.assertIn("main...feature` is empty (base", done.stdout)
        self.assertNotIn("untracked", done.stdout)
        self.assertIn("STOP: tell the user the branch diff is empty", done.stdout)

    def test_branch_prep_falls_back_to_master(self):
        self.git("branch", "-m", "main", "master")
        self.branch_with({"a.py": "x = 1\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("base `master`", done.stdout)

    def test_branch_prep_head_ref_leaves_checkout_alone(self):
        self.branch_with({"a.py": "x = 1\n"})
        self.git("checkout", "-q", "main")
        done = self.flow("branch-prep", "--head", "feature")
        self.assertIn("- a.py", done.stdout)
        self.assertEqual(self.git("branch", "--show-current").strip(), "main")

    def test_branch_prep_fails_loud_outside_repo_and_on_bad_ref(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        done = self.flow("branch-prep", cwd=outside.name)
        self.assertEqual(done.returncode, 1)
        self.assertIn("not inside a git repository", done.stderr)
        bad = self.flow("branch-prep", "--head", "nope")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("nope", bad.stderr)

    def test_branch_prep_marker_in_filename_header_is_not_a_match(self):
        self.branch_with({"TODO_notes.txt": "plain\n"})
        done = self.flow("branch-prep")
        self.assertIn("(0 match(es))", done.stdout)

    def test_branch_prep_added_line_that_looks_like_a_file_header_is_still_swept(self):
        self.branch_with({"a.py": "++ TODO in the added text\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("a.py:1 [marker]", done.stdout)

    def test_branch_prep_non_ascii_and_spaced_paths_are_listed_and_swept(self):
        self.branch_with({"café.py": "# TODO accent\n", "a b.py": "# TODO space\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- café.py", done.stdout)
        self.assertIn("- a b.py", done.stdout)
        self.assertIn("café.py:1 [marker]", done.stdout)
        self.assertIn("a b.py:1 [marker]", done.stdout)

    def test_branch_prep_sweeps_paths_git_c_quotes_even_with_quote_path_off(self):
        self.branch_with(
            {
                'q"uote.py': "# TODO quote\n",
                "back\\slash.py": "# TODO slash\n",
                "tab\tname.py": "# TODO tab\n",
                "plain.py": "# TODO plain\n",
            }
        )
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('q"uote.py:1 [marker]', done.stdout)
        self.assertIn("back\\slash.py:1 [marker]", done.stdout)
        self.assertIn("tab\tname.py:1 [marker]", done.stdout)
        self.assertIn("(4 match(es))", done.stdout)

    def test_branch_prep_sweep_flags_a_marker_word_and_never_an_identifier_that_holds_one(self):
        flagged = [
            "print(x)",
            "pprint(x)",
            "pprint.pprint(x)",
            "# TODO fix",
            "# FIXME",
            "# XXX",
            "# HACK: no",
            "# TODOs",
            "console.log(x)",
            "console.debug(x)",
            "debugger;",
            "binding.pry",
        ]
        unflagged = [
            "tree_fingerprint(x)",
            "context_fingerprint(x)",
            "self.print(x)",
            "TODOS_DIR = 1",
            "MY_TODO = 1",
            "FIXMES = 1",
            "XXXL = 1",
            "HACKATHON = 1",
            "myconsole.log(x)",
            "console.logger(x)",
            "mydebugger = 1",
            "debuggers = 1",
            "binding.pryer = 1",
        ]
        lines = [f"v{number} = 0  {text}" for number, text in enumerate([*flagged, *unflagged], 1)]
        self.branch_with({"a.py": "\n".join(lines) + "\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        marked = set(re.findall(r"a\.py:(\d+) \[marker\]", done.stdout))
        self.assertEqual(marked, {str(number) for number in range(1, len(flagged) + 1)})

    def test_branch_prep_sweep_ignores_a_marker_inside_a_string_and_keeps_a_bare_statement(self):
        body = (
            'message = "call print(x) later"\n'
            'other = "TODO in a string"\n'
            'doc = """\nprint(x)\nTODO inside\n"""\n'
            "print(value)\n"
            'name = "ok"  # TODO real\n'
        )
        self.branch_with({"a.py": body})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        marked = set(re.findall(r"a\.py:(\d+) \[marker\]", done.stdout))
        self.assertEqual(marked, {"7", "8"})

    def test_branch_prep_sweep_skips_print_in_a_cli_script_but_keeps_todo_and_library_prints(self):
        cli = (
            "import argparse\n\ndef main():\n    print('report')\n    # TODO tidy\n\n"
            "if __name__ == '__main__':\n    main()\n"
        )
        self.branch_with({"cli.py": cli, "lib.py": "def f():\n    print('debug')\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("cli.py:4 [marker]", done.stdout)
        self.assertIn("cli.py:5 [marker]", done.stdout)
        self.assertIn("lib.py:2 [marker]", done.stdout)

    def test_branch_prep_sweep_silences_print_for_each_cli_trigger_alone_and_not_for_lookalikes(self):
        cases = [
            ("import argparse\n", True),
            ("from argparse import ArgumentParser\n", True),
            ("def main():\n    pass\n", True),
            ("async def main():\n    pass\n", True),
            ("if __name__ == '__main__':\n    pass\n", True),
            ("def main_helper():\n    pass\n", False),
            ("class A:\n    def main(self):\n        pass\n", False),
            ("def f():\n    import argparse\n", False),
            ("if True:\n    if __name__ == '__main__':\n        pass\n", False),
        ]
        files = {f"c{index}.py": header + "print('x')\n" for index, (header, _silenced) in enumerate(cases)}
        self.branch_with(files)
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        for index, (header, silenced) in enumerate(cases):
            with self.subTest(header=header):
                reported = re.search(rf"c{index}\.py:\d+ \[marker\] print", done.stdout) is not None
                self.assertEqual(reported, not silenced, done.stdout)

    def test_branch_prep_sweep_never_silences_print_in_a_non_python_file(self):
        self.branch_with({"a.js": "import argparse\nprint(x)\n"})
        done = self.flow("branch-prep")
        self.assertIn("a.js:2 [marker]", done.stdout)

    def test_branch_prep_sweep_ignores_a_cli_fixture_string_and_string_data_comments(self):
        body = 'FIXTURE = """\nif __name__ == "__main__":\n# import os\n"""\nprint("debug")\n'
        self.branch_with({"t.py": body})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("t.py:5 [marker]", done.stdout)
        self.assertNotIn("commented-out code", done.stdout)

    def test_branch_prep_sweep_ignores_markers_in_an_untracked_file_string_data(self):
        self.branch_with({"a.py": "x = 1\n"})
        self.write("u.py", 's = "print(x)"\ndoc = """\nTODO\n# import os\n"""\n')
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Mechanical sweep (0 match(es))", done.stdout)
        self.assertNotIn("u.py:", done.stdout.split("Mechanical sweep", 1)[-1])

    def test_branch_prep_sweep_survives_a_dangling_symlink_and_a_gitlink(self):
        self.git("checkout", "-q", "-b", "feature")
        (self.repo / "dangling").symlink_to("TODO-missing-target")
        self.git("update-index", "--add", "--cacheinfo", "160000," + "a" * 40 + ",sub")
        self.commit_all("links")
        for head_args in ([], ["--head", "feature"]):
            with self.subTest(head_args=head_args):
                done = self.flow("branch-prep", *head_args)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("dangling:1 [marker] TODO-missing-target", done.stdout)

    def test_branch_prep_sweep_survives_a_symlink_to_a_directory(self):
        self.git("checkout", "-q", "-b", "feature")
        (self.repo / "TODO-dir").mkdir()
        self.write("TODO-dir/f.py", "x = 1\n")
        (self.repo / "linked").symlink_to("TODO-dir")
        self.commit_all("dir link")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("linked:1 [marker] TODO-dir", done.stdout)

    def test_post_image_reader_raises_on_an_unreadable_work_tree_file(self):
        # Called directly: `git diff` itself fails first on an unreadable file, so the flow never reaches the reader.
        self.write("a.py", "# TODO tidy\n")
        unreadable = self.repo / "a.py"
        unreadable.chmod(0)
        self.addCleanup(unreadable.chmod, 0o644)
        if os.access(unreadable, os.R_OK):
            self.skipTest("file permissions do not stop this user from reading")
        module = load_script_module()
        read_post_image = module.post_image_reader(str(self.repo), None)
        with self.assertRaisesRegex(module.RefactorFlowError, "cannot read .*a.py for the sweep"):
            read_post_image("a.py")

    def test_post_image_reader_in_head_mode_raises_for_a_path_missing_at_head(self):
        self.branch_with({"a.py": "# TODO tidy\n"})
        module = load_script_module()
        previous_directory = os.getcwd()
        self.addCleanup(os.chdir, previous_directory)
        os.chdir(self.repo)
        read_post_image = module.post_image_reader(str(self.repo), "feature")
        with self.assertRaises(module.RefactorFlowError) as raised:
            read_post_image("missing.py")
        self.assertIn("feature:missing.py", str(raised.exception))

    def test_branch_prep_stops_when_the_file_read_differs_from_the_diff(self):
        self.git("config", "filter.swap.clean", "tr y x")
        self.git("config", "filter.swap.smudge", "tr x y")
        self.git("checkout", "-q", "-b", "feature")
        self.write(".gitattributes", "*.py filter=swap\n")
        self.write("a.py", "# TODO fix\n")
        self.commit_all("work")
        (self.repo / "a.py").unlink()
        self.git("checkout", "--", "a.py")
        done = self.flow("branch-prep")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("the sweep cannot trust the file it read: a.py:1 differs", done.stderr)

    def test_branch_prep_head_mode_reads_the_post_image_at_head(self):
        self.branch_with({"a.py": "s = 'print(x)'\nprint(y)\n"})
        self.write("a.py", "unrelated = 1\n")
        done = self.flow("branch-prep", "--head", "feature")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("a.py:1 [marker]", done.stdout)
        self.assertIn("a.py:2 [marker]", done.stdout)

    def test_branch_prep_sweeps_a_whole_line_that_holds_a_form_feed_or_lone_carriage_return(self):
        self.branch_with({"a.py": "page = 1\x0c# TODO after the feed\nkept = 2\rprint('after the return')\n"})
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("a.py:1 [marker] page = 1\x0c# TODO after the feed", done.stdout)
        # The flow's stdout is read in text mode, which turns the carriage return into a newline.
        self.assertIn("a.py:2 [marker] kept = 2\nprint('after the return')", done.stdout)

    def test_branch_prep_survives_user_git_config(self):
        config = self.temp_root / "gitconfig"
        config.write_text(
            "[diff]\n\tnoprefix = true\n\texternal = /bin/false\n[core]\n\tquotePath = true\n"
            '[color]\n\tui = always\n[diff "one"]\n\ttextconv = /bin/echo\n'
        )
        self.branch_with({"café.py": "# TODO accent\n", "a.py": "# TODO plain\n", ".gitattributes": "*.py diff=one\n"})
        done = self.flow("branch-prep", extra_env={"GIT_CONFIG_GLOBAL": str(config)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("(2 match(es))", done.stdout)
        self.assertIn("café.py:1 [marker]", done.stdout)

    def test_branch_prep_labels_deleted_renamed_and_binary_files(self):
        self.write("old.py", "old = 1\n")
        self.commit_all("add old")
        self.git("checkout", "-q", "-b", "feature")
        self.git("rm", "-q", "old.py")
        self.git("mv", "README.md", "NOTES.md")
        self.write_bytes("blob.dat", b"\x00\x01\n\n\n")
        self.commit_all("work")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- old.py (deleted)", done.stdout)
        self.assertIn("- NOTES.md (renamed from README.md)", done.stdout)
        self.assertIn("- blob.dat (binary)", done.stdout)

    def test_branch_prep_orphan_branch_stops_with_no_shared_history(self):
        self.git("checkout", "-q", "--orphan", "lone")
        self.write("a.py", "x = 1\n")
        self.commit_all("lone")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP:", done.stdout)
        self.assertIn("share no history", done.stdout)
        self.assertIn("--base", done.stdout)

    def test_branch_prep_stale_local_main_does_not_pull_teammate_code_into_scope(self):
        origin = self.temp_root / "origin.git"
        self.git("init", "-q", "--bare", "-b", "main", str(origin), cwd=self.temp_root)
        self.git("remote", "add", "origin", str(origin))
        self.git("push", "-q", "-u", "origin", "main")
        self.git("remote", "set-head", "origin", "main")
        mate = self.temp_root / "mate"
        self.git("clone", "-q", str(origin), str(mate), cwd=self.temp_root)
        (mate / "teammate.py").write_text("t = 1\n")
        self.git("add", "-A", cwd=mate)
        self.git("commit", "-q", "-m", "teammate", cwd=mate)
        self.git("push", "-q", "origin", "main", cwd=mate)
        self.branch_with({"a.py": "x = 1\n"})
        self.git("fetch", "-q", "origin")
        self.git("merge", "-q", "--no-edit", "origin/main")
        done = self.flow("branch-prep")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("base `origin/main`", done.stdout)
        self.assertIn("- a.py", done.stdout)
        self.assertNotIn("teammate.py", done.stdout)

    def test_branch_prep_upstream_beats_main(self):
        self.git("branch", "develop")
        self.git("checkout", "-q", "develop")
        self.write("dev.py", "d = 1\n")
        self.commit_all("develop work")
        self.git("checkout", "-q", "-b", "feature")
        self.git("branch", "--set-upstream-to=develop")
        self.write("a.py", "x = 1\n")
        self.commit_all("work")
        done = self.flow("branch-prep")
        self.assertIn("base `develop` from upstream", done.stdout)
        self.assertNotIn("dev.py", done.stdout)

    def test_branch_prep_from_subdirectory_lists_root_relative_paths(self):
        self.branch_with({"pkg/a.py": "# TODO here\n"})
        done = self.flow("branch-prep", cwd=self.repo / "pkg")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- pkg/a.py", done.stdout)
        self.assertIn("pkg/a.py:1 [marker]", done.stdout)

    # -------------------------------------------------------------- audit-prep
    def test_audit_prep_lists_real_jscpd_clones_inside_the_prompt_with_target_prefixed_paths(self):
        self.write("src/a.js", "x = 1\n")
        self.write("src/sub dir/b copy.js", "x = 1\n")
        self.git("add", "-A")
        command = fake_jscpd.stub_command(self.temp_root, JSCPD_REAL)
        done = self.flow("audit-prep", "src", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertEqual(done.returncode, 0, done.stderr)
        prompt = done.stdout.split("dispatch prompt", 1)[1]
        self.assertIn("Clone found (javascript)", prompt)
        self.assertIn("- src/a.js [1 - 48]", prompt)
        self.assertIn("- src/sub dir/b copy.js [1 - 48]", prompt)
        self.assertNotIn("jscpd output above", done.stdout)
        self.assertIn("anti-churn line", prompt)
        self.assertEqual(self.last_line(done)[:5], "NEXT:")

    def test_audit_prep_detector_failure_is_a_note_not_a_stop(self):
        self.write("src/a.py", "x = 1\n")
        self.git("add", "-A")
        failing = self.temp_root / "fail_stub.py"
        failing.write_text("import sys\nsys.exit(3)\n")
        done = self.flow("audit-prep", "src", extra_env={"REFACTOR_JSCPD_CMD": f"{sys.executable} {failing}"})
        self.assertEqual(done.returncode, 0)
        self.assertIn("no mechanical detection — agent prior-art search only", done.stdout)
        self.assertNotIn("anti-churn line", done.stdout)

    def test_audit_prep_says_jscpd_found_no_clone_pairs(self):
        self.write("src/a.py", "x = 1\n")
        self.git("add", "-A")
        command = fake_jscpd.stub_command(self.temp_root, [])
        done = self.flow("audit-prep", "src", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- jscpd ran and found no clone pairs", done.stdout)

    def test_audit_prep_reports_a_misshapen_report_as_not_parsed(self):
        self.write("src/a.py", "x = 1\n")
        self.git("add", "-A")
        command = fake_jscpd.stub_command(self.temp_root, [], report_text='{"duplicates": 5}')
        done = self.flow("audit-prep", "src", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("jscpd output did not parse", done.stdout)
        self.assertNotIn("found no clone pairs", done.stdout)

    def test_audit_prep_cuts_the_clone_list_at_a_pair_boundary_and_counts_the_rest(self):
        self.write("src/a.js", "x = 1\n")
        self.git("add", "-A")
        duplicates = [fake_jscpd.duplicate((f"a{i}.js", 1, 5), (f"b{i}.js", 1, 5), "javascript") for i in range(55)]
        command = fake_jscpd.stub_command(self.temp_root, duplicates)
        done = self.flow("audit-prep", "src", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("55 clone pair(s); 40 listed", done.stdout)
        self.assertEqual(done.stdout.count("Clone found"), 40)
        self.assertEqual(done.stdout.count("- src/a"), 40)
        self.assertEqual(done.stdout.count("- src/b"), 40)
        self.assertIn("15 more pair(s) not listed", done.stdout)

    def test_audit_prep_splits_the_detector_command_like_a_shell(self):
        self.write("src/a.js", "x = 1\n")
        self.git("add", "-A")
        spaced_dir = self.temp_root / "dir with space"
        spaced_dir.mkdir()
        command = fake_jscpd.stub_command(spaced_dir, JSCPD_REAL)
        done = self.flow("audit-prep", "src", extra_env={"REFACTOR_JSCPD_CMD": command})
        self.assertIn("1 clone pair(s)", done.stdout)

    def test_helpers_lists_a_helper_copied_from_one_test_file_into_another(self):
        helper = "def make_user(name):\n    user = {'name': name, 'active': True}\n    return user\n"
        self.write("tests/test_first.py", helper)
        self.commit_all("first")
        self.write("tests/test_second.py", helper)

        done = self.flow("helpers", "--", "tests/test_second.py", extra_env=self.clone_stub([]))

        self.assertIn("tests/test_first.py:1 make_user", done.stdout)

    def test_helpers_names_every_file_a_copied_helper_stands_in(self):
        helper = "def make_user(name):\n    user = {'name': name, 'active': True}\n    return user\n"
        self.write("tests/test_first.py", helper)
        self.write("tests/test_second.py", helper)
        self.commit_all("two copies")
        self.write("tests/test_third.py", helper)

        done = self.flow("helpers", "--", "tests/test_third.py", extra_env=self.clone_stub([]))

        self.assertIn("tests/test_first.py:1 make_user", done.stdout)
        self.assertIn("tests/test_second.py:1 make_user", done.stdout)

    def test_audit_prep_untracked_target_stops(self):
        done = self.flow("audit-prep", "nothing-here")
        self.assertEqual(done.returncode, 0)
        self.assertIn("STOP:", done.stdout)


if __name__ == "__main__":
    unittest.main()
