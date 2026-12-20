#!/usr/bin/env python3
"""Where the review-row logger scripts are, and one call of a logger script."""

import subprocess

import script_utils

FAILURE_DETAIL_CHARACTERS = 400
DESC_PREFIX = "desc="
# One argv word holds at most 128 KB; a longer text goes to the logger on stdin.
ARGV_DESC_LIMIT_BYTES = 100_000


def finding_logger():
    return script_utils.toolkit_script("LOG_REVIEW_FINDING_SCRIPT", "skills/review/log-review-finding")


def metrics_logger():
    return script_utils.toolkit_script("LOG_REVIEW_METRICS_SCRIPT", "skills/review/log-review-metrics")


def desc_word(title, body):
    """The logger's desc argument: the title, then a blank line and the body when the body is not blank."""
    if not body.strip():
        return f"desc={title}"
    return f"desc={title}\n\n{body}"


def desc_to_stdin(argv):
    """(argv, stdin text): a desc= word too long for one argv word becomes `desc=-` and its text goes to stdin."""
    for position, word in enumerate(argv):
        text = word.removeprefix(DESC_PREFIX)
        is_long_desc = word.startswith(DESC_PREFIX) and len(text.encode("utf-8")) > ARGV_DESC_LIMIT_BYTES
        if is_long_desc:
            return [*argv[:position], f"{DESC_PREFIX}-", *argv[position + 1 :]], text
    return list(argv), None


def finding_failure_stderr(arguments, cwd):
    """Escape summaries need the full stderr on failure (even empty), without stdout."""
    argv, stdin_text = desc_to_stdin(["bash", finding_logger(), *arguments])
    result = subprocess.run(argv, cwd=cwd, input=stdin_text, capture_output=True, text=True)
    return None if result.returncode == 0 else result.stderr


def call_logger(argv, cwd, timeout=None):
    """None when the logger exited 0, else a failure text with the end of its output."""
    argv, stdin_text = desc_to_stdin(argv)
    try:
        code, output = script_utils.run_command(argv, cwd=cwd, stdin=stdin_text, timeout=timeout)
    except OSError as error:
        return f"logger failed: cannot run {argv[0]}: {error}"
    if code == 0:
        return None
    detail = script_utils.one_line(output[-FAILURE_DETAIL_CHARACTERS:], FAILURE_DETAIL_CHARACTERS)
    return f"logger failed (exit {code}): {detail}"
