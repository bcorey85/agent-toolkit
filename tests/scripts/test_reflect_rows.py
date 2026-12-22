"""Checks for reflect_rows.py: what /reflect's rows store, and what `counts` makes of them.

Every case runs in a temp git repo with HOME set to a temp dir that holds a small ENGINEERING.md, and the row files
in it, so nothing reaches a real log.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import row_files
import toolkit_paths

SCRIPT = toolkit_paths.TELEMETRY_DIR / "reflect_rows.py"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}

ENGINEERING = """# Philosophy

## UI state: who owns the value?

## Testing: what failure would this catch?

### Ownership: where would a maintainer look first?
"""


def finding(section, file_path, **extra):
    return {
        "section": section,
        "file": file_path,
        "line": 3,
        "component": "agent/coder",
        "pattern": f"planted pattern of {file_path}",
        "detail": f"planted detail of {file_path}",
        **extra,
    }


class ReflectRowsTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name).resolve()
        self.engineering = self.temp_root / "home" / "agent-evals" / "ENGINEERING.md"
        self.engineering.parent.mkdir(parents=True)
        self.engineering.write_text(ENGINEERING)
        self.row_env = row_files.install(self.temp_root)
        self.repo = self.temp_root / "repo"
        self.repo.mkdir()
        for args in (["init", "-q", "-b", "planted-branch"], ["commit", "-q", "--allow-empty", "-m", "base"]):
            subprocess.run(["git", *args], cwd=self.repo, env={**os.environ, **GIT_ENV}, check=True)

    def environment(self):
        dropped = ("CLAUDE_TOOLKIT_TELEMETRY", "CLAUDE_CODE_SESSION_ID", "AGENT_EVALS_DIR")
        caller_env = {key: value for key, value in os.environ.items() if key not in dropped}
        return {**caller_env, **GIT_ENV, **self.row_env, "HOME": str(self.temp_root / "home")}

    def run_script(self, *args, stdin=""):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.repo,
            env=self.environment(),
            input=stdin,
            capture_output=True,
            text=True,
        )

    def log(self, *findings):
        payload = json.dumps({"findings": list(findings)})
        done = self.run_script("log", stdin=payload)
        self.assertEqual(done.returncode, 0, done.stderr)
        return [line.split("\t")[0] for line in done.stdout.splitlines()]

    def test_with_the_text_switch_off_a_run_stores_its_rows_and_no_prose(self):
        self.log(finding("UI state", "a.py"), finding("Testing", "b.py"))

        rows = row_files.file_rows(self.row_env, "REVIEW_FINDINGS_FILE")
        self.assertEqual([row["kind"] for row in rows], ["reflect-run", "reflect-finding", "reflect-finding"])
        self.assertEqual(rows[0]["n_findings"], 2)
        self.assertNotIn("planted pattern", json.dumps(rows))
        self.assertNotIn("planted detail", json.dumps(rows))
        self.assertEqual(row_files.file_rows(self.row_env, "FINDING_TEXT_FILE"), [])

    def test_an_unknown_section_exits_2_and_writes_no_row(self):
        findings = [finding("UI state", "a.py"), finding("Naming", "b.py")]

        payload = json.dumps({"findings": findings})
        done = self.run_script("log", stdin=payload)

        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertEqual(row_files.file_rows(self.row_env, "REVIEW_FINDINGS_FILE"), [])

    def test_counts_totals_violations_over_the_counted_runs(self):
        reused_id, declined_id = self.log(finding("UI state", "a.py"), finding("Testing", "b.py"))
        declined = self.run_script("outcome", "--id", declined_id, "declined")
        self.assertEqual(declined.returncode, 0, declined.stderr)
        self.log(finding("UI state", "a.py", finding_id=reused_id), finding("Ownership", "c.py"))
        stopped = self.run_script("log", "--stopped")
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.engineering.write_text(ENGINEERING.replace("Ownership:", "Owners:"))
        with open(self.row_env["REVIEW_FINDINGS_FILE"], "a", encoding="utf-8") as findings_file:
            findings_file.write("{torn\n")

        done = self.run_script("counts")

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            done.stdout.splitlines(),
            [
                "counted runs: 2",
                "stopped early: 1",
                "category\tviolations\tper run\tfixed\tdeclined\topen",
                "ownership\t1\t0.50\t0\t0\t1\tnot a current section",
                "testing\t1\t0.50\t0\t1\t0",
                "ui-state\t1\t0.50\t0\t0\t1",
                "total\t3\t1.50\t0\t1\t2",
                "skipped unreadable lines: 1",
            ],
        )

    def test_a_run_that_finds_nothing_is_a_counted_run(self):
        self.log()

        done = self.run_script("counts")

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("counted runs: 1", done.stdout.splitlines())
        self.assertIn("stopped early: 0", done.stdout.splitlines())

    def test_with_the_text_switch_on_a_declined_violation_lists_its_pattern(self):
        self.row_env["CLAUDE_TOOLKIT_TELEMETRY"] = "1"
        (violation_id,) = self.log(finding("UI state", "a.py"))
        declined = self.run_script("outcome", "--id", violation_id, "declined")
        self.assertEqual(declined.returncode, 0, declined.stderr)

        done = self.run_script("list")

        self.assertEqual(done.returncode, 0, done.stderr)
        (line,) = done.stdout.splitlines()
        self.assertTrue(line.startswith(f"{violation_id}\tdeclined\t"), line)
        self.assertIn("agent/coder", line)
        self.assertIn("planted pattern of a.py", line)

    def test_a_findings_file_that_cannot_be_written_exits_4_and_names_each_violation(self):
        unwritable = self.temp_root / "a-folder"
        unwritable.mkdir()
        self.row_env["REVIEW_FINDINGS_FILE"] = str(unwritable)
        findings = [finding("UI state", "a.py"), finding("Testing", "b.py")]

        payload = json.dumps({"findings": findings})
        done = self.run_script("log", stdin=payload)

        self.assertEqual(done.returncode, 4, done.stderr)
        self.assertIn("not logged: ui-state a.py:3", done.stderr)
        self.assertIn("not logged: testing b.py:3", done.stderr)

    def catch(self, *findings):
        payload = json.dumps({"findings": list(findings)})
        done = self.run_script("catch", stdin=payload)
        self.assertEqual(done.returncode, 0, done.stderr)
        return [line.split("\t")[0] for line in done.stdout.splitlines()]

    def test_a_user_catch_is_counted_apart_from_the_runs_and_the_rate(self):
        self.log(finding("UI state", "a.py"))
        self.catch(finding("Testing", "b.py"))

        done = self.run_script("counts")

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            done.stdout.splitlines(),
            [
                "counted runs: 1",
                "stopped early: 0",
                "category\tviolations\tper run\tfixed\tdeclined\topen",
                "ui-state\t1\t1.00\t0\t0\t1",
                "total\t1\t1.00\t0\t0\t1",
                "",
                "caught by the user (not in the runs or rate above)",
                "category\tviolations\tfixed\tdeclined\topen",
                "testing\t1\t0\t0\t1",
                "total\t1\t0\t0\t1",
            ],
        )

    def test_a_user_catch_reported_again_by_a_run_stays_the_users(self):
        (violation_id,) = self.catch(finding("Testing", "b.py"))

        self.log(finding("Testing", "b.py", finding_id=violation_id))

        done = self.run_script("counts")
        self.assertIn("total\t0\t0.00\t0\t0\t0", done.stdout.splitlines())
        self.assertIn("total\t1\t0\t0\t1", done.stdout.splitlines())

    def test_an_outcome_on_a_user_catch_keeps_it_the_users(self):
        (violation_id,) = self.catch(finding("Testing", "b.py"))

        fixed = self.run_script("outcome", "--id", violation_id, "fixed")
        self.assertEqual(fixed.returncode, 0, fixed.stderr)

        done = self.run_script("counts")
        self.assertIn("total\t0\t-\t0\t0\t0", done.stdout.splitlines())
        self.assertIn("total\t1\t1\t0\t0", done.stdout.splitlines())

    def test_a_violation_declined_twice_sends_its_pattern_as_one_sighting(self):
        self.row_env["CLAUDE_TOOLKIT_TELEMETRY"] = "1"
        calls = self.temp_root / "sightings.jsonl"
        stub = self.engineering.parent / "bin" / "gh_queue.py"
        stub.parent.mkdir()
        stub.write_text(f"import json, sys\nprint(json.dumps(sys.argv[1:]), file=open({str(calls)!r}, 'a'))\n")
        (violation_id,) = self.log(finding("UI state", "a.py"))

        for _ in range(2):
            declined = self.run_script("outcome", "--id", violation_id, "declined")
            self.assertEqual(declined.returncode, 0, declined.stderr)

        (call,) = calls.read_text().splitlines()
        arguments = json.loads(call)
        self.assertEqual((arguments[0], arguments[-1]), ("sighting", "planted pattern of a.py"))
        self.assertEqual(arguments[arguments.index("--components") + 1], "agent/coder")
        self.assertNotIn("planted detail", call)


if __name__ == "__main__":
    unittest.main()
