"""Publication regressions for the changed-path review check."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

SCRIPT = os.environ.get("FULL_CHECK_SCRIPT") or toolkit_paths.REVIEW_DIR / "full_check.py"


class TargetedReviewCheckTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.commit("--allow-empty", "-m", "base")
        tests = self.repo / "tests"
        (tests / "scripts").mkdir(parents=True)
        (tests / "scripts/test_changed.py").touch()
        subprocess.run(["git", "-C", str(self.repo), "add", "tests/scripts/test_changed.py"], check=True)
        self.commit("-m", "changed test")
        (tests / "parallel_tests.py").write_text(
            "import sys\nassert len(sys.argv) == 2\n"
            "print('1 tests in 1 files, 0 failed' if sys.argv[1] == 'test_changed.py' else 'no tests ran')\n"
        )
        (self.repo / "CLAUDE.md").write_text("Quality check: `exit 91`\n")
        self.log = self.repo / ".git/targeted.log"

    def commit(self, *args):
        subprocess.run(
            ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", *args],
            check=True,
        )

    def targeted(self, *args):
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                str(self.repo),
                "--targeted",
                "--base",
                "HEAD^",
                "--log",
                str(self.log),
                *args,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def test_changed_path_run_does_not_record_full_check_receipt(self):
        completed = self.targeted()
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue(self.log.is_file(), completed.stdout)
        self.assertFalse((self.repo / ".git/full-check/receipts.jsonl").exists())

    def test_passing_command_does_not_hide_another_command_that_ran_zero_tests(self):
        (self.repo / "plan.md").write_text(
            "# Plan\n\n## Phase 1: Verify\n\n#### Automated Verification:\n\n"
            "- [ ] `python3 tests/parallel_tests.py test_other.py` passes\n"
        )
        completed = self.targeted("--plan", "plan.md", "--phase", "1")
        self.assertNotEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        output = self.log.read_text()
        self.assertIn("1 tests in 1 files, 0 failed", output)
        self.assertIn("no tests ran", output)
        evidence = (self.repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
        self.assertFalse(json.loads(evidence[-1]).get("tested"))

    def _init_django_wrapper_repo(self, extra_files):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        repo = pathlib.Path(scratch.name)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
        for rel, content in extra_files.items():
            target = repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "change"], check=True)
        return repo

    def test_targeted_check_skips_non_python_root_manage_py_wrapper(self):
        fake_real_manage = (
            "#!/usr/bin/env python3\nimport sys\n"
            "assert sys.argv[1:3] == ['test', 'app.tests.test_models'], sys.argv\n"
            "print('Ran 1 test in 0.001s\\n\\nOK')\n"
        )
        shell_wrapper = "#!/usr/bin/env bash\nset -euo pipefail\necho 'Ran 1 test in 0.001s'\necho 'OK'\n"
        non_python_wrapper = "#!/usr/bin/env bash\nset -euo pipefail\nexit 99\n"
        cases = (
            (
                "root wrapper with real subfolder manage.py and earlier root py file",
                {
                    "manage.py": non_python_wrapper,
                    "a_script.py": "x = 1\n",
                    "backend/manage.py": fake_real_manage,
                    "backend/app/tests/test_models.py": "def test_ok(): pass\n",
                },
                (),
                "backend/manage.py test app.tests.test_models",
            ),
            (
                "root wrapper listed in plan with env var and real subfolder manage.py",
                {
                    "manage.py": non_python_wrapper,
                    "backend/manage.py": fake_real_manage,
                    "backend/app/tests/test_models.py": "def test_ok(): pass\n",
                    "plan.md": (
                        "# Plan\n\n## Phase 1: Backend\n\n**File**: `backend/app/tests/test_models.py`\n\n"
                        "#### Automated Verification:\n\n"
                        '- [ ] `FOO="a b" python3 manage.py test app.tests.test_models && true` passes\n'
                    ),
                },
                ("--plan", "plan.md", "--phase", "1"),
                'FOO="a b" python3 backend/manage.py test app.tests.test_models && true',
            ),
            (
                "root shell wrapper with no subfolder manage.py runs through its shell",
                {
                    "manage.py": shell_wrapper,
                    "app/tests/test_models.py": "def test_ok(): pass\n",
                },
                (),
                "bash manage.py test app.tests.test_models",
            ),
        )
        for label, files, extra_args, expected_cmd in cases:
            with self.subTest(label):
                repo = self._init_django_wrapper_repo(files)
                log = repo / ".git/targeted.log"
                completed = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        str(repo),
                        "--targeted",
                        "--base",
                        "HEAD^",
                        "--log",
                        str(log),
                        *extra_args,
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                self.assertIn(expected_cmd, completed.stdout)
                self.assertNotIn(f"{expected_cmd}\n\n", completed.stdout)
                evidence = (repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
                self.assertTrue(json.loads(evidence[-1]).get("tested"))

    def _make_fake_bin(self, name, body):
        bin_dir = tempfile.TemporaryDirectory()
        self.addCleanup(bin_dir.cleanup)
        exe = pathlib.Path(bin_dir.name) / name
        exe.write_text("#!/usr/bin/env python3\n" + body)
        exe.chmod(0o755)
        return pathlib.Path(bin_dir.name)

    def test_targeted_check_runs_pre_commit_on_changed_files_when_configured(self):
        pre_commit_cfg = (
            "repos:\n"
            "  - repo: https://github.com/astral-sh/ruff-pre-commit\n"
            "    rev: v0.8.0\n"
            "    hooks:\n"
            "      - id: ruff\n"
            "      - id: ruff-format\n"
        )
        original = "x=1\n"
        repo = self._init_django_wrapper_repo(
            {
                ".pre-commit-config.yaml": pre_commit_cfg,
                "app/views.py": original,
                "manage.py": "#!/usr/bin/env bash\nexit 0\n",
                "test-data.json": "{}\n",
            }
        )
        log = repo / ".git/targeted.log"

        def run_with_path(extra_bin):
            env = {**os.environ, "PATH": f"{extra_bin}{os.pathsep}{os.environ.get('PATH', '')}"}
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(repo), "--targeted", "--base", "HEAD^", "--log", str(log)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
                timeout=30,
            )

        with self.subTest("pre-commit lint failure blocks targeted check"):
            fail_bin = self._make_fake_bin(
                "pre-commit",
                "import sys\nassert sys.argv[1:3] == ['run', '--files'], sys.argv\n"
                "assert 'app/views.py' in sys.argv[3:], sys.argv\n"
                "print('ruff....Failed\\napp/views.py:1:1: E501 line too long')\nsys.exit(1)\n",
            )
            completed = run_with_path(fail_bin)
            self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
            self.assertIn("E501 line too long", completed.stdout + log.read_text())

        with self.subTest("pre-commit formatter rewrite and mode change fail and restore file"):
            old_mode = (repo / "app/views.py").stat().st_mode
            fmt_bin = self._make_fake_bin(
                "pre-commit",
                "import os, pathlib, sys\npathlib.Path('app/views.py').write_text('x = 1\\n')\n"
                "os.chmod('app/views.py', 0o755)\n"
                "print('ruff-format....Failed\\n- files were modified by this hook')\nsys.exit(1)\n",
            )
            completed = run_with_path(fmt_bin)
            self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
            self.assertEqual((repo / "app/views.py").read_text(), original)
            self.assertEqual((repo / "app/views.py").stat().st_mode, old_mode)

        with self.subTest("pre-commit pass completes targeted check even without test files"):
            pass_bin = self._make_fake_bin(
                "pre-commit",
                "import sys\nassert sys.argv[1:3] == ['run', '--files'], sys.argv\n"
                "print('ruff....Passed\\nruff-format....Passed')\n",
            )
            completed = run_with_path(pass_bin)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertIn("pre-commit run --files", completed.stdout)
            evidence_file = repo / ".git/full-check/targeted-evidence.jsonl"
            self.assertTrue(evidence_file.is_file())

        with self.subTest("falls back to ruff format check when pre-commit binary is missing"):
            ruff_bin = self._make_fake_bin(
                "ruff",
                "import sys\nif sys.argv[1:] == ['--version']: print('ruff 0.8.0'); sys.exit(0)\n"
                "if sys.argv[1] == 'format': print('Would reformat: app/views.py'); sys.exit(1)\n"
                "sys.exit(0)\n",
            )
            env = {**os.environ, "PATH": f"{ruff_bin}{os.pathsep}/usr/bin{os.pathsep}/bin"}
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), str(repo), "--targeted", "--base", "HEAD^", "--log", str(log)],
                capture_output=True,
                text=True,
                env=env,
                check=False,
                timeout=30,
            )
            self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
            self.assertIn("Would reformat: app/views.py", completed.stdout + log.read_text())
