"""Keeps a test away from the machine's own state: the real ~/.claude/state, where a test that reaches the review-gate
records or the hand-back store with the real HOME adds its own rows to the live push check, and the machine's git
identity and config."""

import os
import pathlib
import tempfile
import unittest.mock

# The variables that name a state folder on their own, ahead of HOME. A value set outside the test could point at the
# real folder, so the test drops it and the scripts fall back to the HOME folder.
STATE_FOLDER_VARIABLES = ("HANDBACK_STORE_DIR",)

# Laid over a child's environment, so its git commits as a test identity and reads no global or system config.
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
}


def isolate_state_root(test_case):
    """Point HOME at a temp folder for the length of `test_case`, in this process and in every child it starts, and
    drop the variables that name a state folder directly. Returns the temp HOME. A test that sets a state variable
    itself, after this call, still wins. Cleanup restores the environment, then removes the folder."""
    folder = tempfile.TemporaryDirectory(prefix="state-root-")
    test_case.addCleanup(folder.cleanup)
    home = pathlib.Path(folder.name)

    patcher = unittest.mock.patch.dict(os.environ, {"HOME": str(home)})
    patcher.start()
    test_case.addCleanup(patcher.stop)
    for name in STATE_FOLDER_VARIABLES:
        os.environ.pop(name, None)
    return home
