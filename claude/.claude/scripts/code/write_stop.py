#!/usr/bin/env python3
"""Write a skill-owned file in the current worktree's /code run folder (<git dir>/code-phase).

Fallback when the harness's worktree-isolation check refuses Write to a bare-layout worktree's run folder.
Accepts only a file name from ALLOWED_FILES, or a /review findings= run's stamped findings or loop-end file (never a
path), and writes atomically from stdin. --repo writes into the run folder of <path>.

    write_stop.py <file> [--repo <path>]
    write_stop.py --start <file> [<file>] [--repo <path>]

moves a review run's old files to their .prev.md names (stop_file_names.REVIEW_RUN_FILES), so the run's next Write of
each name is new. It reads no stdin. Any other name exits 2 and nothing moves; a failed move exits 1. --repo moves the
files of the run folder of <path> in place of the current directory's.
"""

import argparse
import os
import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]

import code_run_folder
import code_run_names
import script_utils
import stop_file_names

ALLOWED_FILES = frozenset(
    {
        stop_file_names.STOP_FILE,
        stop_file_names.REVIEW_STOP_FILE,
        stop_file_names.CLOSE_REVIEW_STOP_FILE,
        code_run_names.CLOSE_RECAP_FILE,
        *stop_file_names.REVIEW_STATE_FILES,
        stop_file_names.RUN_NOTES_FILE,
        "review-notes.txt",
        stop_file_names.SEEDED_STATE_FILE,
        "pr-findings.json",
    }
)
# The stamp is `date -u +%Y%m%dT%H%M%SZ`.
STAMPED_PREFIXES = (stop_file_names.SEEDED_FINDINGS_PREFIX, stop_file_names.LOOP_END_PREFIX)
STAMPED_FILE = re.compile(rf"(?:{'|'.join(map(re.escape, STAMPED_PREFIXES))})[0-9]{{8}}T[0-9]{{6}}Z\.json")


def move_review_run_files_aside(names, repo):
    """The --start mode: the exit code of moving each named file that exists to its moved-aside name."""
    for name in names:
        if name not in stop_file_names.REVIEW_RUN_FILES:
            own_files = ", ".join(sorted(stop_file_names.REVIEW_RUN_FILES))
            print(
                f"write_stop: {name!r} is not a review run's own file (a /code phase's file may hold its pending "
                f"asks); --start moves only a review run's own files ({own_files}).",
                file=sys.stderr,
            )
            return 2

    folder = code_run_folder.phase_dir(repo, caller="write_stop")
    exit_code = 0
    for name in names:
        current_file = folder / name
        if not current_file.is_file():
            continue
        previous_name = stop_file_names.PREVIOUS_NAMES[name]
        script_utils.move_aside(folder, name, previous_name, "write_stop")
        if current_file.is_file():
            exit_code = 1
            continue
        print(f"moved {current_file} to {folder / previous_name}; any asks it held are still readable there")
    return exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "name",
        nargs="?",
        default=stop_file_names.STOP_FILE,
        help=f"run-folder file name to write (default: {stop_file_names.STOP_FILE})",
    )
    parser.add_argument("--start", nargs="+", metavar="FILE", help="move a review run's old files aside")
    parser.add_argument("--repo", metavar="PATH", help="the reviewed repo (default: the current one)")
    args = parser.parse_args(argv)
    repo = os.getcwd() if args.repo is None else args.repo
    if args.start:
        return move_review_run_files_aside(args.start, repo)
    if args.name not in ALLOWED_FILES and not STAMPED_FILE.fullmatch(args.name):
        stamped = (f"{prefix}<stamp>.json" for prefix in STAMPED_PREFIXES)
        allowed = ", ".join(sorted([*ALLOWED_FILES, *stamped]))
        print(f"write_stop: {args.name!r} is not an allowed run-folder file name (allowed: {allowed})", file=sys.stderr)
        return 2

    folder = code_run_folder.phase_dir(repo, caller="write_stop")
    folder.mkdir(parents=True, exist_ok=True)
    target = (folder / args.name).resolve()
    content = sys.stdin.read()
    if not content.strip():
        print("write_stop: stdin is empty; nothing written", file=sys.stderr)
        return 2

    script_utils.write_text_atomically(target, content)
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
