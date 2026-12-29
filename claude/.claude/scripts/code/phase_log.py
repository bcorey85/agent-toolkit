#!/usr/bin/env python3
"""The log of second versions and second words that a branch's builder found: what became of each, and why.

The builder, before the repair of a row and after it:
    phase_log.py row --what TEXT --keep TEXT PLACE...    each place that must go; in words, what stays or gets made
    phase_log.py done N... [--kept PLACE]                refused while a named place still stands; --kept: the one place
                                                         that is itself the shared piece now, as the row names it
    phase_log.py leave N left|above-5 --why TEXT         left: which change to one place must not reach the other
    phase_log.py check [--close]                         the count and the rows not done; exit 1 while a row is open
    phase_log.py check --into-stop                       the same, and writes these lines into the run folder's stop.md
    phase_log.py check --places                          the rows not done in full, with every place

A review, once the report of its structure reviewer is in:
    phase_log.py show --after AGENT-ID                   every row, and which to rule; refused while that agent works
    phase_log.py show                                    the same, for the reviewer itself
    phase_log.py rule N stands|open --why TEXT           `open` hands the row back to the builder
    phase_log.py row --missed ...                        one the reviewer found and the builder did not log

A PLACE is PATH:LINE or PATH:FIRST-LAST from the root of the repo. One log for the whole branch, in the /code run
folder, never in the repo."""

import argparse
import posixpath
import re
import sys
import textwrap
from functools import cached_property
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "lib")]

import code_run_folder
import code_wait
import diff_ranges
import file_lock
import loop_transcript
import script_utils
import stop_file_names
import worktree_snapshot
from change_added_ranges import DIFF_ARGS

LOG_FILE = "phase-log.json"  # {branch: {"rows": [...], "reviewer": agent id or None}}
PLACE = re.compile(r"(?P<file>[^:]+):(?P<first>\d+)(?:-(?P<last>\d+))?")
REACH = 5  # a repeat in more files than this waits for the user
HEAD_LETTERS = 40  # of a place's first line, since its line number ages
LINE_LETTERS = 160  # of a row at a stop, of which its name takes NAME_LETTERS at most
NAME_LETTERS = 60
COUNT_START = "Second versions: "
STOP_LINE = re.compile(rf"{COUNT_START}|- R\d+ |Every place: ")
FULL_ROWS = "Every place: `python3 ~/.claude/scripts/code/phase_log.py check --places`"
LOCK_SECONDS = 30
DONE, LEFT, ABOVE_REACH = "done", "left", "above-5"
STANDS, OPEN = "stands", "open"
NO_REPORT = "no review has reported yet: `phase_log.py show --after AGENT-ID` comes first"


class LogError(ValueError):
    """The command or the log is wrong; the message says what to do."""


class PhaseLog:
    def __init__(self, repo):
        folder = code_run_folder.phase_dir_or_none(repo)
        branch = script_utils.current_branch(repo)
        if folder is None or not branch:
            raise LogError(f"{repo} has no branch checked out, so it has no log")
        self.repo = repo
        self.file = folder / LOG_FILE
        self.branches = script_utils.read_json_object(self.file, strict=True)
        self.log = self.branches.setdefault(branch, {"rows": [], "reviewer": None})
        self.rows = self.log["rows"]

    def row(self, number):
        if not 1 <= number <= len(self.rows):
            raise LogError(f"there is no R{number}; the log has {len(self.rows)} rows")
        return self.rows[number - 1]

    @cached_property
    def tree(self):
        """The work tree as it stands, as a git tree id."""
        return worktree_snapshot.work_tree_tree(self.repo)

    def lines_gone(self, tree):
        """{file: [(first, last)]} of the lines of `tree` that the work tree lacks. A moved file loses none of them."""
        diff = script_utils.git_output(self.repo, *DIFF_ARGS, "--text", "-M", "-b", self.tree, tree)
        if diff is None:
            raise LogError(f"git no longer has the code as the row named it (tree {tree}); write a new row")
        return diff_ranges.added_ranges(diff)


def words(text):
    """An argument on one line, never empty and never cut."""
    if not text.strip():
        raise argparse.ArgumentTypeError("say it in words")
    return " ".join(text.split())


