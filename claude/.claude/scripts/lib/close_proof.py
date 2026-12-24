"""The close's record of the plan's commands: which items it asks for, the rows review/close_commands.py stores in
`full-check/close-records.jsonl` in the git dir, and why the close is refused on them. It reads facts only: what a
command is and what its output means is for the model that reads the log. A plan or store that cannot be read is a
problem, never a pass."""

import json
import os
import pathlib
import time
from typing import NamedTuple

import full_check_receipt
import gate_env
import notes_paths
import plan_format
import process_group
import review_credit
import script_utils
import worktree_snapshot
from ansi_text import strip_ansi

STORE_GIT_PATH = "full-check/close-records.jsonl"
STARTED, ENDED, VERDICT = "started", "ended", "verdict"
CHECKOUT, BASE = "checkout", "base"
PASS, FAIL, NO_COMMAND = "pass", "fail", "no-command"
ROW_KEYS = {
    STARTED: ("run_id", "command", "place", "tree", "base", "log", "at"),
    ENDED: ("run_id", "exit", "timed_out", "note", "env", "at"),
    VERDICT: ("item", "run_id", "run_of", "verdict", "line", "reason", "accepted_by", "base_line", "base_run_id", "at"),
}
PROBLEM_HEADER = "the close run does not cover every plan check (review/close_commands.py run, show, verdict):"


class RecordError(Exception):
    """The close's record cannot be read, or its base names no commit."""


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

    @property
    def killed(self):
        exit_code = self.ended["exit"]
        return exit_code is not None and process_group.is_stop_exit(exit_code)

    @property
    def kept_off(self):
        return self.ended is not None and self.ended["exit"] is None and not self.ended["timed_out"]

    def holds_line(self, line):
        """Whether `line` is a whole, non-blank line of the log, colors and outer spaces left out."""
        wanted = strip_ansi(line).strip()
        output = strip_ansi(self.log.read_text(errors="replace"))
        return bool(wanted) and any(wanted == logged.strip() for logged in output.splitlines())


class ItemRow(NamedTuple):
    """An item as the plan holds it. `skill` is the closing skill of its phase, "" in a feature phase. In a closing
    phase, `automated` is False outside an Automated Verification heading."""

    phase_id: str | None
    line: str
    skill: str = ""
    automated: bool = True


def _closing_rows(lines, phase_id, section):
    section_lines = lines[section["start"] : section["end"]]
    automated = dict(plan_format.automated_verification_rows(section_lines))
    boxes = {index: line for index, line in enumerate(section_lines) if plan_format.AUTOMATED_ITEM_BOX.match(line)}
    found = sorted({**boxes, **automated}.items())
    skill = plan_format.closing_skill(section["title"])
    return [ItemRow(phase_id, line, skill, index in automated) for index, line in found]


def _item_rows(lines, plan_name):
    """The ItemRow of every item of the plan, in file order."""
    spans, _ = plan_format.phase_spans(lines)
    if not spans:
        return [ItemRow(None, line) for _, line in plan_format.automated_verification_rows(lines, plan_name)]

    rows = []
    for phase_id, section in spans:
        if plan_format.closing_skill(section["title"]):
            rows += _closing_rows(lines, phase_id, section)
            continue
        found = plan_format.phase_verification_rows(lines, section, False, plan_name, phase_id)
        rows += [ItemRow(phase_id, line) for _, line in found]
    return rows


def _left_out(row, moved, command):
    tag = plan_format.deferred_verification_tag(row.line)
    if tag:
        return tag
    if plan_format.runs_no_command(row.line):
        return "N/A"
    if moved:
        return "its phase moved"
    if not row.skill:
        return ""
    if row.automated and (command or row.skill == plan_format.CLOSE_PASS_SKILL):
        return ""
    return "its closing skill checks it"


def plan_items(repo, plan):
    """Every Item of the plan, numbered in file order, the ones not asked for included."""
    text = pathlib.Path(plan).read_text()
    moved_ids = {entry["number"] for entry in plan_format.moved_phases(text, str(plan))}
    items = []
    for number, row in enumerate(_item_rows(text.splitlines(), str(plan)), 1):
        command, problem = plan_format.verification_item(row.line, repo)
        words = plan_format.automated_item_text(row.line)
        left_out = _left_out(row, row.phase_id in moved_ids, command)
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


def same_work(repo, saved_tree, tree, plan):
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


def check_env(repo, plan):
    """The environment the plan's commands run in."""
    plan_rel = os.path.relpath(plan, repo) if plan else None
    return gate_env.repo_check_env(repo, plan_rel)


def named_base_commit(repo, base, *, required=False):
    """The commit `base` names, or None when no base is given and none is `required`."""
    commit = full_check_receipt.resolve_check_base(repo, base)
    if not commit and (base or required):
        raise RecordError(f"--base names no commit: {base}")
    return commit


