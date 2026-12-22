"""Publication regressions for the changed-path review check."""

import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import suites_setting_file
import toolkit_paths
from coder_gate_test_support import CoderGateRepoCase

SCRIPT = os.environ.get("FULL_CHECK_SCRIPT") or toolkit_paths.REVIEW_DIR / "full_check.py"
UNITTEST_COMMAND = "python3 manage.py test test_app --noinput"
# Stands in for Django's runner, so a changed test file gives a unittest-format command.
MANAGE_PY = """import sys
import unittest

unittest.main(module=None, argv=["manage.py", *[word for word in sys.argv[2:] if word != "--noinput"]])
"""
# A listed lint script, which the targeted check runs as written.
COUNTING_LINT = """with open(".git/starts", "a") as starts:
    starts.write("start\\n")
"""
PLAN = "docs/plans/live/spec.md"
# Each run adds a line to .git/starts. A marker file under .git makes the next run edit app.py, or end with no summary.
COUNTING_TEST = """import os
import pathlib
import unittest

import app


class AppTest(unittest.TestCase):
    def test_value(self):
        with open(".git/starts", "a") as starts:
            starts.write("start\\n")
        edit = pathlib.Path(".git/edit-app-once")
        if edit.exists():
            edit.unlink()
            pathlib.Path("app.py").write_text("VALUE = 3\\n")
        if pathlib.Path(".git/no-summary").exists():
            os._exit(0)
        self.assertGreater(app.VALUE, 0)
"""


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

    def targeted(self, *args, env=None):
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
            env=env,
            check=False,
            timeout=30,
        )

    def test_changed_path_run_does_not_record_full_check_receipt(self):
        completed = self.targeted()
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue(self.log.is_file(), completed.stdout)
        self.assertFalse((self.repo / ".git/full-check/receipts.jsonl").exists())

    def test_env_words_of_the_declared_quality_check_reach_the_targeted_test_command(self):
        (self.repo / "CLAUDE.md").write_text(
            "Quality check: `true && FOO=bar python3 tests/parallel_tests.py test_changed.py`\n"
        )
        (self.repo / "tests/parallel_tests.py").write_text(
            "import os, sys\n"
            "if os.environ.get('FOO') != 'bar':\n"
            "    sys.exit(1)\n"
            "print('1 tests in 1 files, 0 failed')\n"
        )
        env = {k: v for k, v in os.environ.items() if k != "FOO"}
        env["CLAUDE_GATE_ENV_FILE"] = str(self.repo / "missing-gate-env.json")

        completed = self.targeted(env=env)

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        evidence = (self.repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
        self.assertTrue(json.loads(evidence[-1]).get("tested"))

    def test_file_the_base_run_also_creates_is_removed_and_recorded(self):
        subprocess.run(["git", "-C", str(self.repo), "reset", "-q", "--hard", "HEAD^"], check=True)
        runner = self.repo / "tests/parallel_tests.py"
        runner.write_text(
            "import pathlib\npathlib.Path('artifact.txt').write_text('x')\nprint('1 tests in 1 files, 0 failed')\n"
        )
        subprocess.run(["git", "-C", str(self.repo), "add", "tests/parallel_tests.py"], check=True)
        self.commit("-m", "runner")
        (self.repo / "tests/scripts").mkdir(parents=True, exist_ok=True)
        (self.repo / "tests/scripts/test_changed.py").touch()
        subprocess.run(["git", "-C", str(self.repo), "add", "tests/scripts/test_changed.py"], check=True)
        self.commit("-m", "changed test")

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("targeted check: removed files the base run also creates: artifact.txt", completed.stdout)
        evidence = (self.repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(evidence[-1])["base_artifacts"][0]["paths"], ["artifact.txt"])
        self.assertFalse((self.repo / "artifact.txt").exists())

    def test_passing_command_does_not_hide_another_command_that_ran_zero_tests(self):
        (self.repo / "tests/parallel_tests.py").write_text("print('no tests ran')\n")
        (self.repo / "pkg").mkdir()
        (self.repo / "pkg/package.json").write_text('{"devDependencies": {"vitest": "1"}}')
        (self.repo / "pkg/pnpm-lock.yaml").touch()
        (self.repo / "pkg/a.test.ts").touch()
        fake_pnpm = self._make_fake_bin("pnpm", "print('1 tests in 1 files, 0 failed')\n")
        env = {**os.environ, "PATH": f"{fake_pnpm}{os.pathsep}{os.environ['PATH']}"}
        completed = self.targeted(env=env)
        self.assertNotEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        output = self.log.read_text()
        self.assertIn("1 tests in 1 files, 0 failed", output)
        self.assertIn("no tests ran", output)
        evidence = (self.repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
        self.assertFalse(json.loads(evidence[-1]).get("tested"))

    def test_a_package_script_that_hides_a_whole_suite_is_left_out_while_the_changed_test_runs(self):
        package = self.repo / "pkg"
        package.mkdir()
        scripts = {"typecheck": "tsc --noEmit && npm run unit", "unit": "jest", "test": "jest"}
        (package / "package.json").write_text(json.dumps({"scripts": scripts}))
        (package / "a.test.js").touch()
        workflow = self.repo / ".github/workflows/script-tests.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("name: tests\n")
        fake_npm = self._make_fake_bin(
            "npm",
            "import sys\n"
            "with open('.git/npm-calls', 'a') as calls:\n"
            "    calls.write(' '.join(sys.argv[1:]) + '\\n')\n"
            "print('1 tests in 1 files, 0 failed')\n",
        )
        source = suites_setting_file.setting_source(self, "on\n")
        worker = fake_npm / "worker.py"
        worker.write_text(
            f"import sys\nsys.path.insert(0, {str(toolkit_paths.REVIEW_DIR)!r})\nimport full_check\n"
            "import suites_on_github\n"
            f"source = suites_on_github.Source(*{tuple(source)!r})\n"
            "raise SystemExit(full_check.main(sys.argv[1:], source))\n"
        )
        env = {**os.environ, "PATH": f"{fake_npm}{os.pathsep}{os.environ['PATH']}"}
        env.pop("SUITES_ON_GITHUB_OFF", None)
        argv = [str(self.repo), "--targeted", "--base", "HEAD^", "--log", str(self.log)]

        completed = subprocess.run(
            [sys.executable, str(worker), *argv], capture_output=True, text=True, env=env, check=False, timeout=30
        )

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("left out, runs a whole suite: npm --prefix pkg run typecheck", completed.stdout)
        self.assertEqual((self.repo / ".git/npm-calls").read_text(), "--prefix pkg test -- a.test.js\n")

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
                "FOO='a b' python3 backend/manage.py test app.tests.test_models --noinput",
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

    def test_an_edit_made_during_the_pre_commit_step_can_be_recovered(self):
        repo = self._init_django_wrapper_repo(
            {".pre-commit-config.yaml": "repos: []\n", "app/views.py": "x=1\n", "manage.py": "exit 0\n"}
        )
        fake_bin = self._make_fake_bin(
            "pre-commit", "import pathlib\npathlib.Path('app/views.py').write_text('edited meanwhile\\n')\n"
        )
        env = {**os.environ, "PATH": f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}"}
        log = repo / ".git/targeted.log"

        completed = subprocess.run(
            [sys.executable, str(SCRIPT), str(repo), "--targeted", "--base", "HEAD^", "--log", str(log)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
            timeout=30,
        )

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        folder = re.search(r"/\S*edit-backup/[\w/]+", completed.stdout)
        self.assertIsNotNone(folder, completed.stdout)
        copy = pathlib.Path(folder.group()) / "app/views.py"
        self.assertEqual(copy.read_text(), "edited meanwhile\n")

    def test_targeted_check_omits_deleted_and_moved_files_from_eslint_and_tests(self):
        repo = self._init_django_wrapper_repo(
            {
                "frontend/package.json": json.dumps({"devDependencies": {"eslint": "^9.0.0", "vitest": "^2.0.0"}}),
                "frontend/pnpm-lock.yaml": "lockfileVersion: '9.0'\n",
                "frontend/src/old.test.ts": "export const ok = true;\n",
                "plan.md": (
                    "# Plan\n\n## Phase 1: Move test\n\n"
                    "- Move `frontend/src/old.test.ts` to `frontend/src/new.test.ts`.\n"
                ),
            }
        )
        invocations = repo / ".git/pnpm-invocations.jsonl"
        fake_pnpm = self._make_fake_bin(
            "pnpm",
            f"import json, pathlib, sys\n"
            f"args = sys.argv[1:]\n"
            f"with open({str(invocations)!r}, 'a') as handle:\n"
            f"    handle.write(json.dumps(args) + '\\n')\n"
            f"cwd = pathlib.Path(args[1]) if args[:1] == ['-C'] else pathlib.Path('.')\n"
            f"exec_idx = args.index('exec')\n"
            f"tool = args[exec_idx + 1]\n"
            f"files = args[exec_idx + 3:] if tool == 'vitest' else args[exec_idx + 2:]\n"
            f"missing = [f for f in files if not (cwd / f).is_file()]\n"
            f"if missing:\n"
            f"    print(f'No files matching the pattern {{missing[0]!r}} were found.')\n"
            f"    sys.exit(2)\n"
            f"if tool == 'vitest':\n"
            f"    assert files, 'vitest called without file targets'\n"
            f"    print(' Tests  1 passed (1)')\n"
            f"sys.exit(0)\n",
        )
        env = {**os.environ, "PATH": f"{fake_pnpm}{os.pathsep}{os.environ.get('PATH', '')}"}
        log = repo / ".git/targeted.log"

        def run_targeted():
            return subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    str(repo),
                    "--targeted",
                    "--base",
                    "HEAD",
                    "--plan",
                    "plan.md",
                    "--phase",
                    "1",
                    "--log",
                    str(log),
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
                timeout=30,
            )

        with self.subTest("plain mv passes only the existing destination to eslint and vitest"):
            (repo / "frontend/src/old.test.ts").rename(repo / "frontend/src/new.test.ts")
            completed = run_targeted()
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            calls = [json.loads(line) for line in invocations.read_text().splitlines()]
            self.assertEqual(
                calls,
                [
                    ["-C", "frontend", "exec", "eslint", "src/new.test.ts"],
                    ["-C", "frontend", "exec", "vitest", "run", "src/new.test.ts"],
                ],
            )

        with self.subTest("deleting all targeted files passes without invoking eslint or vitest"):
            invocations.unlink()
            (repo / "frontend/src/new.test.ts").unlink()
            completed = run_targeted()
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertFalse(invocations.exists())


class LivePlanCase(CoderGateRepoCase):
    """A repo whose plan lists one verification command, and the targeted check that runs it."""

    def commit_live_repo(self, command, test_source):
        plan = self.repo / PLAN
        plan.parent.mkdir(parents=True)
        plan.write_text(
            "# Live\n\n## Phase 1: Value\n\n**File**: `app.py`\n\n### Success Criteria\n\n"
            f"#### Automated Verification:\n\n- [ ] `{command}`\n"
        )
        (self.repo / "app.py").write_text("VALUE = 1\n")
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        (self.repo / "test_app.py").write_text(test_source)
        (self.repo / "manage.py").write_text(MANAGE_PY)
        (self.repo / "lint.py").write_text(COUNTING_LINT)
        for args in (("add", "-A"), ("commit", "-qm", "base")):
            subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def targeted_argv(self, *extra):
        arguments = [str(self.repo), "--targeted", "--base", "HEAD", "--log", str(self.repo / ".git/check.log")]
        return [sys.executable, str(SCRIPT), *arguments, "--plan", PLAN, "--phase", "1", *extra]

    def targeted(self, *extra, **variables):
        return subprocess.run(
            self.targeted_argv(*extra),
            cwd=self.repo,
            env={**self.env, **variables},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    def change_test_file(self):
        with (self.repo / "test_app.py").open("a") as test_file:
            test_file.write("# changed\n")

    def run_count(self):
        return len((self.repo / ".git/starts").read_text().splitlines())

    def last_evidence(self):
        rows = (self.repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
        return json.loads(rows[-1])


class PhaseScopeTest(LivePlanCase):
    def test_a_phase_that_changed_no_test_file_names_its_code_and_runs_no_plan_test_command(self):
        wide_command = "python3 -m unittest discover"
        self.commit_live_repo(wide_command, COUNTING_TEST)
        (self.repo / "app.py").write_text("VALUE = 2\n")

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn(wide_command, completed.stdout)
        self.assertFalse((self.repo / ".git/starts").exists(), completed.stdout)
        self.assertEqual(self.last_evidence()["untested_code"], ["app.py"])
        self.assertFalse(self.last_evidence()["tested"])


class PhaseLintScopeTest(LivePlanCase):
    def test_a_listed_folder_lint_judges_only_the_changed_files_in_that_folder(self):
        (self.repo / "pkg").mkdir()
        (self.repo / "pkg/old.py").write_text("import os\n")
        (self.repo / "pkg/new.py").write_text("VALUE = 1\n")
        self.commit_live_repo("ruff check --select F pkg", COUNTING_TEST)
        (self.repo / "pkg/new.py").write_text("VALUE = 2\n")

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("pkg/new.py", completed.stdout)

    def test_a_listed_eslint_folder_with_a_changed_vue_file_runs_as_written(self):
        (self.repo / "pkg").mkdir()
        self.commit_live_repo("eslint pkg", COUNTING_TEST)
        (self.repo / "pkg/view.vue").write_text("<template />\n")
        eslint = self.repo / ".git/bin/eslint"
        eslint.parent.mkdir()
        eslint.write_text("#!/bin/sh\n")
        eslint.chmod(0o755)

        completed = self.targeted(PATH=f"{eslint.parent}{os.pathsep}{os.environ['PATH']}")

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("command: eslint pkg\n", completed.stdout)

    def test_a_listed_npx_eslint_folder_runs_on_only_the_changed_files_in_that_folder(self):
        (self.repo / "pkg").mkdir()
        (self.repo / "pkg/old.js").write_text("export {};\n")
        (self.repo / "pkg/new.js").write_text("export {};\n")
        self.commit_live_repo("npx eslint pkg", COUNTING_TEST)
        (self.repo / "pkg/new.js").write_text("export const value = 1;\n")
        npx = self.repo / ".git/bin/npx"
        npx.parent.mkdir()
        npx.write_text("#!/bin/sh\n")
        npx.chmod(0o755)

        completed = self.targeted(PATH=f"{npx.parent}{os.pathsep}{os.environ['PATH']}")

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("command: npx eslint pkg/new.js\n", completed.stdout)


class CommandRunReuseTest(LivePlanCase):
    """A command the hand-back gate ran, then the targeted check of the same phase."""

    def hand_back(self, command=UNITTEST_COMMAND, marker=None):
        self.commit_live_repo(command, COUNTING_TEST)
        self.gate_set(command).check_returncode()
        (self.repo / "app.py").write_text("VALUE = 2\n")
        if command == UNITTEST_COMMAND:
            self.change_test_file()
        if marker:
            (self.repo / ".git" / marker).touch()

        handed_back = self.gate_hook()

        self.assertEqual(handed_back.returncode, 0, handed_back.stdout + handed_back.stderr)
        self.assertIn("HAND-BACK GATE: pass", handed_back.stdout)

    def assert_ran_again(self, completed):
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(self.run_count(), 2, completed.stdout)
        self.assertNotIn("reused", self.last_evidence())

    def test_a_hand_back_pass_is_reused_after_a_plan_note(self):
        with self.subTest("a note in the plan"):
            self.hand_back()
            with (self.repo / PLAN).open("a") as plan:
                plan.write("\n- a note\n")

            completed = self.targeted()

            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertEqual(self.run_count(), 1, completed.stdout)
            reused = self.last_evidence()["reused"]
            self.assertEqual([entry["command"] for entry in reused], [UNITTEST_COMMAND])

        with self.subTest("a command that names the plan"):
            self.setUp()
            self.hand_back(f"test -f {PLAN} && python3 lint.py")

            self.assert_ran_again(self.targeted())

    def test_a_tree_edited_during_the_hand_back_is_not_reused(self):
        self.hand_back(marker="edit-app-once")

        self.assert_ran_again(self.targeted())

    def test_a_command_that_names_an_ignored_variable_runs_again(self):
        self.hand_back('test -n "$PWD" && python3 lint.py')

        self.assert_ran_again(self.targeted())

    def test_a_code_edit_after_the_hand_back_runs_the_command_again(self):
        self.hand_back()
        (self.repo / "app.py").write_text("VALUE = 4\n")

        self.assert_ran_again(self.targeted())

    def test_a_changed_variable_runs_the_command_again(self):
        self.hand_back()

        completed = self.targeted(LIVE_SETTING="hidden-value")

        self.assert_ran_again(completed)
        self.assertIn("environment differs: LIVE_SETTING", completed.stdout)
        self.assertNotIn("hidden-value", completed.stdout)

    def test_a_hand_back_pass_with_no_test_summary_is_not_phase_evidence(self):
        self.hand_back(marker="no-summary")

        completed = self.targeted()

        self.assertNotEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertNotIn("tree", self.last_evidence())


# The work tree holds a .git folder and the base run's worktree a .git file.
SUITE = """import os
import pathlib
import time
import unittest

import app

ON_WORK_TREE = os.path.isdir(".git")
REPO = pathlib.Path({repo!r})


class AppTest(unittest.TestCase):
    def test_value(self):
        with (REPO / ".git/starts").open("a") as starts:
            starts.write("start\\n")
        {body}
"""


class PutBackTest(LivePlanCase):
    """A suite that deletes or changes a tracked file, judged against the base commit."""

    def commit_suite(self, body):
        (self.repo / "data.txt").write_text("committed\n")
        suite = SUITE.format(repo=str(self.repo), body=body)
        self.commit_live_repo(UNITTEST_COMMAND, suite)
        (self.repo / "app.py").write_text("VALUE = 2\n")
        self.change_test_file()

    def data_text(self):
        return (self.repo / "data.txt").read_text()

    def assert_voided(self, completed):
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertNotIn("tree", self.last_evidence())

    def test_a_tracked_file_the_base_suite_also_deletes_is_put_back(self):
        self.commit_suite('os.remove("data.txt")\n        self.fail("broken on both")')

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(self.data_text(), "committed\n")
        self.assertEqual(self.last_evidence()["base_artifacts"][0]["paths"], ["data.txt"])

    def test_a_deletion_the_base_does_not_make_voids_the_phase(self):
        self.commit_suite('if ON_WORK_TREE:\n            os.remove("data.txt")')

        completed = self.targeted()

        self.assert_voided(completed)
        self.assertIn("data.txt", completed.stdout)

    def test_a_change_the_base_makes_differently_voids_the_phase(self):
        self.commit_suite('pathlib.Path("data.txt").write_text("work tree" if ON_WORK_TREE else "base")')

        completed = self.targeted()

        self.assert_voided(completed)
        self.assertIn("data.txt", completed.stdout)
        self.assertEqual(self.data_text(), "work tree")

    def test_a_change_the_base_makes_the_same_way_is_put_back(self):
        self.commit_suite('pathlib.Path("data.txt").write_text("same")')

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(self.data_text(), "committed\n")

    def test_an_uncommitted_edit_the_suite_deletes_comes_back(self):
        self.commit_suite('os.remove("data.txt")')
        (self.repo / "data.txt").write_text("uncommitted\n")

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(self.data_text(), "uncommitted\n")
        self.assertEqual(list((self.repo / ".git/full-check").glob("edit-backup/*")), [])

    def test_an_edit_made_during_the_base_run_is_not_overwritten(self):
        self.commit_suite(
            'os.remove("data.txt")\n'
            "        if not ON_WORK_TREE:\n"
            '            (REPO / "data.txt").write_text("written meanwhile\\n")'
        )

        completed = self.targeted()

        self.assert_voided(completed)
        self.assertEqual(self.data_text(), "written meanwhile\n")

    def test_a_failure_that_differs_from_the_base_only_in_random_values_is_excused(self):
        self.commit_suite('import uuid\n        self.fail(f"order {uuid.uuid4()} is missing from {object()}")')

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_a_failure_with_another_value_than_the_base_is_refused(self):
        self.commit_suite(
            'import uuid\n        self.fail(f"order {uuid.uuid4()} has total {3 if ON_WORK_TREE else 4}")'
        )

        completed = self.targeted()

        self.assert_voided(completed)

    def test_a_timed_out_check_exits_3_and_leaves_no_evidence(self):
        self.commit_suite('os.remove("data.txt")\n        time.sleep(30)')

        completed = self.targeted("--timeout", "1")

        self.assertEqual(completed.returncode, 3, completed.stdout + completed.stderr)
        self.assertEqual(self.data_text(), "committed\n")
        evidence = (self.repo / ".git/full-check/targeted-evidence.jsonl").read_text().splitlines()
        self.assertEqual(len(evidence), 1, evidence)

    def test_a_terminated_check_exits_3_and_stops_its_suite(self):
        self.commit_suite(
            'os.remove("data.txt")\n        (REPO / ".git/suite-pid").write_text(f"{os.getpid()}\\n")\n'
            "        time.sleep(30)"
        )
        check = subprocess.Popen(
            self.targeted_argv(), cwd=self.repo, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        self.addCleanup(check.kill)
        pid_file = self.repo / ".git/suite-pid"
        deadline = time.monotonic() + 30
        while not (pid_file.exists() and pid_file.read_text().endswith("\n")):
            self.assertLess(time.monotonic(), deadline, "the suite did not start")
            self.assertIsNone(check.poll(), "the check ended before its suite started")
            time.sleep(0.05)

        check.send_signal(signal.SIGTERM)
        output, errors = check.communicate(timeout=20)

        self.assertEqual(check.returncode, 3, output + errors)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pid_file.read_text()), 0)
        self.assertEqual(self.data_text(), "committed\n")
        self.assertNotIn("tree", self.last_evidence())

    def test_a_failing_hand_back_run_the_base_shares_is_not_run_again(self):
        self.commit_suite('self.fail("broken on both")')
        self.gate_set(UNITTEST_COMMAND).check_returncode()
        self.gate_hook()

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(self.run_count(), 2, completed.stdout)
        self.assertEqual([entry["command"] for entry in self.last_evidence()["reused"]], [UNITTEST_COMMAND])