def parts_of(place):
    found = PLACE.fullmatch(place)
    if found is None:
        raise LogError(f"{place!r} is no place; write PATH:LINE or PATH:FIRST-LAST")
    first = int(found["first"])
    return posixpath.normpath(found["file"]), first, int(found["last"] or first)


def place_text(file, first, last):
    return f"{file}:{diff_ranges.ranges_text([(first, last)])}"


def read_place(log, text):
    file, first, last = parts_of(text)
    code = script_utils.git_output(log.repo, "show", f"{log.tree}:{file}") or ""
    if not 1 <= first <= last or not any(line.strip() for line in code.split("\n")[first - 1 : last]):
        raise LogError(f"{text} holds no code in a file that git sees; give the path from the root of the repo")
    head = next(line.strip() for line in code.split("\n")[first - 1 : last] if line.strip())
    return {"at": place_text(file, first, last), "starts": head[:HEAD_LETTERS]}


def standing(log, row, kept):
    """The named places of which no line has changed since the row was written, less the one that was kept."""
    gone = log.lines_gone(row["tree"])
    left = []
    for place in row["places"]:
        file, first, last = parts_of(place["at"])
        if not diff_ranges.ranges_touch(gone.get(file, []), first, last):
            left.append(place["at"])
    return [place for place in left if place != kept or len(row["places"]) == 1]


def why_open(row, closing):
    if row["end"] is None:
        handed_back = f", handed back: {row['ruling']['why']}" if row["ruling"] else ""
        return f"no end{handed_back}"
    if closing and row["end"] != DONE and row["ruling"] is None:
        return "no reviewer has judged it"
    return None


def open_rows(log, closing=False):
    """A line for each row that holds the stop, or the close."""
    found = [(number, why_open(row, closing)) for number, row in enumerate(log.rows, 1)]
    return [f"R{number} {why}" for number, why in found if why]


def told(number, row):
    wanted = row["ruling"] is not None and row["ruling"]["ruling"] == OPEN
    objection = f" [the reviewer wants it repaired: {row['ruling']['why']}]" if wanted else ""
    places = ", ".join(f"{place['at']} `{place['starts']}`" for place in row["places"])
    return f"{row['end'] or OPEN}: R{number} {row['what']} ({places}; keep {row['keep']}): {row['why']}{objection}"


def not_done_rows(log):
    return [(number, row) for number, row in enumerate(log.rows, 1) if row["end"] != DONE]


def told_short(number, row):
    against = " against the reviewer" if row["ruling"] and row["ruling"]["ruling"] == OPEN else ""
    name = textwrap.shorten(row["what"], NAME_LETTERS, placeholder="…")
    line = f"- R{number} {row['end']}{against}, {len(row['places'])} places: {name}: {row['why']}"
    return textwrap.shorten(line, LINE_LETTERS, placeholder="…")


def summary(log):
    """The lines a stop carries: the whole count of the branch, then a short line for each row that is not done."""
    not_done = not_done_rows(log)
    count = f"{COUNT_START}{len(log.rows)} listed, {len(log.rows) - len(not_done)} done, {len(not_done)} left"
    if log.log["reviewer"] is not None:
        count += f", {sum(row['missed'] for row in log.rows)} not seen by the builder"
    if not not_done:
        return [count]
    return [count, *(told_short(number, row) for number, row in not_done), FULL_ROWS]


def write_into_stop(log):
    """Drop the lines the stop has of the log, then put today's before `Still uncertain:`, else at its end."""
    stop = log.file.with_name(stop_file_names.STOP_FILE)
    if not stop.is_file():
        raise LogError(f"there is no {stop} yet: write the stop first")
    old = stop.read_text(encoding="utf-8").splitlines()
    kept = [line for line in old if not STOP_LINE.match(line)]
    before = [number for number, line in enumerate(kept) if line.startswith("Still uncertain:")]
    at = before[0] if before else len(kept)
    script_utils.write_text_atomically(stop, "\n".join([*kept[:at], *summary(log), *kept[at:]]) + "\n")


def add_row(log, args):
    """A row the builder missed counts as one the reviewer wants repaired."""
    if args.missed and log.log["reviewer"] is None:
        raise LogError(NO_REPORT)
    ruling = {"ruling": OPEN, "why": "the builder did not log it"} if args.missed else None
    row = {"what": args.what, "keep": args.keep, "places": [read_place(log, place) for place in args.places]}
    log.rows.append(row | {"tree": log.tree, "end": None, "why": "", "ruling": ruling, "missed": args.missed})
    print(f"R{len(log.rows)}")