class Records:
    """The stored rows, read once, against the code and the environment as they stand now. A base run is read only for
    the commit `base` names."""

    def __init__(self, repo, plan, base=None):
        self.repo = repo
        self.plan = plan
        self.base = named_base_commit(repo, base)
        self.env = check_env(repo, plan)
        self.tree = work_tree_id(repo)
        self.rows = read_records(repo)

    def starts(self, command, place=CHECKOUT):
        """The Record of each start of `command` in `place` on this code, newest first."""
        for row in reversed(self.rows):
            if row["kind"] != STARTED or (row["command"], row["place"]) != (command, place):
                continue
            if place == BASE and row["base"] != self.base:
                continue
            if not same_work(self.repo, row["tree"], self.tree, self.plan):
                continue
            ends = (end for end in self.rows if end["kind"] == ENDED and end["run_id"] == row["run_id"])
            yield Record(row, next(ends, None))

    def changed_env_names(self, record):
        """The variables that differ from the run's. A run that stored no environment never matches."""
        if not record.ended["env"]:
            return ["the whole environment, which was not recorded"]
        current = gate_env.comparable_env_hashes(record.started["command"], self.env)
        return gate_env.differing_env_names(record.ended["env"], current)

    def finished(self, command, place=CHECKOUT):
        """The Record of the newest start, or None when there is none, it has not ended or its environment differs."""
        record = next(self.starts(command, place), None)
        if record is None or record.ended is None or self.changed_env_names(record):
            return None
        return record

    def started_here(self, command):
        return any(not record.kept_off for record in self.starts(command))

    def verdict(self, item):
        """The newest verdict row of `item`, or None."""
        rows = reversed(self.rows)
        return next((row for row in rows if row["kind"] == VERDICT and row["item"] == item.text), None)


def _missing_record(records, command):
    record = next(records.starts(command), None)
    names = records.changed_env_names(record) if record and record.ended else []
    if names:
        return f"its newest record on this code ran with other values of {', '.join(names)}"
    return "no finished record on this code"


def _pass_problem(record, verdict):
    if record.ended["exit"] is None:
        return f"{record.outcome}: a `pass` verdict needs a run that ended with an exit code"
    if record.killed:
        return f"{record.outcome}: a stop signal killed the command, so a `pass` verdict does not count"
    if record.ended["exit"] != 0 and not verdict["reason"]:
        return f"{record.outcome} with a `pass` verdict and no reason"
    return ""


def _fail_problem(records, item, record, verdict):
    """A failure stays open unless the base fails the same way or a person accepted it."""
    if not verdict["reason"] or not (verdict["accepted_by"] or verdict["base_line"]):
        return "a `fail` verdict needs --reason, with --base-line or --accepted-by"
    if verdict["accepted_by"]:
        return ""
    if record.killed:
        return f"{record.outcome}: a stop signal killed the command, so it needs --accepted-by"

    if not records.base:
        return "a verdict that cites a base line counts only for a named base commit; pass --base <the close's base>"
    base = records.finished(cited_command(item, verdict["run_of"]), BASE)
    if base is None or base.run_id != verdict["base_run_id"]:
        return "the cited base run is not the newest finished run of this base commit on this code"
    if record.ended["exit"] is None or base.ended["exit"] is None:
        return "a base comparison needs both runs to have ended with an exit code"
    if not base.holds_line(verdict["base_line"]):
        return "the cited base line is not a whole line of the base log"
    return ""


def cited_command(item, run_of):
    """The command whose run a verdict on `item` cites."""
    return run_of or item.command


def _no_command_problem(records, item, verdict):
    if item.command:
        return "the item names a command that can run here, so it needs a run"
    if not verdict["reason"]:
        return "`--no-command` needs --reason"
    if not same_work(records.repo, verdict["tree"], records.tree, records.plan):
        return "the code changed since its `--no-command` verdict"
    return ""


def verdict_problem(records, item, verdict):
    """Why the verdict row does not count for `item`, or "". Recording and reading a verdict both ask here."""
    if verdict["verdict"] == NO_COMMAND:
        return _no_command_problem(records, item, verdict)
    command = cited_command(item, verdict["run_of"])
    if verdict["run_of"] and records.started_here(item.command):
        return "the item's own command was started on this code, so only its own run can be cited"
    record = records.finished(command)
    if record is None:
        return _missing_record(records, command)
    if record.run_id != verdict["run_id"]:
        return "no verdict on the newest finished run"
    if not record.holds_line(verdict["line"]):
        return "the cited line is not a whole line of the newest log"
    if verdict["verdict"] == PASS:
        return _pass_problem(record, verdict)
    return _fail_problem(records, item, record, verdict)


def unread_command_text(item):
    return (
        f"its command cannot be read ({item.problem}); settle it with `verdict --run-of '<the command you ran>'`, "
        "or with `verdict --no-command --reason '<why no command applies>'`"
    )


def item_problem(records, item):
    verdict = records.verdict(item)
    if verdict:
        return verdict_problem(records, item, verdict)
    if not item.command:
        return unread_command_text(item)
    if records.finished(item.command) is None:
        return _missing_record(records, item.command)
    return "no verdict on the newest finished run"


def problem(repo, plan, base=None):
    """ "" when the close may rest on the records of every item the plan asks for, else one line each. `base` is the
    close's base revision."""
    if plan is None:
        return ""
    try:
        records = Records(repo, plan, base)
        lines = []
        for item in plan_items(repo, plan):
            why = "" if item.left_out else item_problem(records, item)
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
