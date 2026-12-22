"""Tests for tools/hillclimb_reads.py: list, show, next, quote, state and output."""

import contextlib
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import unittest
from unittest import mock

from hillclimb_reads_test_support import (
    BENCH,
    EARLY,
    LANE_ONE,
    LANE_TWO,
    LONG_LINE,
    OTHER,
    SCRIPT,
    SESSION,
    SESSION_ENV,
    HillclimbReadsCase,
    assistant_row,
    call_row,
    child_rows,
    lane_row,
    load_script_module,
    result_row,
    stamp_at,
    user_row,
)


class HillclimbReadsTests(HillclimbReadsCase):
    # ---- list -----------------------------------------------------------------------------------------------------

    def test_list_names_each_transcript_with_its_line_and_group(self):
        self.write(f"{SESSION}/subagents/agent-a2.jsonl", [user_row("sub2")])
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub"), assistant_row("done")])
        (self.project / SESSION / "subagents" / "agent-a1.meta.json").write_text('{"agentType": "coder"}')
        result = self.start()[1]
        first, last = "2026-11-29T10:00:00\\.000Z", "2026-11-29T10:00:01\\.000Z"
        expected = [
            rf"^\d+\. {SESSION} {SESSION}\.jsonl top-level {first} \.\. {last} 138 chars 1 pages group t1$",
            rf"^\d+\. \S+ agent-a1\.jsonl coder {first} \.\. {last} \d+ chars 1 pages group s1$",
            rf"^\d+\. \S+ agent-a2\.jsonl unknown agent type {first} \.\. {first} \d+ chars 1 pages group s1$",
            r"^transcripts: 3$",
            r"^group t1: 1 pages, items 1$",
            r"^group s1: 2 pages, items 2$",
        ]
        for pattern in expected:
            self.assertRegex(result.stdout, re.compile(pattern, re.MULTILINE))
        self.assertLess(
            result.stdout.index("agent-a1.jsonl"),
            result.stdout.index("agent-a2.jsonl"),
            "subagents are listed in path order, not write order",
        )

    def test_list_without_session_stops(self):
        result = self.run_script("list")
        self.assertEqual(result.returncode, 1)
        self.assertIn("CLAUDE_CODE_SESSION_ID", result.stderr)

    def test_list_unknown_session_stops(self):
        result = self.run_script("list", OTHER)
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"session {OTHER} has no transcript under", result.stderr)

    def test_current_session_records_until(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        env = {**self.env, SESSION_ENV: SESSION}
        result = self.run_script("list", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        until_line = (
            r"^--until \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z "
            r"\(the time of the first list; this run never reads its own readers\)$"
        )
        self.assertRegex(result.stdout, re.compile(until_line, re.MULTILINE))
        saved = json.loads((self.run_dir(result.stdout.split()[1]) / "run.json").read_text())
        self.assertTrue(saved["until_recorded"])
        self.assertIsNotNone(saved["until_epoch"])
        explicit = self.run_script("list", SESSION)
        self.assertNotIn("--until", explicit.stdout)

    def test_list_with_no_id_and_no_lane_reads_this_session_alone(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello", EARLY), call_row("ls")])
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub")])
        self.write(f"{OTHER}.jsonl", [user_row("unrelated")])
        self.write(f"{BENCH}.jsonl", child_rows(SESSION))
        result = self.run_script("list", env={**self.env, SESSION_ENV: SESSION})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, re.compile(r"^transcripts: 2$", re.MULTILINE))
        self.assertIn("agent-a1.jsonl", result.stdout)
        self.assertNotIn(OTHER, result.stdout)
        self.assertNotIn(BENCH, result.stdout)
        checked = self.run_script("check", result.stdout.split()[1])
        self.assertIn("bench children not read: 1,", checked.stdout)

    def test_list_with_no_id_adds_each_lane_session_and_names_a_lane_with_no_session(self):
        calls = [
            call_row("herdr-worktree fix/one --prompt 'go'"),
            call_row("herdr-worktree fix/two"),
            call_row("herdr-worktree fix/gone"),
        ]
        self.write(f"{SESSION}.jsonl", [user_row("hello", EARLY), *calls])
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub")])
        self.write(f"{LANE_ONE}.jsonl", [lane_row("fix/one")])
        self.write(f"{LANE_TWO}.jsonl", [lane_row("fix/two")])
        self.write(f"{OTHER}.jsonl", [lane_row("fix/other")])
        self.write(f"{BENCH}.jsonl", child_rows(SESSION))
        result = self.run_script("list", env={**self.env, SESSION_ENV: SESSION})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, re.compile(r"^transcripts: 4$", re.MULTILINE))
        for lane in (LANE_ONE, LANE_TWO):
            self.assertRegex(result.stdout, re.compile(rf"^\d+\. {lane} {lane}\.jsonl top-level ", re.MULTILINE))
        self.assertIn("agent-a1.jsonl", result.stdout)
        self.assertNotIn(OTHER, result.stdout)
        self.assertNotIn(BENCH, result.stdout)
        self.assertRegex(result.stdout, re.compile(r"^note: lane branch fix/gone: no session found$", re.MULTILINE))
        checked = self.run_script("check", result.stdout.split()[1])
        self.assertIn("bench children not read: 1,", checked.stdout)

    def test_list_prints_a_note_naming_a_session_whose_old_copy_the_lane_search_skipped(self):
        old = self.write(f"{SESSION}.jsonl", [call_row("herdr-worktree fix/one")])
        os.utime(old, (1, 1))
        live_project = self.config / "projects" / "-other"
        self.write(f"{SESSION}.jsonl", [assistant_row(LONG_LINE)], project=live_project)
        self.write(f"{LANE_ONE}.jsonl", [lane_row("fix/one")])
        result = self.run_script("list", "--since", "2026-11-29T10:00:00Z", env={**self.env, SESSION_ENV: SESSION})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(
            result.stdout,
            re.compile(
                rf"^note: session {SESSION} has a transcript last written "
                r"before the window that is not read",
                re.MULTILINE,
            ),
        )

    def test_since_leaves_rows_out(self):
        rows = [user_row("early", "2026-11-29T09:00:00.000Z"), assistant_row(LONG_LINE, "2026-11-29T11:00:00.000Z")]
        result = self.start(rows, "--since", "2026-11-29T10:00:00Z")[1]
        self.assertRegex(result.stdout, re.compile(r"^left out: outside window: 1 rows, \d+ bytes$", re.MULTILINE))
        self.assertIn("2026-11-29T11:00:00.000Z .. 2026-11-29T11:00:00.000Z", result.stdout)

    def test_until_leaves_later_rows_out(self):
        rows = [user_row("early", "2026-11-29T09:00:00.000Z"), assistant_row(LONG_LINE, "2026-11-29T12:00:00.000Z")]
        result = self.start(rows, "--until", "2026-11-29T10:00:00Z")[1]
        self.assertRegex(result.stdout, re.compile(r"^left out: outside window: 1 rows, \d+ bytes$", re.MULTILINE))
        self.assertIn("2026-11-29T09:00:00.000Z .. 2026-11-29T09:00:00.000Z", result.stdout)
        self.assertNotIn("the time of the first list", result.stdout)

    def test_bound_with_no_offset_stops(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        result = self.run_script("list", SESSION, "--since", "2026-11-29T10:00:00")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--since '2026-11-29T10:00:00'", result.stderr)
        self.assertIn("give a time with an offset", result.stderr)

    def test_list_run_reprints_the_run_and_adds_what_appeared(self):
        run, first = self.start()
        self.write(f"{SESSION}/subagents/agent-late.jsonl", [user_row("late")])
        again = self.run_script("list", "--run", run)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertRegex(again.stdout, re.compile(rf"^run {run}$", re.MULTILINE))
        self.assertIn("transcripts: 1\n", first.stdout)
        self.assertIn("transcripts: 2\n", again.stdout)
        self.assertRegex(again.stdout, re.compile(r"agent-late\.jsonl unknown agent type .* group s1$", re.MULTILINE))

    def test_list_run_takes_no_other_arguments(self):
        run, _ = self.start()
        result = self.run_script("list", "--run", run, SESSION)
        self.assertEqual(result.returncode, 2)
        self.assertIn("`list --run` takes no session ids, --since or --until", result.stderr)

    def test_subagent_pages_pack_into_groups_of_at_most_four_pages(self):
        # Packing follows the first row time, not the file name: agent-c started first, agent-a last.
        for number, letter in enumerate("cba", 1):
            self.write(f"{SESSION}/subagents/agent-{letter}.jsonl", [user_row(letter * 60000, stamp_at(number))])
        result = self.start()[1]
        expected = [
            r"^group s1: 4 pages, items 1$",
            r"^group s2: 4 pages, items 1$",
            r"^group s3: 4 pages, items 1$",
            r"agent-c\.jsonl unknown agent type .* group s1$",
            r"agent-b\.jsonl unknown agent type .* group s2$",
            r"agent-a\.jsonl unknown agent type .* group s3$",
        ]
        for pattern in expected:
            self.assertRegex(result.stdout, re.compile(pattern, re.MULTILINE))

    def test_page_one_prints_the_left_out_line_and_no_other_page_does(self):
        rows = [user_row("early", "2026-11-29T09:00:00.000Z"), *self.big_rows()]
        run, listed = self.start(rows, "--since", "2026-11-29T10:00:00Z")
        total = self.page_total(listed)
        self.assertGreater(total, 1)
        first = self.run_script("show", run, f"{SESSION}.jsonl", "1").stdout
        second = self.run_script("show", run, f"{SESSION}.jsonl", "2").stdout
        left_out = r"^left out: \d+ kinds, \d+ rows, \d+ bytes; list gives each kind$"
        self.assertRegex(first, re.compile(left_out, re.MULTILINE))
        self.assertNotIn("left out:", second)

    def test_agent_type_with_escape_and_lone_surrogate_prints_escaped(self):
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub")])
        meta = self.project / SESSION / "subagents" / "agent-a1.meta.json"
        meta.write_text(json.dumps({"agentType": "x\x1b[31m\udc80"}))
        run, result = self.start()
        self.assertIn("agent-a1.jsonl x\\x1b[31m\\udc80 ", result.stdout)
        self.assertNotIn("\x1b", result.stdout)
        checked = self.run_script("check", run)
        self.assertIn("agent-a1.jsonl (x\\x1b[31m\\udc80): unread pages 1 (group s1): not printed", checked.stdout)
        self.assertNotIn("\x1b", checked.stdout)

    def test_stored_file_no_row_names_is_its_own_item_in_each_project_folder(self):
        first = self.project / SESSION / "tool-results" / "orphan.txt"
        second = self.config / "projects" / "-proj2" / SESSION / "tool-results" / "orphan.txt"
        for file, text in ((first, "one text"), (second, "two text")):
            file.parent.mkdir(parents=True)
            file.write_text(text)
        run, result = self.start()
        for project in ("-proj", "-proj2"):
            line = rf"stored:{project}/{SESSION}/orphan\.txt stored result"
            self.assertRegex(result.stdout, re.compile(line))
        page = self.run_script("show", run, f"stored:-proj2/{SESSION}/orphan.txt", "1")
        self.assertEqual(page.returncode, 0, page.stderr)
        self.assertIn("two text", page.stdout)
        self.assertNotIn("one text", page.stdout)

    # ---- show, next, quote ----------------------------------------------------------------------------------------

    def test_big_result_prints_whole(self):
        big = "x" * 100000
        run, result = self.start([user_row("hi"), result_row(big)])
        pages = self.page_total(result)
        shown = "".join(self.run_script("show", run, f"{SESSION}.jsonl", str(n)).stdout for n in range(1, pages + 1))
        body_lines = [line for line in shown.splitlines() if line and set(line) == {"x"}]
        self.assertEqual(sum(len(line) for line in body_lines), 100000)

    def test_four_byte_characters_keep_page_limits(self):
        run, result = self.start([user_row("hi"), assistant_row("\U0001f600" * 30000)])
        pages = self.page_total(result)
        emoji = 0
        for number in range(1, pages + 1):
            shown = self.run_script("show", run, f"{SESSION}.jsonl", str(number)).stdout
            shown_bytes = shown.encode("utf-8")
            self.assertLess(len(shown_bytes), 28500, f"page {number}")
            emoji += shown.count("\U0001f600")
        self.assertEqual(emoji, 30000)

    def test_next_needs_quote_then_done(self):
        run, _ = self.start()
        first = self.run_script("next", run, "t1")
        self.assertEqual(first.returncode, 0)
        self.assertIn(LONG_LINE, first.stdout)
        for quote in ("", "short", "not on this page at all, not at all, never"):
            again = self.run_script("next", run, "t1", "--quote", quote)
            self.assertEqual(again.returncode, 1, quote)
        header = self.run_script("next", run, "t1", "--quote", f"=== run {run} · {SESSION}.jsonl · top-level")
        self.assertEqual(header.returncode, 1)
        good = self.run_script("next", run, "t1", "--quote", "-", stdin=LONG_LINE + "\n")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("every page of group t1 was read; no moments list is saved", good.stdout)

    def test_a_refused_quote_prints_no_page_body(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        refused = self.run_script("next", run, "t1", "--quote", "not on this page at all, not at all, never")
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(refused.stdout, "")

    def test_a_waiting_page_prints_again_whole_with_exit_zero(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        again = self.run_script("next", run, "t1")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn(LONG_LINE, again.stdout)
        self.assertEqual([row["kind"] for row in self.state_rows(run)], ["print", "print"])

    def test_a_second_page_in_one_bash_call_is_refused(self):
        run, _ = self.start()
        env = {**self.env, SESSION_ENV: OTHER}
        next_command = f'"{sys.executable}" "{SCRIPT}" next {run} t1'
        result = subprocess.run(
            ["bash", "-c", f"{next_command}; {next_command}"],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            start_new_session=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.count("=== run "), 1)
        self.assertEqual([row["kind"] for row in self.state_rows(run)], ["print"])

    def test_a_quote_accepted_before_a_refused_page_is_recorded(self):
        run, _ = self.start(self.big_rows())
        env = {**self.env, SESSION_ENV: OTHER}
        next_command = f'"{sys.executable}" "{SCRIPT}" next {run} t1'
        quote_command = f'{next_command} --quote "{LONG_LINE}"'
        result = subprocess.run(
            ["bash", "-c", f"{next_command}; {quote_command}"],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            start_new_session=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual([row["kind"] for row in self.state_rows(run)], ["print", "quote"])

    def test_a_page_above_the_print_limit_is_refused_by_bytes_and_not_recorded(self):
        run, _ = self.start([user_row("hello"), assistant_row("é" * 200)])
        module = load_script_module()
        env = {**self.env, SESSION_ENV: OTHER}
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, env),
            mock.patch.object(module.page_print, "PRINT_BYTES", 1),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = module.main(["next", run, "t1"])
        self.assertEqual(code, 1, err.getvalue())
        self.assertEqual(out.getvalue(), "")
        found = re.search(r"page 1 of \S+ is (\d+) bytes", err.getvalue())
        if found is None:
            self.fail(err.getvalue())
        self.assertFalse((self.run_dir(run) / "reads.jsonl").exists())
        printed = self.run_script("next", run, "t1").stdout
        self.assertEqual(int(found.group(1)), len(printed.encode()))

    def test_next_walks_every_page_of_a_group_in_order(self):
        run, listed = self.start(self.big_rows())
        total = self.page_total(listed)
        self.assertEqual(total, 4)
        done = self.read_all_pages(run, "t1", total)
        self.assertTrue(done.stdout.startswith("every page of group t1 was read; no moments list is saved\n"))
        self.save_done(run)
        again = self.run_script("next", run, "t1")
        self.assertEqual(again.stdout, "group t1 is done: every page was printed and quoted\n")
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertTrue(checked.stdout.startswith("read 1 of 1 transcripts, 4 of 4 pages, every read page quoted"))

    def test_quote_is_refused_before_a_print_and_for_a_bad_quote(self):
        run, _ = self.start()
        early = self.run_script("quote", run, f"{SESSION}.jsonl", "1", "--quote", LONG_LINE)
        self.assertEqual(early.returncode, 1)
        stale_message = f"page 1 of {SESSION}.jsonl was not printed as it renders now; `show` it first"
        self.assertIn(stale_message, early.stderr)
        self.run_script("show", run, f"{SESSION}.jsonl", "1")
        cases = {
            "short": ("short", "the quote is 5 characters; at least 30 are needed"),
            "absent": ("q" * 40, "the quote is not an exact substring of the page body"),
        }
        for label, (quote, reason) in cases.items():
            with self.subTest(label):
                refused = self.run_script("quote", run, f"{SESSION}.jsonl", "1", "--quote", quote)
                self.assertEqual(refused.returncode, 1)
                self.assertIn(f"quote refused for page 1: {reason}", refused.stderr)
        kinds = [row["kind"] for row in self.state_rows(run)]
        self.assertEqual(kinds, ["print"])

    def test_show_ref_prints_the_repeated_block_whole(self):
        block = "repeated block line\n" * 40
        rows = [user_row("hi"), assistant_row(block), assistant_row(block, "2026-11-29T10:00:05.000Z")]
        run, _ = self.start(rows)
        page = self.run_script("show", run, f"{SESSION}.jsonl", "1").stdout
        pointer = re.search(
            r"\[repeat: first line: 'repeated block line' · 800 characters · text · "
            r"ref ([0-9a-f]{12}) · first printed on page 00001\]",
            page,
        )
        if pointer is None:
            self.fail(page)
        ref = pointer.group(1)
        shown = self.run_script("show", run, ref)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(block, shown.stdout)
        self.assertIn(f"=== part 1 of 1 of ref {ref}; this print makes no page read ===", shown.stdout)
        unknown = self.run_script("show", run, "0" * 12)
        self.assertEqual(unknown.returncode, 1)
        self.assertIn("is neither a transcript of run", unknown.stderr)

    def test_control_characters_malformed_and_unfinished_rows(self):
        lines = [json.dumps(user_row("a\x07b\r\nc")), "{not json", json.dumps({"type": "brand-new-kind", "value": 1})]
        raw = "\n".join(lines) + "\n" + json.dumps(user_row("last row, cut short"))
        self.write(f"{SESSION}.jsonl", None, raw=raw)
        listed = self.run_script("list", SESSION)
        run = listed.stdout.split()[1]
        page = self.run_script("show", run, f"{SESSION}.jsonl", "1").stdout
        self.assertIn("a\\x07b\\x0d\nc\n", page)
        self.assertNotIn("\x07", page)
        self.assertIn(f"#2 {stamp_at(0)} malformed\n{{not json\n", page)
        self.assertIn(f"#3 {stamp_at(0)} brand-new-kind\n", page)
        self.assertIn(f"#4 {stamp_at(0)} unfinished\n", page)

    def test_a_page_prints_rows_near_an_anchor_and_one_gap_line_for_the_rest(self):
        fillers = [assistant_row(f"filler line {number}", stamp_at(number)) for number in range(2, 21)]
        run, _ = self.start([user_row("hello"), *fillers])
        page = self.run_script("show", run, f"{SESSION}.jsonl", "1").stdout
        self.assertIn("filler line 4\n", page)
        self.assertIn("[rows #5-#13: no anchor near, not shown]\n", page)
        self.assertNotIn("filler line 13\n", page)
        self.assertIn("filler line 14\n", page)
        self.assertIn("filler line 20\n", page)

    def test_page_range_and_bad_run_stop(self):
        run, _ = self.start()
        cases = {
            "page after the last": (
                ("show", run, f"{SESSION}.jsonl", "9"),
                f"{SESSION}.jsonl has 1 pages; there is no page 9",
            ),
            "page zero": (("show", run, f"{SESSION}.jsonl", "0"), f"{SESSION}.jsonl has 1 pages; there is no page 0"),
            "bad run id": (("check", "nothex"), "'nothex' is not a run id (12 hex characters)"),
            "unknown group": (("next", run, "t9"), f"run {run} has no group t9; groups: t1"),
        }
        for label, (args, message) in cases.items():
            with self.subTest(label):
                result = self.run_script(*args)
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)

    def test_item_ids_that_start_with_a_dash_work_on_the_command_line(self):
        second = self.config / "projects" / "-other"
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)], project=second)
        run, _ = self.start()
        label = f"transcript:-other/{SESSION}.jsonl"
        shown = self.run_script("show", run, label, "1")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(f"=== run {run} · {label} · top-level · page 1 of 1", shown.stdout)
        self.assertIn(f"quote {run} {label} 1 --quote -", shown.stdout)
        quoted = self.run_script("quote", run, label, "1", "--quote", LONG_LINE)
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.assertEqual(quoted.stdout, f"quote accepted for page 1 of {label}\n")
        ambiguous = self.run_script("show", run, f"{SESSION}.jsonl", "1")
        self.assertEqual(ambiguous.returncode, 1)
        self.assertIn(f"{SESSION}.jsonl names 2 transcripts; give one of: ", ambiguous.stderr)

    # ---- state and output ----------------------------------------------------------------------------------------

    def test_closed_stdout_records_no_print(self):
        run, _ = self.start()
        closed = subprocess.run(
            f'"{sys.executable}" "{SCRIPT}" next {run} t1 >&-',
            shell=True,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(closed.returncode, 1)
        self.assertIn("stdout could not be written; the print is not recorded", closed.stderr)
        reads = self.run_dir(run) / "reads.jsonl"
        self.assertFalse(reads.exists() and reads.read_text().strip())

    def test_closed_stdout_on_list_says_so_and_saves_the_run(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        closed = subprocess.run(
            f'"{sys.executable}" "{SCRIPT}" list {SESSION} >&-',
            shell=True,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(closed.returncode, 1)
        self.assertIn("stdout could not be written; the list is not shown (the run is saved)", closed.stderr)
        saved = list((self.state / "hillclimb-reads").iterdir())
        self.assertEqual(len(saved), 1)
        self.assertTrue((saved[0] / "run.json").exists())

    def test_state_holds_hashes_and_offsets_never_text(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        for file in self.run_dir(run).iterdir():
            self.assertNotIn(LONG_LINE, file.read_text())
        printed, quoted = self.state_rows(run)
        item = f"transcript:-proj/{SESSION}.jsonl"
        self.assertEqual((printed["kind"], printed["item"], printed["page"]), ("print", item, 1))
        self.assertRegex(printed["hash"], r"^[0-9a-f]{64}$")
        self.assertEqual(set(quoted), {"kind", "item", "page", "page_hash", "offset", "length", "hash"})
        self.assertEqual(quoted["page_hash"], printed["hash"])
        self.assertEqual(quoted["length"], len(LONG_LINE))
        self.assertEqual(quoted["hash"], hashlib.sha256(LONG_LINE.encode()).hexdigest())
        self.assertGreater(quoted["offset"], 0)

    def test_help_states_what_a_read_shows(self):
        text = self.run_script("--help").stdout
        self.assertIn("reached a reader, not that it was understood", text)

    def test_projects_folder_unchanged_by_every_verb(self):
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub")])
        before = self.project_files()
        run, _ = self.start()
        before[str(self.project / f"{SESSION}.jsonl")] = (self.project / f"{SESSION}.jsonl").read_bytes()
        verbs = [
            ("list", "--run", run),
            ("next", run, "t1"),
            ("next", run, "t1", "--quote", LONG_LINE),
            ("show", run, f"{SESSION}.jsonl", "1"),
            ("quote", run, f"{SESSION}.jsonl", "1", "--quote", LONG_LINE),
            ("check", run),
        ]
        for verb in verbs:
            self.run_script(*verb)
            self.assertEqual(self.project_files(), before, f"after {verb[0]}")

    def test_mid_transcript_group_prints_earlier_pages_header_line(self):
        # 10 pages (~25k chars per turn across 10 turns) splits across t1 and t2.
        rows = []
        for turn in range(1, 11):
            body = f"turn-{turn:02d}-" + ("x" * 100 + "\n") * 230
            rows.append(user_row(f"prompt {turn} " + body, stamp=f"2026-11-29T10:{turn:02d}:00.000Z"))
        run, listed = self.start(rows)
        self.assertIn("group t2:", listed.stdout)
        second = self.run_script("next", run, "t2")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("mid-transcript group: starts at page ", second.stdout)
        self.assertIn("earlier pages 1-", second.stdout)

    def test_next_prints_group_done_only_after_last_page_and_check_flags_unprinted(self):
        rows = [
            user_row(f"page-marker-{index}-" + ("y" * 100 + "\n") * 230, stamp=stamp_at(index)) for index in range(1, 5)
        ]
        run, listed = self.start(rows)
        total = self.page_total(listed)
        self.assertGreaterEqual(total, 4)
        shown = self.run_script("next", run, "t1")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        for _page_number in range(1, total):
            self.assertNotIn("was read", shown.stdout)
            self.assertNotIn("is done", shown.stdout)
            checked = self.run_script("check", run)
            self.assertEqual(checked.returncode, 1)
            self.assertIn("not printed", checked.stdout)
            body_lines = [line for line in shown.stdout.splitlines() if line and not line.startswith("===")]
            shown = self.run_script("next", run, "t1", "--quote", body_lines[-1][-40:])
            self.assertEqual(shown.returncode, 0, shown.stderr)
        final_lines = [line for line in shown.stdout.splitlines() if line and not line.startswith("===")]
        done = self.run_script("next", run, "t1", "--quote", final_lines[-1][-40:])
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("every page of group t1 was read", done.stdout)

    def test_base64_blob_row_renders_as_quotable_placeholder(self):
        import base64

        payload = base64.b64encode(bytes(range(256)) * 20).decode("ascii")
        rows = [user_row("render screenshot"), result_row(payload, stamp_at(1))]
        run, _listed = self.start(rows)
        shown = self.run_script("next", run, "t1")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertNotIn(payload[:100], shown.stdout)
        placeholder = re.search(r"\[base64 payload, \d+ bytes, not printed\]", shown.stdout)
        self.assertIsNotNone(placeholder, shown.stdout)
        quoted = self.run_script("next", run, "t1", "--quote", placeholder.group(0))
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.assertIn("every page of group t1 was read", quoted.stdout)

    def test_agy_check_lists_steering_files_and_verifies_generic_reader_prints(self):
        root = pathlib.Path(self.tmp.name)
        fake_home = root / "agy-home"
        skill_file = fake_home / "dotfiles" / "claude" / ".claude" / "skills" / "hillclimb" / "SKILL.md"
        tao_file = fake_home / "agent-evals" / "TAO.md"
        proposal_file = fake_home / "agent-evals" / "proposals" / "design.md"
        for path, lines in ((skill_file, 10), (tao_file, 12), (proposal_file, 200)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("line\n" * lines)

        brain = root / "agy-brain"
        main_id = "f98582d6-431f-4729-9c98-ed1043644b55"
        reader_id = "aaaaaaaa-1111-4111-8111-111111111111"
        main_log = brain / main_id / ".system_generated" / "logs" / "transcript.jsonl"
        reader_log = brain / reader_id / ".system_generated" / "logs" / "transcript.jsonl"
        main_log.parent.mkdir(parents=True, exist_ok=True)
        reader_log.parent.mkdir(parents=True, exist_ok=True)

        main_log.write_text(
            "\n".join(
                json.dumps(row)
                for row in (
                    {
                        "step_index": 0,
                        "type": "USER_INPUT",
                        "created_at": "2026-12-07T01:00:00Z",
                        "content": f"The path to the skill file is:\n{skill_file}\nHere are its contents:\n{LONG_LINE}",
                    },
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "created_at": "2026-12-07T01:01:00Z",
                        "model": "gemini-4-neon",
                        "input_tokens": 10,
                        "cache_read_tokens": 0,
                        "output_tokens": 5,
                        "tool_calls": [
                            {"name": "read_file", "args": {"Path": json.dumps(str(tao_file))}},
                            {"name": "read_file", "args": {"Path": json.dumps(str(proposal_file))}},
                            {"name": "invoke_subagent", "args": {"Role": '"Reader t1"'}},
                        ],
                    },
                    {
                        "step_index": 2,
                        "type": "GENERIC",
                        "created_at": "2026-12-07T01:01:05Z",
                        "content": f'Created the following subagent: {{"conversationId": "{reader_id}"}}',
                    },
                )
            )
            + "\n"
        )

        env = {**self.env, "HOME": str(fake_home), "AGY_BRAIN_DIR": str(brain)}
        listed = self.run_script("list", main_id, "--until", "2026-12-07T01:01:30Z", env=env)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        run = listed.stdout.split()[1]
        shown = self.run_script("next", run, "t1", env=env)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        print_match = re.search(r"print ([0-9a-f]+)", shown.stdout)
        self.assertIsNotNone(print_match, shown.stdout)
        reader_log.write_text(
            json.dumps(
                {
                    "step_index": 0,
                    "type": "GENERIC",
                    "created_at": "2026-12-07T01:02:00Z",
                    "content": f"=== page 1 of 1 (print {print_match.group(1)}) ===",
                }
            )
            + "\n"
        )

        quoted = self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.save_done(run, "t1", env=env)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertIn("steering files loaded: 2, 0 over 150 lines", checked.stdout)
        self.assertIn(str(skill_file.resolve()), checked.stdout)
        self.assertIn(str(tao_file.resolve()), checked.stdout)
        self.assertNotIn(str(proposal_file.resolve()), checked.stdout)
        self.assertNotIn("no look at their reader", checked.stdout)


if __name__ == "__main__":
    unittest.main()
