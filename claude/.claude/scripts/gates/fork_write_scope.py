#!/usr/bin/env python3
"""PreToolUse hook on Write: the code-fork agent writes only files inside a run folder.

code-fork runs the /code, /review (review-run) and /review findings= steps. A coder makes every repo edit; the
code-fork writes only its own handoff, findings, run notes and stop files in the run folder,
`git rev-parse --git-path code-phase`: a
`code-phase` directory whose parent is a git directory (it holds a HEAD file). A shell heredoc cannot carry that
text, because the safety gate reads a heredoc's body as command text. Any other agent, and the main session, passes
this check immediately.

One Write outside a run folder passes: a rewrite of only the `## Comments` section of an existing `00-ticket.md` that
leaves its criteria and issue sources as they were, which /close-branch makes inside a /code Close pass.

Its stop.md Write is blocked when the run is a /code resume whose source changed and nothing clears the block
(code/resume_review_gate.py): no review loop started, no review state file (stop_file_names.REVIEW_STATE_FILES) written
since the resume, and no passing targeted check of the resumed phase that covers the tree. A changed tree is blocked
once; an unreadable resume record or an unfingerprintable tree is blocked on every try until a review loop starts or
writes a state file. Once per resume it also blocks a stop.md whose `To go on:` line repeats the previous stop's with
nothing changed since the resume, until the stop carries a `Repeat stop: <step>` line.

Fail-closed: a crash in the gate's own imports exits 2 and names the gate, for every Write. Any crash while judging a
code-fork call exits 2 too. hook_input loads only for a code-fork call, and plan_format only for a code-fork Write to
00-ticket.md: the imports of hook_input alone triple the hook's time, and every Write in every session runs this hook.
"""

import json
import os
import pathlib
import sys

LIB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "lib")
sys.path.insert(0, LIB_DIR)
import import_guard

GATE_NAME = "fork-write-scope"
import_guard.guard(GATE_NAME, __name__, tool="Write")
from agent_names import FORK_AGENT_TYPE
from code_run_names import RUN_FOLDER_NAME
from plan_file_names import COMMENTS_HEADING, TICKET_FILE_NAME

BLOCK_TEXT = (
    f"[{GATE_NAME}] code-fork writes only files in its run folder, the path `git rev-parse "
    "--path-format=absolute --git-path code-phase` prints. {file_path} is outside it. Send any other edit "
    "to a coder."
)


def git_dir_folder(file_path, folder_name):
    """The ancestor folder of file_path named `folder_name` whose parent holds a git HEAD file (so the parent is a git
    dir), or None."""
    resolved = pathlib.Path(file_path).expanduser().resolve()
    for ancestor in resolved.parents:
        if ancestor.name != folder_name:
            continue
        if (ancestor.parent / "HEAD").is_file():
            return ancestor
    return None


def in_run_folder(file_path):
    """True when file_path sits under a `code-phase` directory whose parent holds a git HEAD file."""
    return git_dir_folder(file_path, RUN_FOLDER_NAME) is not None


def resume_review_reason(file_path, content=""):
    """The block text when file_path is stop.md of the run folder and a /code resume changed source that neither a
    review loop (started, or with a state file from stop_file_names.REVIEW_STATE_FILES) nor the resumed phase's passing
    targeted check covering the tree has cleared, or whose `content` repeats the previous stop's `To go on:` line with
    nothing changed and no `Repeat stop:` line, else None. Fail-open with no resume record (the run is not a resume).
    An unreadable record or a tree that cannot be fingerprinted is fail-closed here: the text names the review to run.
    Any other crash propagates to main, which fails closed and names the gate."""
    import stop_file_names

    resolved = pathlib.Path(file_path).expanduser().resolve()
    if resolved.name != stop_file_names.STOP_FILE or resolved.parent.name != RUN_FOLDER_NAME:
        return None
    sys.path.insert(0, os.path.join(os.path.dirname(LIB_DIR), "code"))
    import resume_review_gate

    return resume_review_gate.stop_write_block_reason(resolved, content)


