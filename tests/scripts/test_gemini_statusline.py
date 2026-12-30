"""Tests for gemini/.gemini/statusline.sh: which quota family it hands on, and the weekly reading that is saved."""

import datetime
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from toolkit_paths import CLAUDE_DIR, REPO_ROOT

SCRIPT = REPO_ROOT / "gemini" / ".gemini" / "statusline.sh"


def quota_window(remaining_fraction):
    reset_time = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)
    return {
        "remaining_fraction": remaining_fraction,
        "reset_in_seconds": 7200,
        "reset_time": reset_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


class GeminiStatuslineTest(unittest.TestCase):
    def saved_weekly_percent(self, model):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            (home / ".claude").mkdir()
            shutil.copy2(CLAUDE_DIR / "statusline-command.sh", home / ".claude")
            transcript = home / "transcript.jsonl"
            transcript.write_text("{}\n", encoding="utf-8")
            status = {
                "workspace": {"current_dir": tmp},
                "model": model,
                "transcript_path": str(transcript),
                "quota": {"gemini-weekly": quota_window(0.75), "3p-weekly": quota_window(0.25)},
            }
            rendered = subprocess.run(
                ["bash", str(SCRIPT)],
                input=json.dumps(status),
                env={**os.environ, "HOME": tmp, "XDG_CACHE_HOME": tmp},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(rendered.returncode, 0, rendered.stderr)
            state_file = home / "agy" / "state" / "usage-limits.json"
            if not state_file.exists():
                return None
            return json.loads(state_file.read_text(encoding="utf-8"))["rate_limits"]["seven_day"]["used_percentage"]

    def test_the_weekly_reading_is_the_one_of_the_models_quota_bucket(self):
        cases = {"gemini-5h": 25, "gemini-weekly": 25, "3p-5h": 75, None: None}
        for bucket, percent in cases.items():
            with self.subTest(bucket=bucket):
                self.assertEqual(
                    self.saved_weekly_percent({"id": "gemini-4-neon-high", "quota_bucket": bucket}), percent
                )


if __name__ == "__main__":
    unittest.main()
