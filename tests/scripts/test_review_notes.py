import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths
from isolated_state import GIT_ENV

REVIEW_NOTES = pathlib.Path(os.environ.get("CODE_SCRIPT_DIR") or toolkit_paths.CODE_DIR) / "review_notes.py"


class ReviewNotesTests(unittest.TestCase):
    def test_removing_a_wrapped_note_preserves_neighboring_comments_and_user_edits(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = pathlib.Path(tmp.name)
        env = {**os.environ, **GIT_ENV}
        subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
        source = repo / "price.py"
        original = (
            b"def price(order):\r\n    # Use the amount agreed before the price changed.\r\n    return order.total"
        )
        source.write_bytes(original)
        note = "The invoice uses the amount stored when this order was placed, not the current price on the product."
        command = [sys.executable, str(REVIEW_NOTES)]
        added = subprocess.check_output([*command, "add", "--note", note, "price.py:2-3"], cwd=repo, env=env)
        self.assertEqual(json.loads(added)[0]["lines"], 2)
        edit = b"# Read invoices from the archive too.\r\n"
        source.write_bytes(edit + source.read_bytes())
        subprocess.run([*command, "remove"], cwd=repo, env=env, check=True, capture_output=True)
        self.assertEqual(source.read_bytes(), edit + original)