def ticket_rewrite_problem(file_path, content):
    """Why writing `content` to the ticket at file_path does more than rewrite its Comments section, or None when it
    does only that."""
    import plan_format

    ticket = pathlib.Path(file_path).expanduser()
    if ticket.is_symlink() or not ticket.is_file():
        return "the ticket is not an existing regular file"
    if not isinstance(content, str):
        return "the Write holds no text"

    old_text = ticket.read_bytes().decode("utf-8")
    old_around = plan_format.text_around_section(old_text, COMMENTS_HEADING)
    new_around = plan_format.text_around_section(content, COMMENTS_HEADING)
    if old_around is None or new_around is None:
        return f"the old and the new text must each hold exactly one `{COMMENTS_HEADING}` heading"
    if old_around != new_around:
        return f"it changes text outside the `{COMMENTS_HEADING}` section"

    try:
        old_criteria = plan_format.ticket_entries(old_text, str(ticket))
        new_criteria = plan_format.ticket_entries(content, str(ticket))
    except plan_format.PlanFormatError as error:
        return f"the ticket's criteria cannot be read: {error}"
    if old_criteria != new_criteria:
        return "it changes the ticket's criteria"

    # The criteria owner is read from `Source:` lines anywhere in the ticket. Line numbers move with the section.
    old_lines = old_text.splitlines()
    new_lines = content.splitlines()
    old_sources = [(url, labels) for _number, url, labels in plan_format.issue_source_lines(old_lines)]
    new_sources = [(url, labels) for _number, url, labels in plan_format.issue_source_lines(new_lines)]
    if old_sources != new_sources:
        return "it changes the ticket's issue `Source:` lines"
    return None


def write_block_reason(payload, hook_input):
    """The block text for a code-fork Write outside a run folder that is no ticket Comments rewrite, or for stop.md
    of a /code resume that resume_review_reason blocks, else None."""
    tool_input = hook_input.tool_input_of(payload) or {}
    file_path = hook_input.edited_file_path(tool_input)
    if file_path and in_run_folder(file_path):
        content = tool_input.get("content", "")
        if not isinstance(content, str):
            content = ""
        return resume_review_reason(file_path, content)
    # The unstripped value: the name judged here must be the name the Write tool gets.
    named_file = tool_input.get("file_path")
    if isinstance(named_file, str) and os.path.basename(named_file) == TICKET_FILE_NAME:
        problem = ticket_rewrite_problem(named_file, tool_input.get("content"))
        if problem is None:
            return None
        block_text = BLOCK_TEXT.format(file_path=named_file)
        return f"{block_text} Only a rewrite of its `{COMMENTS_HEADING}` section passes: {problem}."
    return BLOCK_TEXT.format(file_path=file_path or "The Write names no file and")


def main():
    if os.environ.get("CLAUDE_SKIP_HOOKS"):
        return 0
    stdin_text = sys.stdin.buffer.read().decode("utf-8", "replace")
    payload = json.loads(stdin_text)
    if not isinstance(payload, dict):
        return 0
    if payload.get("agent_type") != FORK_AGENT_TYPE:
        return 0

    try:
        import hook_input

        reason = write_block_reason(payload, hook_input)
        if reason:
            hook_input.emit_decision("deny", reason)
    except Exception as error:
        # Fail-closed: any crash on the code-fork path blocks the Write and names the gate.
        sys.stderr.write(import_guard.crash_line(GATE_NAME, error, before_read=False))
        return 2
    return 0


if __name__ == "__main__":
    # The gate's imports and the code-fork path fail closed (exit 2); an unreadable stdin fails open (exit 0 with a
    # stderr line).
    try:
        exit_code = main()
    except Exception as crash:
        sys.stderr.write(f"{GATE_NAME}: could not read the hook input ({crash})\n")
        exit_code = 0
    sys.exit(exit_code)
