#!/usr/bin/env python3
"""List phase and close stops waiting for a person, oldest first. A commit or a clock cannot tell us who replied.

A stop ends on its `Waiting:` line and then its `Task:` line; an older one has the mark on line 1.

--check validates one stop and keeps a copy of it in `stops/` beside it, so a later stop does not end its text."""

import argparse
import os
import re
import stat
import sys
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import code_run_folder
import script_core
import script_utils
from git_calls import REPO_ENVIRONMENT_NAMES
from plan_sections import PHASE_ID, PHASE_RISK
from stop_file_names import CLOSE_REVIEW_STOP_FILE, EARLIER_STOPS_FOLDER, RUN_NOTES_FILE, STOP_FILE

HEADER = re.compile(rf"Waiting: (yes|no) (\S+) ({PHASE_ID}|close|hold|\?) ({PHASE_RISK}|\?) ([0-9]+|\?) ([0-9]+|\?)")
# A misplaced or damaged mark isn't an old stop. Only a full HEADER can say the wait ended.
MARK = re.compile(r"^[\W_]*waiting(?:[\s*_]*[:=]|[\W_]+(?:yes|no)\b|\s*$)", re.I)


class MissingMarkError(ValueError):
    """Readable but predates the waiting field, or has lost it altogether."""


@dataclass(frozen=True)
class Stop:
    written: float
    waiting: bool
    task: str
    branch: str
    label: str
    risk: str
    size: str
    asks: str
    path: Path


