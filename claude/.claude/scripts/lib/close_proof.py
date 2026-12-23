"""The close's record of the plan's commands: which items it asks for, the rows review/close_commands.py stores in
`full-check/close-records.jsonl` in the git dir, and why the close is refused on them. It reads facts only: what a
command is and what its output means is for the model that reads the log. A plan or store that cannot be read is a
problem, never a pass."""

import json
import pathlib
import time
from typing import NamedTuple

import notes_paths
import plan_format
import review_credit
import script_utils
import worktree_snapshot
from ansi_text import strip_ansi

STORE_GIT_PATH = "full-check/close-records.jsonl"
STARTED, ENDED, VERDICT = "started", "ended", "verdict"
CHECKOUT, BASE = "checkout", "base"
PASS, FAIL = "pass", "fail"
ROW_KEYS = {
    STARTED: ("run_id", "command", "place", "tree", "base", "log", "at"),
    ENDED: ("run_id", "exit", "timed_out", "note", "at"),
    VERDICT: ("item", "run_id", "verdict", "line", "reason", "base_line"),
}
PROBLEM_HEADER = "the close run does not cover every plan check (review/close_commands.py run, show, verdict):"


class RecordError(Exception):
    """The store cannot be read."""


class Item(NamedTuple):
    """One Automated Verification item. `left_out` says why the close does not ask for it, "" when it does; `command`
    is None when the item has none that can be read, and `problem` then says why."""

    number: int
    text: str
    command: str | None
    problem: str
    left_out: str


class Record(NamedTuple):
    """The rows of one run. `ended` is None while it has not finished."""

    started: dict
    ended: dict | None

    @property
    def run_id(self):
        return self.started["run_id"]

    @property
    def log(self):
        return pathlib.Path(self.started["log"])

    @property
    def seconds(self):
        return self.ended["at"] - self.started["at"]

    @property
    def outcome(self):
        if self.ended["timed_out"]:
            return "timed out"
        if self.ended["exit"] is None:
            return "not run"
        return f"exit {self.ended['exit']}"

    def holds_line(self, line):
        """Whether `line` is a whole, non-blank line of the log, colors and outer spaces left out."""
        wanted = strip_ansi(line).strip()
        output = strip_ansi(self.log.read_text(errors="replace"))
        return bool(wanted) and any(wanted == logged.strip() for logged in output.splitlines())


def _item_rows(lines, plan_name):
    """(phase id or None, is a closing phase, item line) of every item of the plan."""
    spans, _ = plan_format.phase_spans(lines)
    if not spans:
        return [(None, False, line) for _, line in plan_format.automated_verification_rows(lines, plan_name)]

    rows = []
    for phase_id, section in spans:
        closing = bool(plan_format.closing_skill(section["title"]))
        found = plan_format.phase_verification_rows(lines, section, closing, plan_name, phase_id)
        rows.extend((phase_id, closing, line) for _, line in found)
    return rows


def _left_out(line, moved, closing):
    tag = plan_format.deferred_verification_tag(line)
    if tag:
        return tag
    if plan_format.runs_no_command(line):
        return "N/A"
    if moved:
        return "its phase moved"
    if closing:
        return "its closing skill runs it"
    return ""


def plan_items(repo, plan):
    """Every Item of the plan, numbered in file order, the ones not asked for included."""
    text = pathlib.Path(plan).read_text()
    moved_ids = {entry["number"] for entry in plan_format.moved_phases(text, str(plan))}
    rows = _item_rows(text.splitlines(), str(plan))
    items = []
    for number, (phase_id, closing, line) in enumerate(rows, 1):
        command, problem = plan_format.verification_item(line, repo)
        words = plan_format.automated_item_text(line)
        left_out = _left_out(line, phase_id in moved_ids, closing)
        items.append(Item(number, words, command, problem or "", left_out))
    return items


def records_path(repo):
    return script_utils.required_git_path(repo, STORE_GIT_PATH)


