"""Tests for refactor_flow.py simplify-prep and simplify-growth."""

import re
import unittest
from unittest import mock

from refactor_flow_test_support import RefactorFlowCase, load_script_module


class RefactorFlowSimplifyTest(RefactorFlowCase):
    # ----------------------------------------------------------- simplify-prep
    def test_simplify_prep_splits_over_25_files(self):
        for index in range(30):
            self.write(f"mod/f{index:02d}.py", "x = 1\n")
        self.git("add", "-A")
        first = self.flow("simplify-prep", "mod")
        self.assertIn("slice 1 of 2 (25 files)", first.stdout)
        self.assertIn("mod/f00.py", first.stdout)
        self.assertNotIn("mod/f29.py", first.stdout)
        second = self.flow("simplify-prep", "mod", "--slice", "2")
        self.assertIn("mod/f29.py", second.stdout)
        self.assertNotIn("mod/f00.py", second.stdout)
        out_of_range = self.flow("simplify-prep", "mod", "--slice", "3")
        self.assertEqual(out_of_range.returncode, 1)

    def test_simplify_prep_lists_tracked_and_untracked_files_of_a_target(self):
        self.write("mod/a.py", "x = 1\n")
        self.git("add", "-A")
        self.write("mod/b.py", "y = 2\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- mod/a.py", done.stdout)
        self.assertIn("- mod/b.py", done.stdout)

    def test_simplify_prep_lists_a_tracked_file_changed_in_the_work_tree_once(self):
        self.write("mod/a.py", "x = 1\n")
        self.git("add", "-A")
        self.write("mod/a.py", "x = 2\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("- mod/a.py"), 1)

    def test_simplify_prep_leaves_ignored_files_out(self):
        self.write(".gitignore", "*.log\n")
        self.write("mod/x.log", "noise\n")
        self.write("mod/a.py", "x = 1\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("mod/x.log", done.stdout)

    def test_simplify_prep_on_only_untracked_files_does_not_stop(self):
        self.write("mod/b.py", "y = 2\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("STOP:", done.stdout)
        self.assertIn("- mod/b.py", done.stdout)

    def test_simplify_prep_small_target_has_no_split_and_prompt_has_oracle(self):
        self.write("mod/a.py", "x = 1\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod")
        self.assertNotIn("split into", done.stdout)
        self.assertIn("oracle and magnitude floor", done.stdout)
        self.assertIn("do NOT read the files", done.stdout)

    # ------------------------------------------------ simplify: branch diff and --diff bound
    def simplify_prep_with_base(self, *prep_args):
        done = self.flow("simplify-prep", *prep_args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done

    def test_simplify_growth_stops_naming_the_files_that_grew_when_the_fix_adds_lines(self):
        self.branch_with({"mod/a.py": "x = 1\n", "mod/b.py": "y = 1\n"})
        prep = self.simplify_prep_with_base("mod")
        self.assertIn("Branch diff at prep", prep.stdout)
        self.write("mod/a.py", "x = 1\nx2 = 2\nx3 = 3\n")
        self.write("mod/c.py", "z = 1\n")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- at prep: 2 file(s) changed, 2 insertion(s)(+), 0 deletion(s)(-)", done.stdout)
        self.assertIn("- now:     3 file(s) changed, 5 insertion(s)(+), 0 deletion(s)(-)", done.stdout)
        last = self.last_line(done)
        self.assertTrue(last.startswith("STOP:"), done.stdout)
        self.assertIn("2 to 5", last)
        self.assertIn("mod/a.py (+2)", last)
        self.assertIn("mod/c.py (+1)", last)
        self.assertNotIn("mod/b.py", last)

    def test_simplify_growth_counts_work_uncommitted_at_prep_as_already_there(self):
        self.branch_with({"mod/a.py": "x = 1\n"})
        self.write("mod/a.py", "x = 1\nx2 = 2\n")
        self.write("mod/b.py", "y = 1\n")
        prep = self.simplify_prep_with_base("mod")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- at prep: 2 file(s) changed, 3 insertion(s)(+)", done.stdout)
        self.assertTrue(self.last_line(done).startswith("NEXT:"), done.stdout)

    def test_simplify_growth_stop_on_a_grown_diff_still_carries_the_review_step(self):
        self.branch_with({"mod/a.py": "x = 1\n"})
        prep = self.simplify_prep_with_base("mod")
        self.write("mod/a.py", "x = 1\nx2 = 2\nx3 = 3\n")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        last = self.last_line(done)
        self.assertTrue(last.startswith("STOP:"), done.stdout)
        self.assertIn("/review", last)

    def test_simplify_growth_passes_when_the_fix_deletes_lines(self):
        self.branch_with({"mod/a.py": "x = 1\nx2 = 2\nx3 = 3\n", "mod/b.py": "y = 1\n"})
        prep = self.simplify_prep_with_base("mod")
        self.write("mod/a.py", "x = 1\n")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- at prep: 2 file(s) changed, 4 insertion(s)(+)", done.stdout)
        self.assertIn("- now:     2 file(s) changed, 2 insertion(s)(+)", done.stdout)
        self.assertTrue(self.last_line(done).startswith("NEXT:"), done.stdout)

    def test_simplify_growth_passes_when_the_fix_moves_a_body_into_a_new_file(self):
        body = "".join(f"value_number_{number} = compute_the_value({number})\n" for number in range(30))
        self.write("mod/a.py", body)
        self.commit_all("base")
        self.branch_with({"mod/b.py": "y = 1\n"})
        prep = self.simplify_prep_with_base("mod")
        self.write("mod/moved.py", body)
        self.write("mod/a.py", "")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(self.last_line(done).startswith("NEXT:"), done.stdout)

    def test_simplify_growth_passes_when_the_fix_swaps_one_added_line_for_another(self):
        self.branch_with({"mod/a.py": "x = 1\nx2 = 2\n"})
        prep = self.simplify_prep_with_base("mod")
        self.write("mod/a.py", "x = 1\nx3 = 3\n")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- at prep: 1 file(s) changed, 2 insertion(s)(+)", done.stdout)
        self.assertIn("- now:     1 file(s) changed, 2 insertion(s)(+)", done.stdout)
        self.assertTrue(self.last_line(done).startswith("NEXT:"), done.stdout)

    def test_simplify_growth_with_a_before_tree_git_does_not_hold_exits_1_and_says_to_re_run_the_prep(self):
        self.branch_with({"mod/a.py": "x = 1\n"})
        merge_base = self.git("merge-base", "main", "HEAD").strip()
        done = self.flow("simplify-growth", "--merge-base", merge_base, "--before-tree", "0" * 40)
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("re-run simplify-prep", done.stderr)

    def test_simplify_growth_with_a_merge_base_that_is_not_a_commit_exits_1(self):
        self.branch_with({"mod/a.py": "x = 1\n"})
        prep = self.simplify_prep_with_base("mod")
        before_tree = self.growth_args(prep)[3]
        done = self.flow("simplify-growth", "--merge-base", "0" * 40, "--before-tree", before_tree)
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("is not a commit", done.stderr)

    def test_simplify_prep_diff_bounds_the_prompt_to_added_lines(self):
        self.write("mod/a.py", "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n")
        self.write("mod/z.py", "z = 1\nz2 = 2\nz3 = 3\n")
        self.commit_all("base")
        self.git("checkout", "-q", "-b", "feature")
        self.write("mod/a.py", "a = 1\nB = 2\nc = 3\nd = 4\nE = 5\nf = 6\n")
        self.write("mod/z.py", "z = 1\nz3 = 3\n")
        self.commit_all("edit")
        done = self.flow("simplify-prep", "mod", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("diff-scoped", done.stdout)
        self.assertNotIn("Pre-existing shape IS the target", done.stdout)
        self.assertIn("- mod/a.py (added lines: 2, 5-6)", done.stdout)
        self.assertNotIn("mod/z.py", done.stdout)
        self.assertIn("added lines since `main`", done.stdout)

    def test_simplify_prep_diff_lists_only_files_with_added_lines_and_whole_untracked_files(self):
        self.write("mod/a.py", "a = 1\n")
        self.commit_all("untouched by the branch")
        self.branch_with({"mod/b.py": "b = 1\nb2 = 2\nb3 = 3\n", "mod/c.py": "c = 1\n"})
        self.write("mod/d.py", "d = 1\n")
        done = self.flow("simplify-prep", "mod", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- mod/b.py (added lines: 1-3)", done.stdout)
        self.assertIn("- mod/c.py (added lines: 1)", done.stdout)
        self.assertIn("- mod/d.py (added lines: untracked, whole file)", done.stdout)
        self.assertNotIn("- mod/a.py", done.stdout)

    def test_simplify_prep_diff_stops_when_no_file_of_the_target_changed(self):
        self.branch_with({"mod/a.py": "a = 1\n"})
        self.write("quiet/q.py", "q = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        done = self.flow("simplify-prep", "quiet", "--diff", "HEAD")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP: `quiet` holds no file with a line added since `HEAD`", done.stdout)
        self.assertNotIn("dispatch prompt", done.stdout)

    def unrelated_commit(self):
        """Commit on an orphan branch, then return to main: `lone` shares no history with HEAD."""
        self.git("checkout", "-q", "--orphan", "lone")
        self.write("lone.py", "x = 1\n")
        self.commit_all("lone")
        self.git("checkout", "-q", "main")

    def test_simplify_prep_diff_names_its_own_flag_when_the_ref_shares_no_history(self):
        self.write("mod/a.py", "a = 1\n")
        self.unrelated_commit()
        done = self.flow("simplify-prep", "mod", "--diff", "lone")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP: lone and HEAD share no history", done.stdout)
        self.assertNotIn("--base", done.stdout)

    def test_simplify_prep_diff_skips_untracked_binary_files_and_symlinks(self):
        self.write("mod/a.py", "a = 1\n")
        self.commit_all("base")
        self.branch_with({"mod/b.py": "b = 1\n"})
        self.write_bytes("mod/bin.py", b"\x00\x01\x02")
        (self.repo / "mod" / "link.py").symlink_to("b.py")
        done = self.flow("simplify-prep", "mod", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- mod/b.py (added lines: 1)", done.stdout)
        self.assertNotIn("mod/bin.py", done.stdout)
        self.assertNotIn("mod/link.py", done.stdout)

    def test_simplify_growth_leaves_an_untracked_binary_out_of_the_now_count(self):
        self.branch_with({"mod/a.py": "a = 1\n"})
        prep = self.simplify_prep_with_base("mod")
        self.write_bytes("mod/bin.py", b"\x00\x01\x02")
        done = self.flow("simplify-growth", *self.growth_args(prep))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- now:     1 file(s) changed, 1 insertion(s)(+)", done.stdout)
        self.assertTrue(self.last_line(done).startswith("NEXT:"), done.stdout)

    def test_simplify_prep_diff_lists_an_uncommitted_edit_of_a_tracked_file(self):
        self.write("mod/a.py", "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\ng = 7\nh = 8\n")
        self.commit_all("base")
        self.git("checkout", "-q", "-b", "feature")
        self.write("mod/a.py", "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\nG = 7\nh = 8\n")
        done = self.flow("simplify-prep", "mod", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- mod/a.py (added lines: 7)", done.stdout)

    def test_simplify_prep_diff_lists_the_files_of_two_targets(self):
        self.write("other/o.py", "o = 1\n")
        self.commit_all("base")
        self.branch_with({"mod/a.py": "a = 1\n", "other/o.py": "o = 1\no2 = 2\n"})
        done = self.flow("simplify-prep", "mod", "other", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- mod/a.py (added lines: 1)", done.stdout)
        self.assertIn("- other/o.py (added lines: 2)", done.stdout)

    def test_simplify_prep_diff_stops_naming_the_target_with_no_added_lines_among_two(self):
        # Pins current behavior: one quiet target stops the whole prep.
        self.write("other/o.py", "o = 1\n")
        self.commit_all("base")
        self.branch_with({"mod/a.py": "a = 1\n"})
        done = self.flow("simplify-prep", "mod", "other", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP: `other` holds no file with a line added since `main`", done.stdout)

    def test_simplify_prep_diff_keeps_a_file_under_a_folder_named_b(self):
        self.write("b/z.py", "z = 1\n")
        self.commit_all("base")
        self.branch_with({"b/m.py": "m = 1\n"})
        done = self.flow("simplify-prep", "b", "--diff", "main")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("- b/m.py (added lines: 1)", done.stdout)

    def test_simplify_prep_without_a_base_still_prints_the_prompt_and_no_growth_check(self):
        self.write("mod/a.py", "a = 1\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Branch diff: not recorded", done.stdout)
        self.assertIn("no base found", done.stdout)
        self.assertNotIn("Growth check", done.stdout)
        self.assertIn("dispatch prompt", done.stdout)

    def test_simplify_prep_without_diff_survives_a_base_that_cannot_be_read(self):
        self.git("checkout", "-q", "--orphan", "lone")
        self.git("rm", "-rfq", "--cached", ".")
        self.write("mod/a.py", "a = 1\n")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Branch diff: not recorded", done.stdout)
        self.assertIn("dispatch prompt", done.stdout)

    def test_simplify_prep_diff_from_a_subfolder_matches_files_outside_the_cwd(self):
        self.branch_with({"mod/a.py": "a = 1\n", "sub/s.py": "s = 1\n"})
        done = self.flow("simplify-prep", "../mod", "--diff", "main", cwd=self.repo / "sub")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("added lines: 1", done.stdout)
        self.assertNotIn("holds no file with a line added", done.stdout)

    def test_simplify_prep_diff_refuses_a_ref_that_is_not_a_commit(self):
        self.write("mod/a.py", "a = 1\n")
        done = self.flow("simplify-prep", "mod", "--diff", "no-such-ref")
        self.assertEqual(done.returncode, 1)
        self.assertIn("--diff no-such-ref is not a commit", done.stderr)

    def test_simplify_prep_without_diff_keeps_the_whole_module_bound(self):
        self.branch_with({"mod/a.py": "a = 1\n"})
        done = self.flow("simplify-prep", "mod")
        self.assertIn("Pre-existing shape IS the target", done.stdout)
        self.assertNotIn("added lines:", done.stdout)

    def test_simplify_prep_slices_along_module_folders_and_drops_test_index_and_style_files(self):
        for module, count in (("a", 12), ("b", 12), ("c", 6)):
            for index in range(count):
                self.write(f"mod/{module}/f{index:02d}.py", "x = 1\n")
        self.write("mod/a/test_a.py", "x = 1\n")
        self.write("mod/b/index.ts", "x = 1\n")
        self.write("mod/c/theme.scss", "x {}\n")
        self.write("mod/__init__.py", "")
        self.git("add", "-A")
        listed = []
        outputs = []
        for number in ("1", "2"):
            done = self.flow("simplify-prep", "mod", "--slice", number)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("split into 2 slices", done.stdout)
            self.assertIn("1 test, 2 index, 1 style, 0 generated file(s)", done.stdout)
            self.assertIn("(30 source file(s))", done.stdout)
            outputs.append(done.stdout)
            listed.append(re.findall(r"^- (mod/\S+)$", done.stdout, re.M))
        self.assertIn("modules: mod/a, mod/b;", outputs[0])
        self.assertIn("modules: mod/c;", outputs[1])
        for name in ("test_a.py", "index.ts", "theme.scss", "__init__.py"):
            self.assertFalse(any(name in path for paths in listed for path in paths), name)
        self.assertEqual(sum(len(paths) for paths in listed), 30)
        for module in ("a", "b", "c"):
            self.assert_folder_whole(listed, f"mod/{module}/")
        self.assertEqual(self.flow("simplify-prep", "mod", "--slice", "3").returncode, 1)

    def test_simplify_prep_drops_generated_files_and_does_not_list_them(self):
        self.write("mod/a.py", "x = 1\n")
        self.write("mod/dist/bundle.js", "x = 1\n")
        self.write("mod/package-lock.json", "{}\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("0 test, 0 index, 0 style, 2 generated file(s)", done.stdout)
        self.assertIn("(1 source file(s))", done.stdout)
        self.assertNotIn("bundle.js", done.stdout)
        self.assertNotIn("package-lock.json", done.stdout)

    def test_simplify_prep_with_only_test_index_or_style_files_stops(self):
        self.write("mod/test_a.py", "x = 1\n")
        self.write("mod/index.js", "x = 1\n")
        self.write("mod/a.css", "x {}\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP:", done.stdout)
        self.assertIn("`mod`", done.stdout)
        self.assertIn("only test, index, style or generated files", done.stdout)
        self.assertIn("1 test, 1 index, 1 style, 0 generated", done.stdout)
        self.assertNotIn("dispatch prompt", done.stdout)

    def listed_slices(self, *targets):
        """The files each slice lists, for every slice of a simplify-prep call, in slice order."""
        slices = []
        number = 1
        while True:
            done = self.flow("simplify-prep", *targets, "--slice", str(number))
            if done.returncode != 0:
                return slices
            files = re.findall(r"^- (\S.*)$", done.stdout, re.M)
            self.assertLessEqual(len(files), 25, f"slice {number} is over the file limit")
            slices.append(files)
            number += 1

    def assert_folder_whole(self, slices, folder):
        holders = [files for files in slices if any(path.startswith(folder) for path in files)]
        self.assertEqual(len(holders), 1, f"{folder} was cut across slices")

    def test_simplify_plan_rejects_a_listed_file_outside_its_target(self):
        module = load_script_module()
        with self.assertRaises(module.simplify_flow.simplify_slices.SliceError) as caught:
            module.simplify_flow.simplify_slices.plan_slices([("mod", ["other/a.py"])], 25)
        self.assertIn("other/a.py", str(caught.exception))
        self.assertIn("mod", str(caught.exception))

    def test_simplify_prep_reports_a_file_outside_its_target_as_a_flow_error(self):
        module = load_script_module()
        opts = mock.Mock(slice=1)
        with self.assertRaises(module.RefactorFlowError) as caught:
            module.simplify_flow.simplify_report(opts, [("mod", ["other/a.py"])], str(self.repo), None, "", {})
        self.assertIn("simplify-prep:", str(caught.exception))
        self.assertIn("other/a.py", str(caught.exception))

    def test_simplify_prep_splits_an_over_limit_module_by_its_subfolders(self):
        for folder in ("x", "y"):
            for index in range(15):
                self.write(f"mod/big/{folder}/f{index:02d}.py", "x = 1\n")
        self.write("mod/loose.py", "x = 1\n")
        self.git("add", "-A")
        slices = self.listed_slices("mod")
        self.assertEqual(len(slices), 2)
        self.assert_folder_whole(slices, "mod/big/x/")
        self.assert_folder_whole(slices, "mod/big/y/")
        self.assertEqual(sum(files.count("mod/loose.py") for files in slices), 1)
        self.assertEqual(sum(len(files) for files in slices), 31)
        self.assertEqual(sorted(slices[0]), [f"mod/big/x/f{index:02d}.py" for index in range(15)])
        self.assertEqual(
            sorted(slices[1]), sorted([f"mod/big/y/f{index:02d}.py" for index in range(15)] + ["mod/loose.py"])
        )

    def test_simplify_prep_dot_target_keeps_module_folders_whole(self):
        for folder in ("a", "b"):
            for index in range(15):
                self.write(f"{folder}/f{index:02d}.py", "x = 1\n")
        self.git("add", "-A")
        slices = self.listed_slices(".")
        self.assertEqual(len(slices), 2)
        self.assert_folder_whole(slices, "a/")
        self.assert_folder_whole(slices, "b/")

    def test_simplify_prep_absolute_target_keeps_module_folders_whole(self):
        for folder in ("a", "b"):
            for index in range(15):
                self.write(f"mod/{folder}/f{index:02d}.py", "x = 1\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", str(self.repo / "mod"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("modules: mod/a;", done.stdout)
        self.assertEqual(len(re.findall(r"^- mod/a/", done.stdout, re.M)), 15)

    def test_simplify_prep_stops_on_a_target_outside_the_repo(self):
        outside = self.temp_root / "elsewhere"
        outside.mkdir()
        (outside / "a.py").write_text("x = 1\n")
        self.write("mod/a.py", "x = 1\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", str(outside))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("git ls-files failed", done.stderr)
        self.assertIn(str(outside), done.stderr)
        self.assertIn("outside repository", done.stderr)
        self.assertNotIn("dispatch prompt", done.stdout)

    def test_simplify_prep_counts_files_once_across_overlapping_folder_targets(self):
        for index in range(3):
            self.write(f"mod/a/f{index}.py", "x = 1\n")
        for index in range(2):
            self.write(f"mod/b/f{index}.py", "x = 1\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod", "mod/a")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("(5 source file(s))", done.stdout)
        self.assertEqual(done.stdout.count("- mod/a/f0.py"), 1)

    def test_simplify_prep_names_a_missing_target_in_a_multi_target_call(self):
        self.write("mod/a.py", "x = 1\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod", "ghost")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("STOP:", done.stdout)
        self.assertIn("ghost", done.stdout)
        self.assertNotIn("dispatch prompt", done.stdout)

    def test_simplify_prep_lists_non_ascii_and_spaced_files_and_dedupes_overlap(self):
        self.write("mod/café.py", "x = 1\n")
        self.write("mod/a b.py", "x = 1\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod", "mod/café.py")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("- mod/café.py"), 1)
        self.assertIn("- mod/a b.py", done.stdout)
        self.assertIn("(2 source file(s))", done.stdout)

    def test_sliced_simplify_prep_run_row_counts_only_the_slice_files(self):
        for index in range(30):
            self.write(f"mod/f{index:02d}.py", "x = 1\ny = 2\n")
        self.git("add", "-A")
        done = self.flow("simplify-prep", "mod", "--slice", "2")
        slice_files = [line for line in done.stdout.splitlines() if line.startswith("- mod/")]
        self.assertEqual(len(slice_files), 5)
        self.assertEqual(self.diff_loc(done), "10")


if __name__ == "__main__":
    unittest.main()
