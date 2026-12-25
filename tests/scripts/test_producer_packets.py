"""Checks that the readers of producer packets run on packets a real producer wrote.

The fixtures under fixtures/packets are coder reports from a bench run tree.
A producer that changes its format breaks a test here, where a hand-written input would still pass.

run: python3 tests/scripts/test_producer_packets.py
"""

import pathlib
import sys
import unittest

import toolkit_paths

for folder in (toolkit_paths.REVIEW_DIR, toolkit_paths.LIB_DIR, toolkit_paths.CODE_DIR):
    sys.path.insert(0, str(folder))
import plan_impact  # noqa: E402

PACKETS_DIR = pathlib.Path(__file__).resolve().parent / "fixtures" / "packets"


def captured(name):
    return (PACKETS_DIR / f"{name}.txt").read_text(encoding="utf-8")


def captured_names(prefix):
    return sorted(path.stem for path in PACKETS_DIR.glob(f"{prefix}*.txt"))


class CaptureFolderTest(unittest.TestCase):
    def test_every_capture_group_is_present(self):
        self.assertGreaterEqual(len(captured_names("coder-")), 3)

    def test_no_capture_names_the_real_home_directory(self):
        home = str(pathlib.Path.home())
        for path in PACKETS_DIR.glob("*.txt"):
            self.assertNotIn(home, path.read_text(encoding="utf-8"), path.name)


class CoderReportTest(unittest.TestCase):
    def test_the_plan_impact_capture_yields_its_block(self):
        records = plan_impact.read(captured("coder-plan-impact"))
        self.assertGreaterEqual(len(records), 1)
        for record in records:
            for key in ("assumed", "found", "changes"):
                self.assertTrue(getattr(record, key), key)

    def test_a_report_without_the_block_yields_none(self):
        self.assertEqual(plan_impact.read(captured("coder-behavior")), [])
        self.assertEqual(plan_impact.read(captured("coder-why")), [])


if __name__ == "__main__":
    unittest.main()
