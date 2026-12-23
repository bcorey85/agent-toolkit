#!/usr/bin/env python3
"""Write a skill-owned file in the current worktree's /code run folder (<git dir>/code-phase).

Fallback when the harness's worktree-isolation check refuses Write to a bare-layout worktree's run folder.
Accepts only a file name from ALLOWED_FILES (never a path), enforces the same resume_review_gate check as
gates/fork_write_scope.py for stop.md, and writes atomically from stdin.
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
        "close-review-stop.md",
        code_run_names.CLOSE_RECAP_FILE,
        "close-review-loop.md",
        "close-review-notes.txt",
        "review-loop.md",
        "review-notes.txt",
        "seeded-loop.md",
        "pr-findings.json",
        "verifier-report.json",
    }
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "name",
        nargs="?",
        default=stop_file_names.STOP_FILE,
        help=f"run-folder file name to write (default: {stop_file_names.STOP_FILE})",
    )
    args = parser.parse_args(argv)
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

    deny = resume_review_gate.stop_write_block_reason(target, content)
    if deny:
        print(deny, file=sys.stderr)
        return 2

    script_utils.write_text_atomically(target, content)
    print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
