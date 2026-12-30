#!/usr/bin/env python3
"""Record, list and verify the rulings of a task, or list those of the checked-out branch.

    phase_rulings.py record <repo> [--task <task>] --by user|session --scope <scope> --ruling <text>
    phase_rulings.py list <repo> [--task <task>] [--by user|session]
    phase_rulings.py verify <repo> --task <task> --by user|session [--id <id>]

Rulings live in `<run folder>/rulings.jsonl` (`git rev-parse --git-path code-phase`), each with its branch and the
task it was given for: the plan file, else the ticket id, else the name on the `Task:` line of run-notes.txt. `verify`,
and `list` with a task, show only the rows of that task (empty / exit 1). `list` without a task shows every row of the
checked-out branch; on main, on master and on a detached HEAD only those recorded at the commit that is checked out,
because work there ends with a commit. A malformed `rulings.jsonl` fails loudly (exit 2).
"""

import argparse
import datetime
import json
import os
import pathlib
import sys
import uuid

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / folder) for folder in ("lib", "code")]
import code_run_folder
import code_run_names
import plan_format
import script_utils

CALLER = "phase_rulings"
VALID_ACTORS = ("user", "session")
TRUNK_BRANCHES = ("main", "master")
REQUIRED_STR_FIELDS = ("id", "scope", "ruling", "recorded_at")


class RulingFormatError(ValueError):
    """A malformed rulings.jsonl row."""


def _single_line(value, label):
    if "\n" in value or "\r" in value:
        raise ValueError(f"{label} must be a single line with no newline characters")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{label} must not be empty")
    return cleaned


def _run_folder_or_raise(repo):
    folder = code_run_folder.phase_dir_or_none(repo)
    if folder is None:
        raise ValueError(f"{repo} is not inside a git checkout")
    return folder


def _task_key(repo, task):
    """One spelling per task: the absolute plan file for a path that exists, else the name as given."""
    name = _single_line(task, "--task")
    path = pathlib.Path(repo) / name
    if not path.exists():
        return name
    return str(plan_format.plan_file_of(path).resolve())


def _validate_row(raw, path, line_number):
    if not isinstance(raw, dict):
        raise RulingFormatError(f"{path}:{line_number}: expected a JSON object")
    actor = raw.get("by")
    if actor not in VALID_ACTORS:
        raise RulingFormatError(f"{path}:{line_number}: `by` must be one of {VALID_ACTORS}, got {actor!r}")
    for field in REQUIRED_STR_FIELDS:
        value = raw.get(field)
        if not isinstance(value, str) or not value.strip():
            raise RulingFormatError(f"{path}:{line_number}: missing or empty `{field}`")
    return raw


def _read_rulings(path):
    if not path.is_file():
        return []
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as error:
            raise RulingFormatError(f"{path}:{line_number}: invalid JSON: {error.msg}") from error
        rows.append(_validate_row(parsed, path, line_number))
    return rows


def _rulings_by(repo, actor):
    rows = _read_rulings(_run_folder_or_raise(repo) / code_run_names.RULINGS_FILE)
    return [row for row in rows if actor is None or row["by"] == actor]


def _rulings_of_task(repo, task, actor):
    task_key = _task_key(repo, task)
    return [row for row in _rulings_by(repo, actor) if row.get("task") == task_key]


def _head_commit(repo):
    return script_utils.git_output(repo, "rev-parse", "--verify", "--quiet", "HEAD") or None


def _rulings_of_branch(repo, actor):
    branch = script_utils.current_branch(repo) or None
    rows = [row for row in _rulings_by(repo, actor) if "branch" in row and row["branch"] == branch]
    if branch and branch not in TRUNK_BRANCHES:
        return rows
    head = _head_commit(repo)
    return [row for row in rows if row.get("head") == head]


def _record(repo, task, actor, scope, ruling):
    run_folder = _run_folder_or_raise(repo)
    entry = {
        "id": uuid.uuid4().hex[:12],
        "by": actor,
        "scope": _single_line(scope, "--scope"),
        "ruling": _single_line(ruling, "--ruling"),
        "task": _task_key(repo, task) if task is not None else None,
        "branch": script_utils.current_branch(repo) or None,
        "head": _head_commit(repo),
        "session_id": os.environ.get("CLAUDE_CODE_SESSION_ID") or None,
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    script_utils.append_jsonl(run_folder / code_run_names.RULINGS_FILE, entry)
    print(json.dumps(entry))
    return 0


def _list(repo, task, actor):
    rows = _rulings_of_branch(repo, actor) if task is None else _rulings_of_task(repo, task, actor)
    print(json.dumps(rows))
    return 0


def _verify(repo, task, actor, ruling_id):
    matched = _rulings_of_task(repo, task, actor)
    if ruling_id is not None:
        found = next((row for row in matched if row["id"] == ruling_id), None)
        if found is None:
            print(f"{CALLER}: no verified `{actor}` ruling with id `{ruling_id}` for this task", file=sys.stderr)
            return 1
        print(json.dumps(found))
        return 0
    if not matched:
        print(f"{CALLER}: no verified `{actor}` ruling recorded for this task", file=sys.stderr)
        return 1
    print(json.dumps(matched))
    return 0


def _rulings_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="verb", required=True)

    rec = sub.add_parser("record", help="record a ruling")
    rec.add_argument("repo", help="path inside the target git checkout")
    rec.add_argument("--by", required=True, choices=VALID_ACTORS)
    rec.add_argument("--scope", required=True, help="what the ruling covers (e.g. dependency, AC2)")
    rec.add_argument("--ruling", required=True, help="the decision text")

    lst = sub.add_parser("list", help="list the rulings of a task, else of the branch")
    lst.add_argument("repo", help="path inside the target git checkout")
    lst.add_argument("--by", choices=VALID_ACTORS)

    ver = sub.add_parser("verify", help="exit 0 only when a verified ruling exists for the task")
    ver.add_argument("repo", help="path inside the target git checkout")
    ver.add_argument("--by", required=True, choices=VALID_ACTORS)
    ver.add_argument("--id", dest="ruling_id", help="specific ruling id to verify")

    for verb in (rec, lst, ver):
        verb.add_argument(
            "--task",
            required=verb is ver,
            help="the plan file, else the ticket id, else the `Task:` name in run-notes.txt",
        )
    return parser


def main(argv=None):
    args = _rulings_parser().parse_args(argv)
    repo = script_utils.repo_root(args.repo)
    if repo is None:
        print(f"{CALLER}: {args.repo} is not inside a git checkout", file=sys.stderr)
        return 2
    try:
        if args.verb == "record":
            return _record(repo, args.task, args.by, args.scope, args.ruling)
        if args.verb == "list":
            return _list(repo, args.task, args.by)
        return _verify(repo, args.task, args.by, args.ruling_id)
    except (RulingFormatError, ValueError, OSError) as error:
        print(f"{CALLER}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
