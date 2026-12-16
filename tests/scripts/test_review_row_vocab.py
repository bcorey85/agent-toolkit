"""The live review loop checks one dispatch before sorting its findings."""

import subprocess
import sys
import unittest

import toolkit_paths

SCRIPT = toolkit_paths.LIB_DIR / "review_row_vocab.py"


class ReviewRowVocabTest(unittest.TestCase):
    def test_live_report_requires_a_corrected_grade_for_a_test_gap(self):
        report = [
            sys.executable,
            str(SCRIPT),
            "check-labels",
            "--finding",
            "fix",
            "test:S3",
            "other",
            "--finding",
            "fix",
        ]
        bad = subprocess.run([*report, "core:S2", "test-gap"], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        corrected = subprocess.run([*report, "test:S1", "test-gap"], capture_output=True, text=True)
        self.assertEqual(corrected.returncode, 0, corrected.stderr)
        self.assertIn("fix should-fix test:S1 test-gap", corrected.stdout.splitlines())

    def test_check_labels_reports_all_invalid_findings_with_pack_rules(self):
        command = [
            sys.executable,
            str(SCRIPT),
            "check-labels",
            "--finding",
            "fix",
            "core:M3",
            "test-gap",
            "--finding",
            "fix",
            "test:S99",
            "other",
            "--finding",
            "advisory",
            "core:N",
            "other",
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("findings[0]", result.stderr)
        self.assertIn("findings[1]", result.stderr)
        self.assertIn("findings[2]", result.stderr)
        self.assertIn("test:S1", result.stderr)
