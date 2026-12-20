"""branch_row_store.py: the newest `branch_recap` row of a repo and branch, read from the local stream file."""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent)]
import script_utils
import telemetry_stream
from telemetry_stream import APPEND_ROW as APPEND_ROW

BRANCH_ROW_TYPE = "branch_recap"


def newest_row(top, branch):
    """The newest branch row of this repo and branch; None when the branch has none or the stream has no path."""
    try:
        path = telemetry_stream.local_path(BRANCH_ROW_TYPE)
    except telemetry_stream.NoLocalPathError:
        return None

    repo_name = script_utils.repo_name(top)
    rows = [
        row for row in script_utils.read_jsonl(path) if row.get("repo") == repo_name and row.get("branch") == branch
    ]
    return rows[-1] if rows else None
