#!/usr/bin/env python3
"""open_page.py: open a Markdown page for the user to comment on or approve, in herdr's annotate view.

Usage: open_page.py FILE [SESSION]

The page fills the tab of this session's pane, or the tab of SESSION's pane when a lane names the session it reports
to. The user's comments or approval arrive as the next message in the pane that ran this command, a lane's own too.

Prints `opened: <path>` when herdr took the page, else `not opened (<why>): <path>`, for the caller to give the user
the path. Both exit 0. Exit 2 with a message on stderr when FILE is no file.
"""

import json
import os
import pathlib
import subprocess
import sys

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR.parent / "lib"))
from herdr_agents import herdr_api

EXIT_USAGE = 2


def pane_of_session(name):
    """The herdr pane of the live session `name`, or None when it has none."""
    finished = subprocess.run(
        [sys.executable, str(TOOLS_DIR / "session_pane.py"), "resolve", name], capture_output=True, text=True
    )
    if finished.returncode != 0:
        return None
    answer = json.loads(finished.stdout)
    return answer["pane_id"] if answer["via"] == "session" else None


def not_opened(why, page):
    print(f"not opened ({why}): {page}")
    return 0


def main(argv):
    if len(argv) not in (2, 3) or not os.path.isfile(argv[1]):
        print(__doc__, file=sys.stderr)
        return EXIT_USAGE
    page = pathlib.Path(argv[1]).resolve()

    own_pane = os.environ.get("HERDR_PANE_ID", "")
    if not own_pane:
        return not_opened("not inside herdr", page)

    shown_in = own_pane if len(argv) == 2 else pane_of_session(argv[2])
    if shown_in is None:
        return not_opened(f"session {argv[2]} has no herdr pane", page)

    view = ["--plugin", "annotate", "--entrypoint", "doc", "--placement", "zoomed", "--focus"]
    place = ["--target-pane", shown_in, "--cwd", str(page.parent)]
    settings = [f"PLANNOTATOR_TUI_FILE={page}", f"PLANNOTATOR_TUI_DELIVER_TO={own_pane}", "PLANNOTATOR_TUI_GATE=1"]
    env_options = [word for setting in settings for word in ("--env", setting)]
    if herdr_api("plugin", "pane", "open", *view, *place, *env_options) is None:
        return not_opened("herdr refused it", page)
    print(f"opened: {page}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