def end_done(log, args):
    kept = place_text(*parts_of(args.kept)) if args.kept else None
    for number in args.numbers:
        row = log.row(number)
        if left := standing(log, row, kept):
            raise LogError(f"R{number} is not done, this still stands as it was named: {', '.join(left)}")
        row.update(end=DONE, why="", ruling=None)


def leave(log, args):
    """A reviewer's `open` stays on the row: it can be left against that, never without showing it."""
    row = log.row(args.number)
    files = {parts_of(place["at"])[0] for place in row["places"]}
    if args.end == ABOVE_REACH and len(files) <= REACH:
        raise LogError(f"R{args.number} names {len(files)} files: with {REACH} or fewer it is repaired now")
    if row["ruling"] and row["ruling"]["ruling"] == STANDS:
        row["ruling"] = None
    row.update(end=args.end, why=args.why)


def show_rows(log, args):
    if args.after:
        transcript = code_wait.agent_transcript(args.after)
        if transcript is None or not loop_transcript.agent_finished(transcript):
            raise LogError(f"agent {args.after} has not reported yet; the rows are shown after its report")
        log.log["reviewer"] = args.after
    if log.log["reviewer"] is None:
        raise LogError(NO_REPORT)
    unjudged = [
        f"R{number}"
        for number, row in enumerate(log.rows, 1)
        if row["end"] in (LEFT, ABOVE_REACH) and row["ruling"] is None
    ]
    rows = [told(number, row) for number, row in enumerate(log.rows, 1)]
    print("\n".join([*rows, f"To rule: {', '.join(unjudged) or 'none'}"]))


def rule_row(log, args):
    row = log.row(args.number)
    if log.log["reviewer"] is None or row["end"] not in (LEFT, ABOVE_REACH):
        raise LogError(f"R{args.number} is not a row that `show` gives a reviewer to rule")
    row["ruling"] = {"ruling": args.ruling, "why": args.why}
    if args.ruling == OPEN:
        row["end"] = None


def check(log, args):
    if args.places:
        print("\n".join(told(number, row) for number, row in not_done_rows(log)))
        return 0
    held = open_rows(log, args.close)
    print("\n".join(held or summary(log)))
    if args.into_stop and not held:
        write_into_stop(log)
    return int(bool(held))


def parsed():
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = top.add_subparsers(dest="command", required=True)
    made = {}
    runs = {"row": add_row, "done": end_done, "leave": leave, "check": check, "show": show_rows, "rule": rule_row}
    for name, run in runs.items():
        made[name] = commands.add_parser(name)
        made[name].set_defaults(run=run)
    made["row"].add_argument("--what", required=True, type=words)
    made["row"].add_argument("--keep", required=True, type=words)
    made["row"].add_argument("--missed", action="store_true")
    made["row"].add_argument("places", nargs="+")
    made["done"].add_argument("numbers", nargs="+", type=int)
    made["done"].add_argument("--kept")
    made["leave"].add_argument("number", type=int)
    made["leave"].add_argument("end", choices=(LEFT, ABOVE_REACH))
    made["leave"].add_argument("--why", required=True, type=words)
    for flag in ("--close", "--into-stop", "--places"):
        made["check"].add_argument(flag, action="store_true")
    made["show"].add_argument("--after")
    made["rule"].add_argument("number", type=int)
    made["rule"].add_argument("ruling", choices=(STANDS, OPEN))
    made["rule"].add_argument("--why", required=True, type=words)
    return top.parse_args()


def main():
    args = parsed()
    repo = script_utils.repo_root(Path.cwd())
    if repo is None:
        raise LogError(f"{Path.cwd()} is not inside a git work tree")
    folder = code_run_folder.phase_dir(repo, "phase_log")
    folder.mkdir(parents=True, exist_ok=True)
    with file_lock.hold_exclusive(folder / "phase-log.lock", LOCK_SECONDS):
        log = PhaseLog(repo)
        code = args.run(log, args)
        script_utils.write_json_atomically(log.file, log.branches)
    return code or 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, worktree_snapshot.WorkTreeTreeError) as error:
        print(f"phase_log: {error}", file=sys.stderr)
        sys.exit(2)
