import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))

module_spec = importlib.util.spec_from_file_location("fix_churn", toolkit_paths.LIB_DIR / "fix_churn.py")
fix_churn = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(fix_churn)

SECONDS_PER_DAY = 86400


class CollapseCommitResetTest(unittest.TestCase):
    def commit(self, repo, subject, days_ago, changed_file=None):
        commit_time = f"{int(time.time()) - days_ago * SECONDS_PER_DAY} +0000"
        env = {**os.environ, "GIT_AUTHOR_DATE": commit_time, "GIT_COMMITTER_DATE": commit_time}
        if changed_file:
            with (repo / changed_file).open("a") as handle:
                handle.write(f"{subject}\n")
            subprocess.run(["git", "add", changed_file], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", subject], cwd=repo, check=True, env=env)

    def test_collapse_commit_resets_the_count_to_the_fixes_after_it(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repo = pathlib.Path(temp_dir)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)
            (repo / "bin").mkdir()
            self.commit(repo, "Fix the first bug", 10, "bin/tool.py")
            self.commit(repo, "Fix a second bug", 9, "bin/tool.py")
            self.commit(repo, "Collapse tool.py below 800 LOC", 8, "bin/tool.py")
            self.commit(repo, "Fix a bug after the collapse", 7, "bin/tool.py")
            self.commit(repo, "Fix bug in other.py", 7, "bin/other.py")
            self.commit(repo, "Collapse bin/other.py: already under the line limit", 6)

            counts = fix_churn.fix_commit_counts(repo)

            self.assertEqual({"bin/tool.py": 1}, counts)


if __name__ == "__main__":
    unittest.main()
