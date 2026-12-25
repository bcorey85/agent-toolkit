"""ci_run.py: a gh call that prints JSON."""

import itertools
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import script_utils

GH_TIMEOUT_SECONDS = 30
GH_QUIET_ENVIRONMENT = {"GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"}


def gh_label(arguments):
    """`gh` and the words of the gh arguments before the first option, for a message: `gh run view 7`."""
    words = list(itertools.takewhile(lambda word: not word.startswith("--"), arguments))
    return " ".join(["gh", *words])


def read_gh_json(repo, arguments, timeout):
    """Run `gh <arguments>` in the repo with no prompt, no update notice and an empty stdin, and read its JSON.
    (the parsed value, "") or (None, why it could not be read); a JSON `null` also parses to None with no why, so a
    caller tells a failure by the why. A gh that runs past `timeout` seconds is killed with its process group."""
    label = gh_label(arguments)
    environment = {**os.environ, **GH_QUIET_ENVIRONMENT}
    try:
        finished = script_utils.run_process(["gh", *arguments], repo, stdin="", timeout=timeout, env=environment)
    except OSError as error:
        return None, f"gh could not start: {error}"

    if finished.code is None:
        return None, f"{label} ran past {round(timeout, 1):g} seconds"

    if finished.code != 0:
        detail = script_utils.one_line(finished.stderr.strip() or finished.stdout)
        return None, f"{label} exited {finished.code}: {detail}"

    try:
        return json.loads(finished.stdout), ""
    except ValueError as error:
        return None, f"{label} printed no JSON: {error}"