def read_records(repo):
    path = records_path(repo)
    if not path.exists():
        return []

    rows = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        try:
            row = json.loads(line)
            missing = [key for key in ROW_KEYS[row["kind"]] if key not in row]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise RecordError(f"{path}:{number}: not a close record row: {error!r}") from error
        if missing:
            raise RecordError(f"{path}:{number}: the row lacks {', '.join(missing)}")
        rows.append(row)
    return rows


def append_record(repo, kind, **fields):
    path = records_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.append_jsonl(path, {"kind": kind, "at": time.time(), **fields})


def work_tree_id(repo):
    tree = worktree_snapshot.work_tree_tree(repo)
    if not tree:
        raise RecordError(f"{repo}: the work tree cannot be fingerprinted")
    return tree


def _same_work(repo, saved_tree, tree, plan):
    """Whether two trees differ only in the plan file and in paths that never move review credit."""
    if saved_tree == tree:
        return True
    changed = script_utils.diff_paths(repo, saved_tree, tree)
    if changed is None:
        return False

    notes_entries = notes_paths.reported_notes_list(repo, "close commands")
    plan_file = pathlib.Path(plan).resolve() if plan else None
    return not any(
        review_credit.counts_for_credit(path, notes_entries) and (pathlib.Path(repo) / path).resolve() != plan_file
        for path in changed
    )


class Records:
    """The stored rows, read once, against the code as it stands now."""

    def __init__(self, repo, plan):
        self.repo = repo
        self.plan = plan
        self.tree = work_tree_id(repo)
        self.rows = read_records(repo)

    def finished(self, command, place=CHECKOUT):
        """The Record of the newest start of `command` in `place` on this code, or None when there is none or it has
        not ended."""
        for row in reversed(self.rows):
            if row["kind"] != STARTED or (row["command"], row["place"]) != (command, place):
                continue
            if not _same_work(self.repo, row["tree"], self.tree, self.plan):
                continue
            ends = (end for end in self.rows if end["kind"] == ENDED and end["run_id"] == row["run_id"])
            ended = next(ends, None)
            return Record(row, ended) if ended else None
        return None

    def verdict(self, item, record):
        """The newest verdict row of `item` on the run of `record`, or None."""
        for row in reversed(self.rows):
            if row["kind"] == VERDICT and (row["item"], row["run_id"]) == (item.text, record.run_id):
                return row
        return None


def _item_problem(records, item):
    if not item.command:
        return f"its command cannot be read ({item.problem})"

    record = records.finished(item.command)
    if record is None:
        return "no finished record on this code"
    verdict = records.verdict(item, record)
    if verdict is None:
        return "no verdict on the newest finished run"
    if not record.holds_line(verdict["line"]):
        return "the cited line is not a whole line of the newest log"

    if verdict["base_line"]:
        base = records.finished(item.command, BASE)
        if base is None or not base.holds_line(verdict["base_line"]):
            return "the cited base line is not in the newest finished base log"

    failed = record.ended["exit"] != 0 or verdict["verdict"] == FAIL
    if failed and not verdict["reason"].strip():
        return f"{record.outcome} with a `{verdict['verdict']}` verdict and no reason"
    return ""


def problem(repo, plan):
    """ "" when the close may rest on the records of every item the plan asks for, else one line each."""
    if plan is None:
        return ""
    try:
        records = Records(repo, plan)
        lines = []
        for item in plan_items(repo, plan):
            why = "" if item.left_out else _item_problem(records, item)
            if why:
                lines.append(f"item {item.number}: {why}: {item.text}")
    except (
        plan_format.PlanFormatError,
        worktree_snapshot.WorkTreeTreeError,
        RecordError,
        OSError,
        ValueError,
    ) as error:
        return f"the close run cannot be checked: {error}"

    if not lines:
        return ""
    return "\n".join([PROBLEM_HEADER, *lines])