def read_file(path):
    """Missing is normal. A dangling link, pipe or bad text isn't a missing file."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{path.name}: not a regular file")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeError as error:
        raise ValueError(f"{path.name}: invalid UTF-8") from error
    if not text.strip() or "\0" in text:
        raise ValueError(f"{path.name}: empty or binary")
    return info.st_mtime, text.splitlines()


def stop_label(name, phase):
    if name == CLOSE_REVIEW_STOP_FILE and phase in ("close", "hold"):
        return "Close" if phase == "close" else "Close hold"
    if name == STOP_FILE and phase != "close":
        return phase if phase in ("hold", "?") else f"Phase {phase}"
    raise ValueError("Waiting: line: wrong stop for this file")


def mark_places(lines):
    """Where the mark may stand: on line 1, or right above the `Task:` line that ends the stop."""
    filled = [i for i, line in enumerate(lines) if line.strip()]
    if len(filled) > 1 and lines[filled[-1]].startswith("Task:"):
        return (0, filled[-2])
    return (0,)


def read_stop(path):
    if path.parent.is_symlink():
        raise ValueError("run folder is a symlink")
    record = read_file(path)
    if record is None:
        return None
    written, lines = record
    marks = [i for i, line in enumerate(lines) if MARK.match(line)]
    if not marks:
        raise MissingMarkError("missing Waiting: line")
    mark = marks[0]
    match = HEADER.fullmatch(lines[mark])
    if len(marks) > 1 or mark not in mark_places(lines) or not match or not lines[mark].isprintable():
        raise ValueError("expected one valid Waiting: line, on line 1 or right above a last Task: line")
    tasks = [line for line in lines if line.startswith("Task:")]
    if len(tasks) != 1 or not tasks[0].removeprefix("Task:").strip():
        raise ValueError("expected one Task: line")
    if not any(line.strip() and line not in (lines[mark], tasks[0]) for line in lines):
        raise ValueError("missing stop body")
    waiting, branch, phase, risk, size, asks = match.groups()
    return Stop(written, waiting == "yes", tasks[0], branch, stop_label(path.name, phase), risk, size, asks, path)


def check_worktree(stop):
    checkout = script_utils.checkout_for_git_dir(stop.path.parent.parent)
    if not checkout or code_run_folder.phase_dir_or_none(checkout) != stop.path.parent:
        raise ValueError("not the run folder of a current checkout")
    branch = script_utils.current_branch(checkout, timeout=5)
    if not branch or branch != stop.branch:
        raise ValueError(f"stop on {stop.branch}, now {branch or 'unknown or detached'}")
    if stop.path.name == STOP_FILE:
        notes = read_file(stop.path.with_name(RUN_NOTES_FILE))
        if notes and notes[1][0] != stop.task:
            raise ValueError(f"{RUN_NOTES_FILE}:1: different or missing Task:")
    return checkout


def find_repos(roots, errors):
    """Walk grouping folders, not product trees. Include the current repo outside ~/dev too."""
    excluded = script_utils.bench_repos_root()
    if not roots:
        current = script_utils.repo_root(Path.cwd(), timeout=5)
        if current and not current.is_relative_to(excluded):
            yield current
    for root in roots or [Path.home() / "dev"]:
        if roots and (checkout := script_utils.repo_root(root, timeout=5)):
            yield checkout
            continue
        for folder, dirs, files in os.walk(root, onerror=errors.append):
            path = Path(folder)
            if not roots and path == excluded:
                dirs.clear()
            elif ".git" in dirs or ".git" in files or script_core.is_bare_repo(path):
                dirs.clear()
                yield path


def find_run_folders(roots, errors):
    seen = set()
    for repo in find_repos(roots, errors):
        try:
            for folder in code_run_folder.phase_dirs(repo):
                if folder not in seen:
                    seen.add(folder)
                    yield folder
        except (OSError, RuntimeError, script_utils.GitCallError) as error:
            errors.append(error)


def find_stop_paths(roots, errors):
    for folder in find_run_folders(roots, errors):
        try:
            if not roots and folder.is_dir():
                checkout = script_utils.checkout_for_git_dir(folder.parent)
                if checkout and checkout.is_relative_to(script_utils.bench_repos_root()):
                    continue
        except (OSError, ValueError, RuntimeError) as error:
            errors.append(f"{folder}: {error}")
        yield folder / STOP_FILE
        yield folder / CLOSE_REVIEW_STOP_FILE


def collect(roots):
    stops = []
    unmarked = []
    errors = []
    for path in find_stop_paths(roots, errors):
        try:
            stop = read_stop(path)
            if stop and stop.waiting:
                stops.append((stop, check_worktree(stop)))
        except MissingMarkError:
            unmarked.append(script_utils.current_branch(path.parent.parent, timeout=5) or str(path))
        except (ValueError, OSError, RuntimeError) as error:
            errors.append(f"{path}: {error}")
    return sorted(stops, key=lambda row: row[0].written), unmarked, errors


def format_age(seconds):
    minutes = int(seconds // 60)
    if minutes < 0:
        return "?"
    if minutes < 60:
        return f"{minutes}m"
    if minutes < 1440:
        return f"{minutes // 60}h{minutes % 60:02d}m"
    return f"{minutes // 1440}d{minutes // 60 % 24:02d}h"


def display(value):
    text = str(value).replace(f"{Path.home()}/", "~/")
    return "".join(char if char.isprintable() else ascii(char)[1:-1] for char in text)


def show(stops, unmarked, errors):
    if stops:
        print(f"{'AGE':7} {'BRANCH':27} {'STOP':10} {'RISK':5} {'CODE±':>7}  ASKS")
        now = time.time()
        for stop, checkout in stops:
            age = format_age(now - stop.written)
            print(f"{age:7} {stop.branch:27} {stop.label:10} {stop.risk:5} {stop.size:>7}  {stop.asks}")
            print(f"        {display(checkout)}")
    if errors:
        print("Incomplete: check these stops or locations (not counted above):")
        for error in errors:
            print(f"! {display(error)}")
    elif not stops:
        print("No marked waits." if unmarked else "No phase or close stops waiting in the searched repositories.")
    if unmarked:
        print(f"Unmarked: {len(unmarked)} (current branches: {display(', '.join(sorted(set(unmarked))))})")


def text_without_mark(path):
    return [line for line in path.read_text(encoding="utf-8").splitlines() if not HEADER.fullmatch(line)]


def keep_copy(stop):
    """Save an accepted stop under its time and phase. A reply turns only its mark to `no`: no new copy."""
    folder = stop.path.with_name(EARLIER_STOPS_FOLDER)
    folder.mkdir(exist_ok=True)
    text = text_without_mark(stop.path)
    if any(text_without_mark(kept) == text for kept in folder.glob("*.md")):
        return
    written = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(stop.written))
    label = re.sub(r"[^a-z0-9]+", "-", stop.label.lower()).strip("-") or "unknown"
    script_core.write_text_atomically(folder / f"{written}-{label}.md", stop.path.read_text(encoding="utf-8"))


def check_code_blocks(path):
    """Each code block of a new stop names its language; a stop with its mark on line 1 is from before that rule."""
    lines = path.read_text(encoding="utf-8").splitlines()
    failures = [] if HEADER.fullmatch(lines[0]) else script_utils.plain_fence_failures(lines)
    if failures:
        raise ValueError("; ".join(failures))


def check_stop(path):
    try:
        stop = read_stop(path.absolute())
        if not stop:
            raise ValueError("missing stop file")
        check_worktree(stop)
        check_code_blocks(stop.path)
        keep_copy(stop)
    except (ValueError, OSError, RuntimeError) as error:
        print(display(f"{path}: {error}"), file=sys.stderr)
        return 1
    print("waiting" if stop.waiting else "not waiting")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="*", type=Path, help="search here instead of ~/dev (except evals) and this repo")
    parser.add_argument("--check", type=Path, metavar="STOP", help="validate one stop in its run folder")
    args = parser.parse_args()
    if any(os.environ.get(name) for name in REPO_ENVIRONMENT_NAMES):
        parser.error("unset Git directory overrides before searching across repositories")
    if args.check:
        if args.roots:
            parser.error("give search roots or --check, not both")
        return check_stop(args.check)
    stops, unmarked, errors = collect(args.roots)
    show(stops, unmarked, errors)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
