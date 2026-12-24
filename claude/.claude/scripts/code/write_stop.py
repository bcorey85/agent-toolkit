#!/usr/bin/env python3
"""Write a skill-owned file in the current worktree's /code run folder (<git dir>/code-phase).

Fallback when the harness's worktree-isolation check refuses Write to a bare-layout worktree's run folder.
Accepts only a file name from ALLOWED_FILES (never a path), enforces the same resume_review_gate check as
gates/fork_write_scope.py for stop.md, and writes atomically from stdin.

    write_stop.py --start <file> [<file>] [--repo <path>]

moves a review run's old files to their .prev.md names (stop_file_names.REVIEW_RUN_FILES), so the run's next Write of
each name is new. It reads no stdin. Any other name exits 2 and nothing moves; a failed move exits 1. --repo moves the
files of the run folder of <path> in place of the current directory's. A write takes no --repo (exit 2): the review
check (lib/fork_review_commands.py) recognizes only the bare write form.

--start also renews the review run id (code_run_folder.renew_review_run_id), except for a close review, whose run
starts at `close_state.py preflight`.
"""

import argparse
import os
import pathlib
import sys

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / folder) for folder in ("lib", "code")]

import code_run_folder
import code_run_names
import resume_review_gate
import script_utils
import stop_file_names

ALLOWED_FILES = frozenset(
    {
        stop_file_names.STOP_FILE,
        stop_file_names.REVIEW_STOP_FILE,
        stop_file_names.CLOSE_REVIEW_STOP_FILE,
        code_run_names.CLOSE_RECAP_FILE,
        *stop_file_names.REVIEW_STATE_FILES,
        "close-review-notes.txt",
        "review-notes.txt",
        stop_file_names.SEEDED_STATE_FILE,
        "pr-findings.json",
        "verifier-report.json",
    }
)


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
    if stop_file_names.CLOSE_REVIEW_STATE_FILE not in names:
        code_run_folder.renew_review_run_id(repo)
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
    parser.add_argument("--repo", metavar="PATH", help="with --start: the reviewed repo (default: the current one)")
    args = parser.parse_args(argv)
    if args.repo is not None and not args.start:
        parser.error("--repo is valid only with --start")
    if args.start:
        repo = os.getcwd() if args.repo is None else args.repo
        return move_review_run_files_aside(args.start, repo)
    if args.name not in ALLOWED_FILES:
        allowed = ", ".join(sorted(ALLOWED_FILES))
        print(f"write_stop: {args.name!r} is not an allowed run-folder file name (allowed: {allowed})", file=sys.stderr)
        return 2

    folder = code_run_folder.phase_dir(os.getcwd(), caller="write_stop")
    folder.mkdir(parents=True, exist_ok=True)
    target = (folder / args.name).resolve()
    content = sys.stdin.read()
    if not content.strip():
        print("write_stop: stdin is empty; nothing written", file=sys.stderr)
        return 2

    block_reason = resume_review_gate.stop_write_block_reason(target, content)
    if block_reason:
        print(block_reason, file=sys.stderr)
        return 2

    script_utils.write_text_atomically(target, content)
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
