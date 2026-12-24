"""Tests for tools/hillclimb_reads.py: moments and steering verbs."""

import json
import pathlib
import stat
import unittest

from hillclimb_reads_test_support import (
    LONG_LINE,
    SESSION,
    SUB_LINE,
    HillclimbReadsCase,
    assistant_row,
    user_row,
)


class HillclimbReadsMomentsSteeringTests(HillclimbReadsCase):
    def test_check_names_a_group_with_no_done_row_also_when_the_file_holds_a_mechanical_row(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        mechanical = {"record": "mechanical", "kind": "repeat", "harness": False, "line": "a printed line"}
        (self.run_dir(run) / "moments.jsonl").write_text(json.dumps(mechanical) + "\n")
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertIn("group t1: no moments list is saved", checked.stdout)

    def test_moments_refuses_a_quote_off_its_page_and_saves_nothing(self):
        run, _ = self.start()
        good = self.moment_line()
        lines = good + self.moment_line(quote="q" * 40)
        refused = self.run_script("moments", run, "t1", stdin=lines)
        self.assertEqual(refused.returncode, 1, refused.stdout)
        self.assertFalse((self.run_dir(run) / "moments.jsonl").exists())
        saved = self.run_script("moments", run, "t1", stdin=good)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        moments_file = self.run_dir(run) / "moments.jsonl"
        self.assertIn(LONG_LINE, moments_file.read_text())
        self.assertEqual(stat.S_IMODE(moments_file.stat().st_mode), 0o600)

    def moment_line(self, **changes):
        moment = {
            "kind": "repeat",
            "file": f"{SESSION}.jsonl",
            "page": 1,
            "row": 2,
            "times": "t",
            "target": "x",
            "what": "w",
            "quote": LONG_LINE,
            **changes,
        }
        return json.dumps(moment) + "\n"

    def test_a_run_moment_must_match_a_reader_moment_and_takes_no_page_or_done(self):
        run, _ = self.start()
        self.run_script("moments", run, "t1", stdin=self.moment_line())
        moments_file = self.run_dir(run) / "moments.jsonl"
        before = moments_file.read_text()
        for refused_line in (self.moment_line(page=None, quote="other " * 10), self.moment_line()):
            refused = self.run_script("moments", run, "run", stdin=refused_line)
            self.assertEqual(refused.returncode, 1, refused.stdout)
        with_done = self.run_script("moments", run, "run", "--done", stdin=self.moment_line(page=None))
        self.assertEqual(with_done.returncode, 1, with_done.stdout)
        self.assertEqual(moments_file.read_text(), before)
        accepted = self.run_script("moments", run, "run", stdin=self.moment_line(page=None))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(len(moments_file.read_text().splitlines()), 2)

    def test_a_moment_on_a_page_of_another_group_or_with_a_null_page_is_refused(self):
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub"), assistant_row(SUB_LINE)])
        run, _ = self.start()
        wrong_group = self.run_script("moments", run, "s1", stdin=self.moment_line())
        self.assertEqual(wrong_group.returncode, 1, wrong_group.stdout)
        self.assertIn("group t1", wrong_group.stderr + wrong_group.stdout)
        null_page = self.run_script("moments", run, "t1", stdin=self.moment_line(page=None))
        self.assertEqual(null_page.returncode, 1, null_page.stdout)
        self.assertFalse((self.run_dir(run) / "moments.jsonl").exists())

    def test_done_is_refused_while_the_group_has_an_unread_page(self):
        run, _ = self.start()
        refused = self.run_script("moments", run, "t1", "--done")
        self.assertEqual(refused.returncode, 1, refused.stdout)
        moments_file = self.run_dir(run) / "moments.jsonl"
        self.assertFalse(moments_file.exists() and moments_file.read_text().strip())

    def test_check_prints_the_moments_and_kinds_lines_and_refuses_a_corrupt_file(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        self.run_script("moments", run, "t1", "--done", stdin=self.moment_line())
        self.run_script("moments", run, "run", stdin=self.moment_line(page=None))
        moments_file = self.run_dir(run) / "moments.jsonl"
        for harness in (False, True):
            mechanical = {"record": "mechanical", "kind": "repeat", "harness": harness, "line": "a line"}
            with moments_file.open("a") as handle:
                handle.write(json.dumps(mechanical) + "\n")
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertIn(f"moments: {moments_file}: t1 1, run 1", checked.stdout)
        self.assertIn("kinds: repeat 2 (+1 mechanical); harness 1", checked.stdout)
        with moments_file.open("a") as handle:
            handle.write(json.dumps({"record": "bogus"}) + "\n")
        corrupt = self.run_script("check", run)
        self.assertNotEqual(corrupt.returncode, 0)
        self.assertIn(f"{moments_file} line 6", corrupt.stdout + corrupt.stderr)

    def test_check_lists_toolkit_steering_files_and_steering_holds_an_answer_for_each_long_one(self):
        home = pathlib.Path(self.tmp.name) / "home"
        skill_dir = home / "dotfiles" / "claude" / ".claude" / "skills" / "demo"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text("line\n" * 5)
        (home / "dotfiles" / "CLAUDE.md").write_text("line\n" * 160)
        agents_dir = home / "dotfiles" / "claude" / ".claude" / "agents"
        agents_dir.mkdir()
        (agents_dir / "demo.md").write_text("line\n" * 3)
        (home / "proj").mkdir()
        (home / "proj" / "CLAUDE.md").write_text("line\n" * 160)
        stamp = "2026-11-29T10:00:00.000Z"
        attachments = [
            {
                "type": "attachment",
                "timestamp": stamp,
                "attachment": {
                    "type": "invoked_skills",
                    "skills": [
                        {
                            "name": "demo",
                            "path": "userSettings:demo",
                            "content": f"Base directory for this skill: {skill_dir}\nbody",
                        }
                    ],
                },
            },
            {
                "type": "attachment",
                "timestamp": stamp,
                "attachment": {"type": "nested_memory", "path": str(home / "dotfiles-x" / "CLAUDE.md")},
            },
            {
                "type": "attachment",
                "timestamp": stamp,
                "attachment": {
                    "type": "instructions",
                    "files": [{"path": str(home / "proj" / "CLAUDE.md")}, {"path": str(agents_dir / "demo.md")}],
                },
            },
        ]
        env = {**self.env, "HOME": str(home)}
        run, _ = self.start([*attachments, user_row(LONG_LINE)])
        before_check = self.run_script("steering", run, env=env)
        self.assertEqual(before_check.returncode, 1, before_check.stdout)
        self.assertIn(f"check {run}", before_check.stderr + before_check.stdout)
        unread = self.run_script("check", run, env=env)
        self.assertEqual(unread.returncode, 1, unread.stdout)
        self.assertNotIn("steering files loaded", unread.stdout)
        self.assertFalse((self.run_dir(run) / "steering.json").exists())
        self.run_script("next", run, "t1", env=env)
        self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.save_done(run, env=env)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertIn("steering files loaded: 3, 1 over 150 lines", checked.stdout)
        self.assertIn(f"{agents_dir / 'demo.md'}: 3 lines", checked.stdout)
        self.assertIn(f"{home / 'dotfiles' / 'CLAUDE.md'}: 160 lines, OVER 150", checked.stdout)
        self.assertIn(f"{skill_dir / 'SKILL.md'}: 5 lines", checked.stdout)
        self.assertNotIn(str(home / "proj"), checked.stdout)
        target = str(home / "dotfiles" / "CLAUDE.md")
        short = self.run_script("steering", run, env=env)
        self.assertEqual(short.returncode, 1, short.stdout)
        self.assertIn("0 of 1 marked files answered", short.stdout)
        past_end = json.dumps({"file": target, "check_lines": [161], "no_op_lines": []})
        refused = self.run_script("steering", run, stdin=past_end + "\n", env=env)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("161", refused.stderr + refused.stdout)
        self.assertIn("160", refused.stderr + refused.stdout)
        still_short = self.run_script("steering", run, env=env)
        self.assertIn("0 of 1 marked files answered", still_short.stdout)
        answer = json.dumps({"file": target, "check_lines": [12, 40], "no_op_lines": [88]})
        saved = self.run_script("steering", run, stdin=answer + "\n", env=env)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertIn("1 of 1 marked files answered", saved.stdout)
        self.assertIn(f"{target}: check lines 12, 40; no-ops 88", saved.stdout)
        last_line = json.dumps({"file": target, "check_lines": [160], "no_op_lines": []})
        self.run_script("steering", run, stdin=last_line + "\n", env=env)
        (home / "dotfiles" / "CLAUDE.md").write_text("line\n" * 155)
        edited = self.run_script("steering", run, env=env)
        self.assertEqual(edited.returncode, 1, edited.stdout)
        self.assertIn("0 of 1 marked files answered", edited.stdout)

    def test_check_lists_the_agent_file_of_a_subagent_from_the_linked_claude_folder(self):
        home = pathlib.Path(self.tmp.name) / "home"
        claude_folder = home / "dotfiles" / "agent-toolkit" / "claude" / ".claude"
        (claude_folder / "agents").mkdir(parents=True)
        (claude_folder / "agents" / "demo.md").write_text("line\n" * 3)
        (home / ".claude").symlink_to(claude_folder)
        env = {**self.env, "HOME": str(home)}
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub"), assistant_row(SUB_LINE)])
        meta = self.project / SESSION / "subagents" / "agent-a1.meta.json"
        meta.write_text('{"agentType": "demo"}')
        run, _ = self.start()
        for group, quote in (("t1", LONG_LINE), ("s1", SUB_LINE)):
            self.run_script("next", run, group, env=env)
            self.run_script("next", run, group, "--quote", quote, env=env)
        self.save_done(run, "t1", "s1", env=env)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertIn(f"{claude_folder.resolve() / 'agents' / 'demo.md'}: 3 lines", checked.stdout)

    def test_check_counts_a_toolkit_worktree_file_in_the_checkout_the_claude_folder_links_to(self):
        home = pathlib.Path(self.tmp.name) / "home"
        checkout = home / "dotfiles" / "agent-toolkit"
        (checkout / "claude" / ".claude" / "scripts").mkdir(parents=True)
        (checkout / "tests").mkdir()
        for name in ("run.sh", "parallel_tests.py", "lint.sh"):
            (checkout / "tests" / name).write_text("")
        (checkout / "CLAUDE.md").write_text("line\n" * 3)
        (home / ".claude").symlink_to(checkout / "claude" / ".claude")
        row = {
            "type": "attachment",
            "timestamp": "2026-11-29T10:00:00.000Z",
            "attachment": {"type": "nested_memory", "path": str(home / "agent-toolkit-x" / "CLAUDE.md")},
        }
        env = {**self.env, "HOME": str(home)}
        run, _ = self.start([row, user_row(LONG_LINE)])
        self.run_script("next", run, "t1", env=env)
        self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.save_done(run, env=env)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertIn(f"{checkout.resolve() / 'CLAUDE.md'}: 3 lines", checked.stdout)

    def test_steering_refuses_a_partial_or_malformed_answer_and_saves_nothing(self):
        home = pathlib.Path(self.tmp.name) / "home"
        (home / "dotfiles").mkdir(parents=True)
        target = home / "dotfiles" / "CLAUDE.md"
        target.write_text("line\n" * 160)
        row = {
            "type": "attachment",
            "timestamp": "2026-11-29T10:00:00.000Z",
            "attachment": {"type": "nested_memory", "path": str(target)},
        }
        env = {**self.env, "HOME": str(home)}
        run, _ = self.start([row, user_row(LONG_LINE)])
        self.run_script("next", run, "t1", env=env)
        self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.save_done(run, env=env)
        self.run_script("check", run, env=env)
        good = {"file": str(target), "check_lines": [12]}
        refusals = {
            "unknown key": json.dumps({"file": str(target), "check_line": [12], "no_op_lines": [3]}),
            "file not text": json.dumps({"file": [str(target)], "none": True}),
            "none not boolean": json.dumps({"file": str(target), "none": "yes", "check_lines": [1]}),
            "file twice": json.dumps(good) + "\n" + json.dumps(good),
        }
        for name, stdin in refusals.items():
            with self.subTest(name):
                refused = self.run_script("steering", run, stdin=stdin + "\n", env=env)
                self.assertEqual(refused.returncode, 1, refused.stdout)
                self.assertNotIn("Traceback", refused.stderr)
        empty = self.run_script("steering", run, env=env)
        self.assertIn("0 of 1 marked files answered", empty.stdout)

    def test_a_moment_saved_twice_is_written_once(self):
        run, _ = self.start()
        self.run_script("moments", run, "t1", stdin=self.moment_line())
        self.run_script("moments", run, "t1", stdin=self.moment_line())
        moments_file = self.run_dir(run) / "moments.jsonl"
        self.assertEqual(len(moments_file.read_text().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
