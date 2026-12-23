"""CLI tests for lib/domain_language.py, run the way /code runs it."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

SCRIPT = toolkit_paths.LIB_DIR / "domain_language.py"

PLAN = """## Domain Language

| Concept | Use | Retired | Output word | Contract-bound keys |
| --- | --- | --- | --- | --- |
| Unpublished post | draft | | Draft | post_id |

## Phase 1: Whole

whole body

## Plan Deviations
- Word ruling by user at 2026-12-12: use `Publish`, not `Send` in output
"""

DECISIONS = """Keep the old layout.
Word ruling by user at 2026-12-10: use `draftId`
```
Word ruling by example at 2026-12-10: use `sampleId`
```
"""


class DomainLanguageCliTest(unittest.TestCase):
    def test_prints_the_agreed_terms_without_the_rest_of_the_decision_log(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        folder = pathlib.Path(temp_directory.name)
        (folder / "plan.md").write_text(PLAN)
        (folder / "03-decisions.md").write_text(DECISIONS)

        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(folder / "plan.md")],
            cwd=folder,
            env=dict(os.environ, HOME=str(folder)),
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("| Unpublished post | draft | | Draft | post_id |", result.stdout)
        self.assertIn("use `draftId`", result.stdout)
        self.assertIn("use `Publish`, not `Send` in output", result.stdout)
        self.assertNotIn("sampleId", result.stdout)
        self.assertNotIn("Keep the old layout", result.stdout)


if __name__ == "__main__":
    unittest.main()
