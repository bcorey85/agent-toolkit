"""Tests for tools/hillclimb_reads.py: check and reader compaction tracking."""

import json
import os
import re
import threading
import unittest
from unittest import mock

from hillclimb_reads_test_support import (
    CHANGED_LINE,
    EARLY,
    LONG_LINE,
    OTHER,
    PERSISTED,
    SESSION,
    SESSION_ENV,
    SUB_LINE,
    HillclimbReadsCase,
    append_row,
    assistant_row,
    call_row,
    child_rows,
    load_script_module,
    result_row,
    stamp_at,
    user_row,
)


class HillclimbReadsCheckTests(HillclimbReadsCase):
    # ---- check ----------------------------------------------------------------------------------------------------

    def test_check_walk(self):
        run, _ = self.start()
        nothing = self.run_script("check", run)
        self.assertEqual(nothing.returncode, 1)
        self.assertTrue(nothing.stdout.startswith("INCOMPLETE: read 0 of 1 transcripts, 0 of 1 pages\n"))
        self.assertIn(f"{SESSION}.jsonl (top-level): unread pages 1 (group t1): not printed", nothing.stdout)
        self.run_script("show", run, f"{SESSION}.jsonl", "1")
        unquoted = self.run_script("check", run)
        self.assertIn(f"{SESSION}.jsonl (top-level): unread pages 1 (group t1): no quote", unquoted.stdout)
        quoted = self.run_script("quote", run, f"{SESSION}.jsonl", "1", "--quote", LONG_LINE)
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.save_done(run)
        passed = self.run_script("check", run)
        self.assertEqual(passed.returncode, 0, passed.stdout)
        self.assertTrue(passed.stdout.startswith("read 1 of 1 transcripts, 1 of 1 pages, every read page quoted"))

    def test_check_names_grown_transcript_and_new_subagent(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        row = assistant_row("a later row about something else entirely")
        append_row(self.project / f"{SESSION}.jsonl", row)
        grown = self.run_script("check", run)
        self.assertEqual(grown.returncode, 1)
        self.assertIn(
            f"{SESSION}.jsonl (top-level): unread pages 1 (group t1): changed since it was read",
            grown.stdout,
        )
        self.write(f"{SESSION}/subagents/agent-new.jsonl", [user_row("late")])
        added = self.run_script("check", run)
        self.assertIn(
            f"agent-new.jsonl (unknown agent type): new since the run's list; `list --run {run}` adds it", added.stdout
        )

    def test_counts_are_equal_before_and_after_list_run_adds_a_reader_after_until(self):
        env = {**self.env, SESSION_ENV: SESSION}
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        run = self.run_script("list", env=env).stdout.split()[1]
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        self.save_done(run)
        self.write(f"{SESSION}/subagents/agent-reader.jsonl", [user_row("later", "2099-01-01T00:00:00.000Z")])
        before = self.run_script("check", run, env=env).stdout
        listed = self.run_script("list", "--run", run, env=env)
        self.assertIn("transcripts: 1\n", listed.stdout)
        after = self.run_script("check", run, env=env).stdout
        self.assertEqual(after.splitlines()[0], before.splitlines()[0])
        self.assertTrue(after.startswith("read 1 of 1 transcripts, 1 of 1 pages"), after)

    def test_a_run_file_with_malformed_groups_stops_with_the_file_named(self):
        run, _ = self.start()
        saved = json.loads((self.run_dir(run) / "run.json").read_text())
        saved["groups"] = {"t1": [["item", 1]]}
        (self.run_dir(run) / "run.json").write_text(json.dumps(saved))
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("run.json", checked.stderr)
        self.assertNotIn("Traceback", checked.stderr)

    def test_a_new_transcript_with_no_row_in_the_window_does_not_make_check_incomplete(self):
        run, _ = self.start(None, "--since", "2026-11-29T10:00:00Z")
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        self.write(f"{SESSION}/subagents/agent-old.jsonl", [user_row("before the window", "2026-11-29T09:00:00.000Z")])
        self.save_done(run)
        quiet = self.run_script("check", run)
        self.assertEqual(quiet.returncode, 0, quiet.stdout)
        self.write(f"{SESSION}/subagents/agent-new.jsonl", [user_row("inside the window")])
        loud = self.run_script("check", run)
        self.assertEqual(loud.returncode, 1)
        self.assertIn("agent-new.jsonl (unknown agent type): new since the run's list", loud.stdout)
        self.assertNotIn("agent-old.jsonl", loud.stdout)

    def test_a_row_stamped_after_the_window_is_left_out_of_list_and_list_run(self):
        far = assistant_row("a row from the far future", "2099-01-01T00:00:00.000Z")
        rows = [user_row("now"), assistant_row(LONG_LINE), far]
        run, first = self.start(rows, "--until", "2026-11-29T11:00:00Z")
        again = self.run_script("list", "--run", run)
        for listed in (first, again):
            self.assertRegex(listed.stdout, re.compile(r"^left out: outside window: 1 rows, \d+ bytes$", re.MULTILINE))
        page = self.run_script("show", run, f"{SESSION}.jsonl", "1").stdout
        self.assertNotIn("far future", page)

    def test_since_after_the_end_of_the_window_stops(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        result = self.run_script("list", SESSION, "--since", "2026-11-29T12:00:00Z", "--until", "2026-11-29T10:00:00Z")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--since", result.stderr)

    def test_list_with_a_window_that_holds_no_row_stops_and_writes_no_run(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        result = self.run_script("list", SESSION, "--since", "2030-01-01T00:00:00Z", "--until", "2030-01-02T00:00:00Z")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no row of the run's transcripts is in the window", result.stderr)
        self.assertIn("give another --since/--until", result.stderr)
        self.assertFalse((self.state / "hillclimb-reads").exists())

    def test_list_of_transcripts_with_no_row_and_no_window_stops(self):
        self.write(f"{SESSION}.jsonl", [], raw="")
        result = self.run_script("list", SESSION)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no row of the run's transcripts holds text to read", result.stderr)

    def test_list_of_an_unreadable_transcript_names_it_gone_and_does_not_blame_the_window(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        transcript = self.project / f"{SESSION}.jsonl"
        transcript.chmod(0)
        self.addCleanup(transcript.chmod, 0o644)
        if os.access(transcript, os.R_OK):
            self.skipTest("the file stays readable for this user")
        result = self.run_script("list", SESSION, "--since", "2026-01-01T00:00:00Z")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{SESSION}.jsonl top-level GONE", result.stdout)
        self.assertNotIn("in the window", result.stderr)
        run = result.stdout.split()[1]
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertIn(f"{SESSION}.jsonl (top-level): gone from the disk", checked.stdout)

    def test_list_with_one_window_bound_names_only_that_bound(self):
        self.write(f"{SESSION}.jsonl", [user_row("old", "2020-01-01T00:00:00.000Z")])
        since = self.run_script("list", SESSION, "--since", "2021-01-01T00:00:00Z")
        self.assertEqual(since.returncode, 1)
        self.assertIn("in the window from 2021-01-01T00:00:00Z;", since.stderr)
        self.assertNotIn("None", since.stderr)
        self.write(f"{SESSION}.jsonl", [user_row("new", "2030-01-01T00:00:00.000Z")])
        until = self.run_script("list", SESSION, "--until", "2020-01-01T00:00:00Z")
        self.assertEqual(until.returncode, 1)
        self.assertIn("in the window to 2020-01-01T00:00:00Z;", until.stderr)
        self.assertNotIn("None", until.stderr)

    def test_check_of_a_run_with_no_page_is_incomplete(self):
        run, _ = self.start(None, "--since", "2026-11-29T10:00:00Z")
        self.write(f"{SESSION}.jsonl", [user_row("before the window", "2026-11-29T09:00:00.000Z")])
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertIn("INCOMPLETE: read 0 of 0 transcripts, 0 of 0 pages", checked.stdout)
        self.assertIn("the run has no page to read", checked.stdout)

    def test_a_session_id_with_a_glob_character_stops(self):
        result = self.run_script("list", "*")
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not a session id", result.stderr)

    def test_show_of_something_that_is_neither_a_transcript_nor_a_ref_stops(self):
        block = "a repeated block line\n" * 30
        run, _ = self.start(
            [user_row("own text", stamp_at(0)), assistant_row(block, stamp_at(1)), assistant_row(block, stamp_at(2))]
        )
        page = self.run_script("show", run, f"{SESSION}.jsonl", "1").stdout
        ref = re.search(r"\[repeat: .* ref ([0-9a-f]{12}) ", page).group(1)
        for target in (ref[:1], ""):
            with self.subTest(target):
                result = self.run_script("show", run, target)
                self.assertEqual(result.returncode, 1)
                self.assertIn("is neither a transcript of run", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
        full = self.run_script("show", run, ref)
        self.assertEqual(full.returncode, 0, full.stderr)
        self.assertIn("a repeated block line", full.stdout)

    def test_show_with_a_superscript_digit_is_a_usage_error_not_a_traceback(self):
        run, _ = self.start()
        result = self.run_script("show", run, f"{SESSION}.jsonl", "²")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)

    def test_a_long_repeat_shows_in_parts_and_a_ref_print_leaves_check_alone(self):
        block = "r" * 60000
        rows = [user_row("hi"), assistant_row(block), assistant_row(block, "2026-11-29T10:00:05.000Z")]
        run, listed = self.start(rows)
        pages = "".join(
            self.run_script("show", run, f"{SESSION}.jsonl", str(number)).stdout
            for number in range(1, self.page_total(listed) + 1)
        )
        pointer = re.search(r"\[repeat: .* ref ([0-9a-f]{12}) ", pages)
        if pointer is None:
            self.fail(pages)
        ref = pointer.group(1)
        before = self.run_script("check", run).stdout
        second = self.run_script("show", run, ref, "2")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn(f"of ref {ref}; this print makes no page read", second.stdout)
        self.assertIn("next part: ", self.run_script("show", run, ref).stdout)
        missing = self.run_script("show", run, ref, "99")
        self.assertEqual(missing.returncode, 1)
        self.assertRegex(missing.stderr, rf"ref {ref} has \d+ parts; there is no part 99")
        self.assertIn(f"ref:{ref}", {row["item"] for row in self.state_rows(run)})
        self.assertEqual(self.run_script("check", run).stdout, before)

    def test_a_new_subagent_after_the_list_gets_its_own_group_and_leaves_the_others_alone(self):
        for number, letter in enumerate("cba", 1):
            self.write(f"{SESSION}/subagents/agent-{letter}.jsonl", [user_row(letter * 60000, stamp_at(number))])
        run, _ = self.start()
        self.write(f"{SESSION}/subagents/agent-d.jsonl", [user_row("d" * 10, stamp_at(4))])
        again = self.run_script("list", "--run", run).stdout
        for name, pages, items in (("s1", 4, 1), ("s2", 4, 1), ("s3", 4, 1), ("s4", 1, 1)):
            self.assertRegex(again, re.compile(rf"^group {name}: {pages} pages, items {items}$", re.MULTILINE))
        self.assertRegex(again, re.compile(r"agent-d\.jsonl unknown agent type .* group s4$", re.MULTILINE))

    def test_check_prints_the_discovery_notes(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello", EARLY), call_row("herdr-worktree fix/gone")])
        listed = self.run_script("list", env={**self.env, SESSION_ENV: SESSION})
        checked = self.run_script("check", listed.stdout.split()[1])
        self.assertRegex(checked.stdout, re.compile(r"^note: lane branch fix/gone: no session found$", re.MULTILINE))

    def test_a_current_session_run_keeps_its_until_when_checked(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        run = self.run_script("list", env={**self.env, SESSION_ENV: SESSION}).stdout.split()[1]
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        late = assistant_row("written after the first list by the current session", "2099-01-01T00:00:00.000Z")
        append_row(self.project / f"{SESSION}.jsonl", late)
        self.save_done(run)
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)

    def test_a_stored_result_of_a_transcript_new_since_the_list_is_named(self):
        run, listed = self.start(None, "--until", "2026-11-29T10:30:00Z")
        self.read_all_pages(run, "t1", self.page_total(listed))
        name = "late.txt"
        late_rows = [
            user_row("late", "2026-11-29T11:00:00.000Z"),
            result_row(PERSISTED.format(name=name), "2026-11-29T11:00:01.000Z"),
        ]
        self.write(f"{SESSION}/subagents/agent-new.jsonl", late_rows)
        stored = self.project / SESSION / "tool-results" / name
        stored.parent.mkdir(parents=True)
        stored.write_text(LONG_LINE + "\n")
        self.save_done(run)
        named = self.run_script("check", run)
        self.assertEqual(named.returncode, 0, named.stdout)
        unnamed = self.project / SESSION / "tool-results" / "other.txt"
        unnamed.write_text(LONG_LINE + "\n")
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        new_line = r"stored:\S*other\.txt \(stored result\): new since the run's list"
        self.assertRegex(checked.stdout, re.compile(new_line))

    def test_a_worker_that_lists_its_parent_records_until(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        self.write(f"{OTHER}.jsonl", child_rows(SESSION, "child of main (worker)"))
        env = {**self.env, SESSION_ENV: OTHER}
        result = self.run_script("list", SESSION, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("the time of the first list; this run never reads its own readers", result.stdout)
        saved = json.loads((self.run_dir(result.stdout.split()[1]) / "run.json").read_text())
        self.assertTrue(saved["until_recorded"])

    def test_since_after_now_without_until_stops(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello")])
        result = self.run_script("list", SESSION, "--since", "2099-01-01T00:00:00Z")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--since", result.stderr)

    def test_show_of_a_ref_with_a_superscript_part_is_a_usage_error(self):
        run, listed = self.start(
            [user_row("hi"), assistant_row("r" * 60000), assistant_row("r" * 60000, "2026-11-29T10:00:05.000Z")]
        )
        pages = "".join(
            self.run_script("show", run, f"{SESSION}.jsonl", str(number)).stdout
            for number in range(1, self.page_total(listed) + 1)
        )
        ref = re.search(r"\[repeat: .* ref ([0-9a-f]{12}) ", pages).group(1)
        result = self.run_script("show", run, ref, "²")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)

    def test_a_passing_check_prints_the_discovery_notes(self):
        rows = [user_row("hello", EARLY), assistant_row(LONG_LINE, EARLY), call_row("herdr-worktree fix/gone")]
        self.write(f"{SESSION}.jsonl", rows)
        listed = self.run_script("list", env={**self.env, SESSION_ENV: SESSION})
        run = listed.stdout.split()[1]
        self.read_all_pages(run, "t1", self.page_total(listed))
        self.save_done(run)
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertRegex(checked.stdout, re.compile(r"^note: lane branch fix/gone: no session found$", re.MULTILINE))

    def test_check_names_only_the_last_page_of_a_grown_transcript(self):
        run, listed = self.start(self.big_rows())
        total = self.page_total(listed)
        self.read_all_pages(run, "t1", total)
        row = assistant_row("a later row about something else", stamp_at(9))
        append_row(self.project / f"{SESSION}.jsonl", row)
        grown = self.run_script("check", run)
        self.assertEqual(grown.returncode, 1)
        self.assertTrue(grown.stdout.startswith(f"INCOMPLETE: read 0 of 1 transcripts, {total - 1} of {total} pages\n"))
        self.assertIn(
            f"{SESSION}.jsonl (top-level): unread pages {total} (group t1): changed since it was read",
            grown.stdout,
        )

    def reader_run(self, reader_rows_after_print):
        """A one-page run read by the session OTHER: (run id, the reader's env, the print id). The reader's
        transcript holds the print in a tool_result row, then `reader_rows_after_print`."""
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        env = {**self.env, SESSION_ENV: OTHER}
        run = self.run_script("list", SESSION, env=env).stdout.split()[1]
        printed = self.run_script("next", run, "t1", env=env)
        print_id = re.search(r"print ([0-9a-f]{16})", printed.stdout).group(1)
        self.write(f"{OTHER}.jsonl", [user_row("reader"), result_row(printed.stdout), *reader_rows_after_print])
        self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        return run, env, print_id

    def test_next_waits_for_a_reader_transcript_that_does_not_hold_the_print_yet(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        env = {**self.env, SESSION_ENV: OTHER}
        run = self.run_script("list", SESSION, env=env).stdout.split()[1]
        self.write(f"{OTHER}.jsonl", [user_row("reader")])
        printed = self.run_script("next", run, "t1", env=env)
        late_write = threading.Timer(1.0, self.append_to_reader, (printed.stdout, 10))
        late_write.start()
        self.addCleanup(late_write.cancel)
        quoted = self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.assertEqual([row["kind"] for row in self.state_rows(run)], ["print", "quote"])

    def test_a_reader_that_compacted_after_the_print_leaves_the_page_unread_with_a_lost_row(self):
        boundary = {"type": "system", "subtype": "compact_boundary", "timestamp": stamp_at(9)}
        run, env, print_id = self.reader_run([boundary])
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertTrue(checked.stdout.startswith("INCOMPLETE: read 0 of 1 transcripts, 0 of 1 pages\n"))
        self.assertIn("unread pages 1 (group t1): its reader compacted after it", checked.stdout)
        lost = [row for row in self.state_rows(run) if row["kind"] == "lost"]
        self.assertEqual([row["print_id"] for row in lost], [print_id])
        self.run_script("check", run, env=env)
        again = [row for row in self.state_rows(run) if row["kind"] == "lost"]
        self.assertEqual(len(again), 1, "a print already marked lost is not looked up again")

    def test_a_lost_page_is_read_again_by_a_new_print_and_quote(self):
        boundary = {"type": "system", "subtype": "compact_boundary", "timestamp": stamp_at(9)}
        run, env, _print_id = self.reader_run([boundary])
        self.run_script("check", run, env=env)
        printed = self.run_script("next", run, "t1", env=env)
        self.assertEqual(printed.returncode, 0, printed.stdout)
        row = result_row(printed.stdout, stamp_at(10))
        append_row(self.project / f"{OTHER}.jsonl", row)
        self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.save_done(run, env=env)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 0, checked.stdout)

    def test_a_reader_transcript_that_does_not_hold_the_print_leaves_the_page_unread(self):
        run, env, _print_id = self.reader_run([])
        self.write(f"{OTHER}.jsonl", [user_row("reader"), assistant_row("nothing printed here")])
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertIn("unread pages 1 (group t1): no transcript holds its print", checked.stdout)

    def drop_print_from_reader(self):
        """Rewrite the reader's transcript so that no row holds any print."""
        self.write(f"{OTHER}.jsonl", [user_row("reader"), assistant_row("nothing printed here")])

    def append_to_reader(self, text, second):
        row = result_row(text, stamp_at(second))
        append_row(self.project / f"{OTHER}.jsonl", row)

    def test_next_reprints_a_page_no_transcript_holds_and_a_new_quote_completes_it(self):
        run, env, _print_id = self.reader_run([])
        self.drop_print_from_reader()
        checked = self.run_script("check", run, env=env)
        self.assertIn("no transcript holds its print", checked.stdout)
        printed = self.run_script("next", run, "t1", env=env)
        self.assertEqual(printed.returncode, 0, printed.stdout)
        self.assertNotIn("is done", printed.stdout)
        self.append_to_reader(printed.stdout, 10)
        quoted = self.run_script("next", run, "t1", "--quote", LONG_LINE, env=env)
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.save_done(run, env=env)
        again = self.run_script("check", run, env=env)
        self.assertEqual(again.returncode, 0, again.stdout)

    def test_a_quote_of_a_print_no_transcript_holds_is_not_counted_by_a_later_held_print(self):
        run, env, _print_id = self.reader_run([])
        self.drop_print_from_reader()
        shown = self.run_script("show", run, f"{SESSION}.jsonl", "1", env=env)
        self.append_to_reader(shown.stdout, 10)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertIn("no quote", checked.stdout)

    def test_a_later_show_that_reaches_no_transcript_leaves_a_held_and_quoted_page_read(self):
        run, env, _print_id = self.reader_run([])
        later = self.run_script("show", run, f"{SESSION}.jsonl", "1", env=env)
        self.assertEqual(later.returncode, 0, later.stderr)
        self.save_done(run, env=env)
        checked = self.run_script("check", run, env=env)
        self.assertEqual(checked.returncode, 0, checked.stdout)

    def test_list_run_with_an_empty_id_stops_and_starts_no_run(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        env = {**self.env, SESSION_ENV: SESSION}
        result = self.run_script("list", "--run", "", env=env)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("is not a run id", result.stderr)
        self.assertFalse((self.state / "hillclimb-reads").exists())

    def test_next_footer_asks_for_the_whole_body_of_a_short_page(self):
        module = load_script_module()
        short = module.page_print.next_footer("abc", "t1", "a" * 29)
        self.assertIn("the whole body of this page", short)
        long = module.page_print.next_footer("abc", "t1", "a" * 30)
        self.assertIn("at least 30 characters", long)

    def test_show_footer_words_the_quote_by_the_page_body(self):
        module = load_script_module()
        entry = {"item": "t1", "kind": "transcript", "path": "t1.jsonl"}
        short = module.page_print.show_footer("abc", entry, 1, "a" * 29, 2)
        self.assertIn("the whole body of this page", short)
        long = module.page_print.show_footer("abc", entry, 1, "a" * 30, 2)
        self.assertIn("at least 30 characters", long)

    def test_counting_verdict_is_held_when_any_counted_print_was_held(self):
        module = load_script_module()
        run_id, _ = self.start()
        body = "x" * 40
        body_hash = module.read_run_store.text_hash(body)
        p1, p2 = "a" * 16, "b" * 16
        self.write(f"{OTHER}.jsonl", [result_row(f"=== run {run_id} · print {p2} ===")])
        reads_file = self.run_dir(run_id) / "reads.jsonl"
        log_rows = [
            {"kind": "print", "item": "t1", "page": 1, "hash": body_hash, "print_id": p1, "session": None},
            {"kind": "print", "item": "t1", "page": 1, "hash": body_hash, "print_id": p2, "session": OTHER},
            {
                "kind": "quote",
                "item": "t1",
                "page": 1,
                "page_hash": body_hash,
                "offset": 0,
                "length": 40,
                "hash": body_hash,
            },
        ]
        reads_file.write_text("".join(json.dumps(row) + "\n" for row in log_rows), encoding="utf-8")
        with mock.patch.dict(os.environ, self.env, clear=True):
            run = module.read_run_store.load_run(run_id)
            log = module.reader_compaction.ReadLog(run)
        self.assertEqual(log.verdicts[p1], module.reader_compaction.NOT_LOOKED_UP)
        self.assertEqual(log.verdicts[p2], module.reader_compaction.HELD)
        verdict = log.counting_verdict(log.evidence("t1", 1, body))
        self.assertEqual(verdict, module.reader_compaction.HELD)

    def test_pages_whose_reader_was_not_looked_up_count_read_with_one_note_line(self):
        run, listed = self.start()
        self.read_all_pages(run, "t1", self.page_total(listed))
        self.save_done(run)
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertTrue(checked.stdout.startswith("read 1 of 1 transcripts, 1 of 1 pages, every read page quoted\n"))
        notes = [line for line in checked.stdout.splitlines() if "no look at their reader" in line]
        self.assertEqual(len(notes), 1)
        self.assertIn("1 pages counted read", notes[0])

    def test_a_page_in_no_group_is_unread_with_that_reason(self):
        run, _ = self.start()
        saved = json.loads((self.run_dir(run) / "run.json").read_text())
        saved["groups"] = {}
        (self.run_dir(run) / "run.json").write_text(json.dumps(saved))
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        self.assertIn("unread pages 1 (group none): it is in no group", checked.stdout)

    def test_a_page_rewritten_then_reprinted_needs_a_new_quote(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(CHANGED_LINE)])
        changed = self.run_script("check", run)
        self.assertIn("unread pages 1 (group t1): changed since it was read", changed.stdout)
        self.run_script("show", run, f"{SESSION}.jsonl", "1")
        reprinted = self.run_script("check", run)
        self.assertIn("unread pages 1 (group t1): no quote", reprinted.stdout)
        needs = self.run_script("next", run, "t1")
        self.assertEqual(needs.returncode, 0, needs.stderr)
        self.assertIn(CHANGED_LINE, needs.stdout)
        done = self.run_script("next", run, "t1", "--quote", CHANGED_LINE)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("every page of group t1 was read", done.stdout)

    def test_check_with_several_groups_names_the_group_not_read(self):
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub"), assistant_row(SUB_LINE)])
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        partial = self.run_script("check", run)
        self.assertEqual(partial.returncode, 1)
        self.assertTrue(partial.stdout.startswith("INCOMPLETE: read 1 of 2 transcripts, 1 of 2 pages\n"))
        self.assertIn("agent-a1.jsonl (unknown agent type): unread pages 1 (group s1): not printed", partial.stdout)
        self.run_script("next", run, "s1")
        self.run_script("next", run, "s1", "--quote", SUB_LINE)
        self.save_done(run, "t1", "s1")
        done = self.run_script("check", run)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertTrue(done.stdout.startswith("read 2 of 2 transcripts, 2 of 2 pages, every read page quoted"))

    def test_an_edited_quote_row_makes_the_page_changed(self):
        run, _ = self.start()
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        rows = self.state_rows(run)
        for row in rows:
            if row["kind"] == "quote":
                row["offset"] += 1
        (self.run_dir(run) / "reads.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        edited = self.run_script("check", run)
        self.assertEqual(edited.returncode, 1)
        self.assertIn("unread pages 1 (group t1): changed since it was read", edited.stdout)

    def test_check_names_a_listed_session_whose_top_level_file_is_gone(self):
        self.write(f"{SESSION}/subagents/agent-a1.jsonl", [user_row("sub")])
        run, _ = self.start()
        (self.project / f"{SESSION}.jsonl").unlink()
        gone = self.run_script("check", run)
        self.assertEqual(gone.returncode, 1, gone.stderr)
        self.assertTrue(gone.stdout.startswith("INCOMPLETE: "))
        self.assertIn(f"{SESSION}.jsonl (top-level): gone from the disk since it was listed", gone.stdout)
        self.assertIn("agent-a1.jsonl (unknown agent type): unread pages 1 (group s1): not printed", gone.stdout)

    def test_stored_file_that_appears_after_list_is_read_from_the_disk_by_every_verb(self):
        name = "n.txt"
        rows = [user_row("hello"), result_row(PERSISTED.format(name=name))]
        run, _ = self.start(rows)
        stored = self.project / SESSION / "tool-results" / name
        stored.parent.mkdir(parents=True)
        stored.write_text(LONG_LINE + "\n")
        shown = self.run_script("show", run, f"{SESSION}.jsonl", "1")
        self.assertIn(f"[stored result {name}]\n{LONG_LINE}\n", shown.stdout)
        quoted = self.run_script("quote", run, f"{SESSION}.jsonl", "1", "--quote", LONG_LINE)
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        self.save_done(run)
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertTrue(checked.stdout.startswith("read 1 of 1 transcripts, 1 of 1 pages, every read page quoted"))


if __name__ == "__main__":
    unittest.main()
