#!/usr/bin/env python3
"""Record and verify relayed user rulings for a run.

    phase_rulings.py record <repo> --by user|session --scope <scope> --ruling <text>
    phase_rulings.py list <repo> [--by user|session]
    phase_rulings.py verify <repo> --by user|session [--id <id>]

Rulings live in `<run folder>/rulings.jsonl` (`git rev-parse --git-path code-phase`) and are stamped with the
current run's id: the `run_id` of /code's `start.json`, or with no `start.json` the `review-run.id` of the newest
/review or /close-branch run. A run accepts a relayed user approval only when `list --by user` or `verify --by user`
confirms it for that id. With neither file it fails closed (empty / exit 1); a malformed `start.json`,
`review-run.id` or `rulings.jsonl` fails loudly (exit 2).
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
import run_notes_owner
import script_utils

CALLER = "phase_rulings"
VALID_ACTORS = ("user", "session")
REQUIRED_STR_FIELDS = ("id", "scope", "ruling", "recorded_at")


class RulingFormatError(ValueError):
    """A malformed rulings.jsonl row, start.json or review-run.id."""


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


def _review_run_id(run_folder):
    id_path = run_folder / code_run_names.REVIEW_RUN_ID_FILE
    if not id_path.is_file():
        return None
    run_id = id_path.read_text(encoding="utf-8").strip()
    if not run_id:
        raise RulingFormatError(f"{id_path}: expected a run id, got an empty file")
    return run_id


def _current_run_id(run_folder):
    start_path = run_folder / run_notes_owner.START_FILE
    if not start_path.is_file():
        return _review_run_id(run_folder)
    try:
        record = json.loads(start_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise RulingFormatError(f"{start_path}: invalid JSON: {error.msg}") from error
    if not isinstance(record, dict):
        raise RulingFormatError(f"{start_path}: expected a JSON object")
    run_id = record.get("run_id")
    if run_id is not None and (not isinstance(run_id, str) or not run_id.strip()):
        raise RulingFormatError(f"{start_path}: `run_id` must be a non-empty string")
    return run_id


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
    run_id = raw.get("run_id")
    if run_id is not None and (not isinstance(run_id, str) or not run_id.strip()):
        raise RulingFormatError(f"{path}:{line_number}: `run_id` must be a non-empty string or null")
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


def _filter_current(rows, current_run_id, actor=None):
    if current_run_id is None:
        return []
    return [row for row in rows if row.get("run_id") == current_run_id and (actor is None or row["by"] == actor)]


def _record(repo, actor, scope, ruling):
    run_folder = _run_folder_or_raise(repo)
    entry = {
        "id": uuid.uuid4().hex[:12],
        "by": actor,
        "scope": _single_line(scope, "--scope"),
        "ruling": _single_line(ruling, "--ruling"),
        "run_id": _current_run_id(run_folder),
        "session_id": os.environ.get("CLAUDE_CODE_SESSION_ID") or None,
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    script_utils.append_jsonl(run_folder / code_run_names.RULINGS_FILE, entry)
    print(json.dumps(entry))
    return 0


def _list(repo, actor):
    run_folder = _run_folder_or_raise(repo)
    current_run_id = _current_run_id(run_folder)
    rows = _read_rulings(run_folder / code_run_names.RULINGS_FILE)
    matched = _filter_current(rows, current_run_id, actor=actor)
    print(json.dumps(matched))
    return 0


def _verify(repo, actor, ruling_id):
    run_folder = _run_folder_or_raise(repo)
    current_run_id = _current_run_id(run_folder)
    rows = _read_rulings(run_folder / code_run_names.RULINGS_FILE)
    matched = _filter_current(rows, current_run_id, actor=actor)
    if ruling_id is not None:
        found = next((row for row in matched if row["id"] == ruling_id), None)
        if found is None:
            print(f"{CALLER}: no verified `{actor}` ruling with id `{ruling_id}` for this run", file=sys.stderr)
            return 1
        print(json.dumps(found))
        return 0
    if not matched:
        print(f"{CALLER}: no verified `{actor}` ruling recorded for this run", file=sys.stderr)
        return 1
    print(json.dumps(matched))
    return 0


def _rulings_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="verb", required=True)

    rec = sub.add_parser("record", help="record a ruling for the current run")
    rec.add_argument("repo", help="path inside the target git checkout")
    rec.add_argument("--by", required=True, choices=VALID_ACTORS)
    rec.add_argument("--scope", required=True, help="what the ruling covers (e.g. dependency, AC2)")
    rec.add_argument("--ruling", required=True, help="the decision text")

    lst = sub.add_parser("list", help="list verified rulings for the current run")
    lst.add_argument("repo", help="path inside the target git checkout")
    lst.add_argument("--by", choices=VALID_ACTORS)

    ver = sub.add_parser("verify", help="exit 0 only when a verified ruling exists for the current run")
    ver.add_argument("repo", help="path inside the target git checkout")
    ver.add_argument("--by", required=True, choices=VALID_ACTORS)
    ver.add_argument("--id", dest="ruling_id", help="specific ruling id to verify")
    return parser


def main(argv=None):
    args = _rulings_parser().parse_args(argv)
    repo = script_utils.repo_root(args.repo)
    if repo is None:
        print(f"{CALLER}: {args.repo} is not inside a git checkout", file=sys.stderr)
        return 2
    try:
        if args.verb == "record":
            return _record(repo, args.by, args.scope, args.ruling)
        if args.verb == "list":
            return _list(repo, args.by)
        return _verify(repo, args.by, args.ruling_id)
    except (RulingFormatError, ValueError, OSError) as error:
        print(f"{CALLER}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
