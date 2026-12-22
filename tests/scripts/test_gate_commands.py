"""Tests for gate_commands.py: the commands derived from the files and Automated Verification items of a phase."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
sys.path.insert(0, str(toolkit_paths.CODE_DIR))
import check_discovery
import coder_gate_commands

module_spec = importlib.util.spec_from_file_location("gate_commands", toolkit_paths.CODE_DIR / "gate_commands.py")
gate_commands = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(gate_commands)
coder_gate_spec = importlib.util.spec_from_file_location("coder_gate", toolkit_paths.CODE_DIR / "coder_gate.py")
coder_gate = importlib.util.module_from_spec(coder_gate_spec)
coder_gate_spec.loader.exec_module(coder_gate)

RUFF_CONFIG = "[tool.ruff]\n"
BACKEND_FILES = "**File**: `backend/app/models.py`\n**File**: `backend/app/tests/test_models.py`\n"


def django_phase(verification=""):
    phase = "**File**: `app/models.py`\n**File**: `app/tests/test_models.py`\n"
    if verification:
        phase += f"\n#### Automated Verification:\n\n- [ ] **Tests**: models pass - `{verification}`\n"
    return phase


class GateCommandsTestCase(unittest.TestCase):
    def new_repo(self, repo_files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        repo = pathlib.Path(folder.name)
        for name, text in repo_files.items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(text)
        return repo


class PythonCommandsTest(GateCommandsTestCase):
    def test_python_gate_commands_follow_the_runner_and_test_command_the_repo_and_phase_name(self):
        cases = [
            (
                "a listed pytest command gives its runner to ruff and the gate",
                {"pyproject.toml": RUFF_CONFIG, "uv.lock": ""},
                "**File**: `app/models.py`\n**File**: `tests/test_models.py`\n\n#### Automated Verification:\n\n"
                "- [ ] **Tests**: models pass - `DJANGO_SETTINGS_MODULE=app.test poetry run pytest tests/`\n",
                [
                    "DJANGO_SETTINGS_MODULE=app.test poetry run ruff check --force-exclude {files:.py}",
                    "DJANGO_SETTINGS_MODULE=app.test poetry run pytest tests/",
                ],
            ),
            (
                "a listed pytest command with no path is replaced by the derived scoped run",
                {"pyproject.toml": RUFF_CONFIG, "uv.lock": ""},
                "**File**: `app/models.py`\n**File**: `tests/test_models.py`\n\n#### Automated Verification:\n\n"
                "- [ ] **Tests**: models pass - `poetry run pytest`\n",
                ["poetry run ruff check --force-exclude {files:.py}", "poetry run pytest tests/test_models.py"],
            ),
            (
                "a django repo without pytest django settings runs manage.py test on dotted labels",
                {"manage.py": "", "pyproject.toml": "[tool.ruff]\n[tool.pytest.ini_options]\naddopts = '-q'\n"},
                django_phase(),
                ["ruff check --force-exclude {files:.py}", "python3 manage.py test app.tests.test_models --noinput"],
            ),
            (
                "a django repo runs manage.py test through the runner the lock file names",
                {"manage.py": "", "pyproject.toml": "", "uv.lock": ""},
                django_phase(),
                ["uv run python manage.py test app.tests.test_models --noinput"],
            ),
            (
                "a listed whole-suite manage.py test runs on the changed test modules with its runner and options",
                {"manage.py": "", "pyproject.toml": RUFF_CONFIG, "uv.lock": ""},
                django_phase("DJANGO_SETTINGS_MODULE=app.test poetry run python manage.py test --keepdb"),
                [
                    "DJANGO_SETTINGS_MODULE=app.test poetry run python -m ruff check --force-exclude {files:.py}",
                    "DJANGO_SETTINGS_MODULE=app.test poetry run python manage.py test app.tests.test_models --keepdb "
                    "--noinput",
                ],
            ),
            (
                "a django phase that names no test file runs no test command",
                {"manage.py": "", "pyproject.toml": RUFF_CONFIG},
                "**File**: `app/models.py`\n",
                ["ruff check --force-exclude {files:.py}"],
            ),
            (
                "a listed pytest command that changes directory gives no runner to ruff",
                {"pyproject.toml": RUFF_CONFIG, "uv.lock": ""},
                "**File**: `app/models.py`\n\n#### Automated Verification:\n\n"
                "- [ ] **Tests**: models pass - `cd api && poetry run pytest tests/`\n",
                ["uv run ruff check --force-exclude {files:.py}", "cd api && poetry run pytest tests/"],
            ),
            (
                "a manage.py in the subfolder above the phase files runs manage.py test from there",
                {"backend/manage.py": ""},
                BACKEND_FILES,
                [
                    "npm --prefix backend run typecheck",
                    "python3 backend/manage.py test app.tests.test_models --noinput",
                ],
            ),
            (
                "a listed system python runner keeps ruff as its own program",
                {"pyproject.toml": RUFF_CONFIG},
                "**File**: `tests/test_models.py`\n\n#### Automated Verification:\n\n"
                "- [ ] **Tests**: models pass - `python -m pytest tests/`\n",
                ["ruff check --force-exclude {files:.py}", "python -m pytest tests/"],
            ),
        ]

        for label, repo_files, phase, expected in cases:
            with self.subTest(label):
                repo = self.new_repo(repo_files)
                if label.startswith("a manage.py in the subfolder"):
                    (repo / "backend/package.json").write_text('{"scripts": {"typecheck": "tsc"}}')

                self.assertEqual(expected, gate_commands.derive_gate_commands(repo, phase))

    def test_a_django_repo_with_pytest_django_settings_keeps_pytest(self):
        settings_files = {
            "pytest.ini": "[pytest]\nDJANGO_SETTINGS_MODULE = app.settings\n",
            "setup.cfg": "[tool:pytest]\nDJANGO_SETTINGS_MODULE = app.settings\n",
            "conftest.py": "import os\nos.environ.setdefault('DJANGO_SETTINGS_MODULE', 'app.settings')\n",
        }
        for name, text in settings_files.items():
            with self.subTest(name=name):
                repo = self.new_repo({"manage.py": "", "pyproject.toml": "", name: text})

                commands = gate_commands.derive_gate_commands(repo, django_phase())

                self.assertEqual(["python3 -m pytest app/tests/test_models.py"], commands)

    def test_a_listed_test_command_the_gate_would_refuse_is_not_taken(self):
        repo = self.new_repo(
            {"pnpm-lock.yaml": "", "pkg/package.json": '{"devDependencies": {"vitest": "1"}}', "pkg/src/.keep": ""}
        )
        phase = (
            "**File**: `pkg/src/a.test.ts`\n\n#### Automated Verification:\n\n- [ ] **Tests**: all pass - `npm test`\n"
        )

        self.assertEqual(["pnpm -C pkg exec vitest run src/a.test.ts"], gate_commands.derive_gate_commands(repo, phase))

    def test_a_listed_make_target_replaces_the_derived_vitest_command(self):
        repo = self.new_repo({"pkg/package.json": '{"devDependencies": {"vitest": "1"}}', "pkg/src/.keep": ""})
        phase = (
            "**File**: `pkg/src/a.consistency.test.ts`\n\n#### Automated Verification:\n\n"
            '- [ ] **Tests**: consistency - `make test-consistency ARGS="src/a.consistency.test.ts"`\n'
        )

        self.assertEqual(
            ['make test-consistency ARGS="src/a.consistency.test.ts"'], gate_commands.derive_gate_commands(repo, phase)
        )


ROOT_AND_NESTED_FILES = {
    "pyproject.toml": RUFF_CONFIG,
    "app.py": "",
    "test_app.py": "",
    "pkg/b.py": "",
    "tests/test_b.py": "",
}


class RootFilesTest(GateCommandsTestCase):
    def test_a_phase_that_names_repo_root_files_gets_the_gate_a_nested_phase_gets(self):
        repo = self.new_repo(ROOT_AND_NESTED_FILES)

        root = gate_commands.derive_gate_commands(repo, "- `app.py`\n- `test_app.py`\n")
        nested = gate_commands.derive_gate_commands(repo, "- `pkg/b.py`\n- `tests/test_b.py`\n")

        self.assertEqual(["ruff check --force-exclude {files:.py}", "python3 -m pytest test_app.py"], root)
        self.assertEqual(["ruff check --force-exclude {files:.py}", "python3 -m pytest tests/test_b.py"], nested)

    def test_a_bare_dotted_name_that_is_no_repo_root_file_adds_no_command(self):
        repo = self.new_repo(ROOT_AND_NESTED_FILES)

        commands = gate_commands.derive_gate_commands(repo, "Use `os.path` on `row.ts` and `test_gone.py`.\n")

        self.assertEqual([], commands)

    def test_a_sveltekit_route_path_with_a_plus_is_a_path(self):
        repo = self.new_repo({})

        paths = gate_commands.plan_format.named_paths("**File**: `src/routes/+page.svelte`\n", repo)

        self.assertEqual(["src/routes/+page.svelte"], paths)


class GateCommandsCliTest(GateCommandsTestCase):
    def run_cli(self, repo, *args, env=None):
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        return subprocess.run(
            [sys.executable, str(toolkit_paths.CODE_DIR / "gate_commands.py"), *args],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
        )

    def test_a_listed_command_equal_to_the_declared_quality_check_is_printed(self):
        chain = "python3 -m pytest && python3 -m pytest tests"
        plan = f"## Phase 1: First\n\n#### Automated Verification:\n\n- [ ] **Tests**: all pass - `{chain}`\n"
        repo = self.new_repo({"docs/plans/p/spec.md": plan})
        home = self.new_repo({".claude/CLAUDE.local.md": f"Quality check ({repo.name}): `{chain}`\n"})

        done = self.run_cli(repo, "docs/plans/p/spec.md", "1", env={**os.environ, "HOME": str(home)})

        self.assertIn(chain, done.stdout.splitlines())

    def test_the_plan_phase_prints_one_gate_command_per_line(self):
        repo = self.new_repo(
            {
                "pyproject.toml": RUFF_CONFIG,
                "docs/plans/p/spec.md": "## Phase 1: First\n\n**File**: `app/models.py`\n",
            }
        )

        done = self.run_cli(repo, "docs/plans/p/spec.md", "1")

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            ["ruff check --force-exclude {files:.py}", "python3 -m pytest {tests:.py}"], done.stdout.splitlines()
        )

    def test_one_phase_leaves_out_the_test_files_of_another_phase(self):
        repo = self.new_repo(
            {
                "pyproject.toml": RUFF_CONFIG,
                "docs/plans/p/spec.md": (
                    "## Phase 1: First\n\n**File**: `app/models.py`\n\n"
                    "## Phase 2: Second\n\n**File**: `tests/test_two.py`\n"
                ),
            }
        )

        first = self.run_cli(repo, "docs/plans/p/spec.md", "1")
        second = self.run_cli(repo, "docs/plans/p/spec.md", "2")

        self.assertIn("python3 -m pytest {tests:.py}", first.stdout.splitlines())
        self.assertNotIn("tests/test_two.py", first.stdout)
        self.assertIn("python3 -m pytest tests/test_two.py", second.stdout.splitlines())

    def test_a_dash_for_the_plan_prints_no_command(self):
        repo = self.new_repo({"pyproject.toml": RUFF_CONFIG})

        done = self.run_cli(repo, "-", "1")

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual("", done.stdout.strip())


class PythonRunnerTest(GateCommandsTestCase):
    def test_python_commands_run_through_the_virtualenv_python(self):
        repo = self.new_repo({"pyproject.toml": RUFF_CONFIG, ".venv/bin/python": ""})

        commands = gate_commands.python_commands(repo, ["app/a.py", "tests/test_a.py"], derives_tests=True)

        self.assertEqual(
            [
                ".venv/bin/python -m ruff check --force-exclude {files:.py}",
                ".venv/bin/python -m pytest tests/test_a.py",
            ],
            commands,
        )

    def test_a_listed_manage_py_test_option_keeps_its_value_and_the_labels_go_before_the_options(self):
        cases = {
            "python manage.py test --settings app.test": (
                "python manage.py test app.tests.test_models --settings app.test --noinput"
            ),
            "python manage.py test --parallel": "python manage.py test app.tests.test_models --parallel --noinput",
            "python manage.py test --no-input": "python manage.py test app.tests.test_models --no-input",
        }
        for listed, expected in cases.items():
            with self.subTest(listed=listed):
                repo = self.new_repo({"manage.py": ""})

                self.assertEqual([expected], gate_commands.derive_gate_commands(repo, django_phase(listed)))

    def test_a_listed_manage_py_test_that_excludes_a_tag_is_taken_verbatim(self):
        for listed in ("python manage.py test --exclude-tag slow", "python manage.py test --exclude-tag=slow"):
            with self.subTest(listed=listed):
                repo = self.new_repo({"manage.py": ""})

                self.assertEqual([listed], gate_commands.derive_gate_commands(repo, django_phase(listed)))

    def test_a_phase_that_lists_a_whole_suite_pytest_keeps_pytest_in_a_django_repo(self):
        for listed, expected in (
            ("python -m pytest", "python -m pytest app/tests/test_models.py"),
            ("cd app && pytest", "python3 -m pytest app/tests/test_models.py"),
        ):
            with self.subTest(listed=listed):
                repo = self.new_repo({"manage.py": "", "pyproject.toml": ""})

                self.assertEqual([expected], gate_commands.derive_gate_commands(repo, django_phase(listed)))

    def test_a_listed_test_command_that_changes_directory_is_taken_verbatim(self):
        repo = self.new_repo({"pyproject.toml": "", "poetry.lock": ""})
        phase = (
            "**File**: `backend/app/tests/test_models.py`\n\n#### Automated Verification:\n\n"
            "- [ ] **Tests**: models pass - `cd backend && poetry run python manage.py test app.tests`\n"
        )

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertIn("cd backend && poetry run python manage.py test app.tests", commands)
        self.assertEqual([], [command for command in commands if "pytest" in command or "vitest" in command])

    def test_a_django_phase_runs_the_tests_module_it_names(self):
        repo = self.new_repo({"manage.py": ""})
        phase = (
            "**File**: `app/models.py`\n**File**: `app/tests.py`\n**File**: `app/tests_views.py`\n"
            "**File**: `app/orders_test.py`\n"
        )

        commands = gate_commands.derive_gate_commands(repo, phase)

        self.assertIn("python3 manage.py test app.tests app.tests_views --noinput", commands)


class LockFileRunnerFallbackTest(GateCommandsTestCase):
    def runner_with_path(self, repo, path_folders):
        with mock.patch.dict(os.environ, {"PATH": os.pathsep.join(str(folder) for folder in path_folders)}):
            return gate_commands.project_python_runner(repo)

    def new_tool_folder(self, tool_names):
        folder = self.new_repo(dict.fromkeys(tool_names, "#!/bin/sh\n"))
        for tool_name in tool_names:
            (folder / tool_name).chmod(0o755)
        return folder

    def test_a_lock_file_runner_that_is_not_installed_falls_back_to_the_project_venv(self):
        repo = self.new_repo({"Pipfile.lock": "{}", ".venv/bin/python": ""})
        (repo / ".venv/bin/python").chmod(0o755)

        runner = self.runner_with_path(repo, [self.new_tool_folder([])])

        self.assertEqual([".venv/bin/python", "-m"], runner)

    def test_an_installed_lock_file_runner_is_kept(self):
        repo = self.new_repo({"Pipfile.lock": "{}", ".venv/bin/python": ""})

        runner = self.runner_with_path(repo, [self.new_tool_folder(["pipenv"])])

        self.assertEqual(["pipenv", "run"], runner)

    def test_a_missing_lock_file_runner_with_no_venv_is_kept_so_the_run_names_the_tool(self):
        repo = self.new_repo({"Pipfile.lock": "{}"})

        runner = self.runner_with_path(repo, [self.new_tool_folder([])])

        self.assertEqual(["pipenv", "run"], runner)

    def test_the_discovered_check_uses_the_venv_when_the_lock_file_runner_is_not_installed(self):
        repo = self.new_repo({"Pipfile.lock": "{}", ".venv/bin/python": "", "tests/test_a.py": ""})

        with mock.patch.dict(os.environ, {"PATH": str(self.new_tool_folder([]))}):
            command = check_discovery.discovered_check_command(repo)

        self.assertEqual(".venv/bin/python -m pytest", command)


class CoderTestFilesTest(GateCommandsTestCase):
    # A phase that names no test file gets a command with a {tests:...} placeholder; the gate fills it with the test
    # files the coder created.
    def filled_command(self, repo_files, phase, marker):
        repo = self.new_repo(repo_files)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        commands = gate_commands.derive_gate_commands(repo, phase)
        test_command = next(command for command in commands if marker in command)
        return coder_gate.fill_files(test_command, str(repo))

    def package_files(self, folder, names, package_json, lock_file="pnpm-lock.yaml"):
        repo_files = {f"{folder}/{name}": "export {}\n" for name in names}
        repo_files[f"{folder}/package.json"] = package_json
        if lock_file:
            repo_files[lock_file] = ""
        return repo_files

    def filled_test_script(self, test_script, lock_file=None):
        names = ("src/a.js", "src/foo.spec.js", "src/__tests__/foo.js")
        repo_files = self.package_files("pkg", names, json.dumps({"scripts": {"test": test_script}}), lock_file)
        return self.filled_command(repo_files, "**File**: `pkg/src/a.js`\n", "pkg test")

    def test_a_vitest_phase_naming_no_test_file_runs_every_test_file_the_coder_creates(self):
        names = ("src/existing.ts", "src/foo.spec.js", "src/foo.test.mts", "src/__tests__/foo.jsx", "src/helper.js")
        repo_files = self.package_files("backend", names, '{"devDependencies": {"vitest": "1"}}')

        filled = self.filled_command(repo_files, "**File**: `backend/src/existing.ts`\n", "vitest")

        self.assertEqual("pnpm -C backend exec vitest run src/foo.spec.js src/foo.test.mts", filled)

    def test_a_jest_phase_naming_no_test_file_also_runs_the_script_files_under_tests(self):
        names = ("src/a.ts", "src/foo.spec.js", "src/__tests__/foo.jsx", "src/helper.js")
        repo_files = self.package_files("pkg", names, '{"devDependencies": {"jest": "29"}}')

        filled = self.filled_command(repo_files, "**File**: `pkg/src/a.ts`\n", "jest")

        self.assertEqual("pnpm -C pkg exec jest src/__tests__/foo.jsx src/foo.spec.js", filled)

    def test_an_npm_test_script_that_wraps_jest_also_runs_the_script_files_under_tests(self):
        expected = {
            "react-scripts test": "npm --prefix pkg test -- src/__tests__/foo.js src/foo.spec.js",
            "jest --ci": "npm --prefix pkg test -- src/__tests__/foo.js src/foo.spec.js",
            "mocha": "npm --prefix pkg test -- src/foo.spec.js",
        }
        for test_script, wanted in expected.items():
            with self.subTest(test_script=test_script):
                self.assertEqual(wanted, self.filled_test_script(test_script))

    def test_a_pnpm_test_script_gets_the_test_files_without_a_double_dash(self):
        filled = self.filled_test_script("mocha", "pnpm-lock.yaml")

        self.assertEqual("pnpm -C pkg test src/foo.spec.js", filled)

    def test_a_yarn_test_script_gets_the_test_files_after_a_double_dash(self):
        filled = self.filled_test_script("mocha", "yarn.lock")

        self.assertEqual("yarn --cwd pkg test -- src/foo.spec.js", filled)

    def test_a_python_phase_naming_no_test_file_runs_every_test_file_the_coder_creates(self):
        names = (
            "app/models.py",
            "app/test_models.py",
            "app/orders_test.py",
            "app/conf.py",
            "tests/__init__.py",
            "tests/conftest.py",
        )
        repo_files = dict.fromkeys(names, "")
        repo_files["pyproject.toml"] = ""

        filled = self.filled_command(repo_files, "**File**: `app/models.py`\n", "pytest")

        self.assertEqual("python3 -m pytest app/orders_test.py app/test_models.py", filled)

    def test_directory_changing_django_launchers_resolve_labels_manage_and_ruff_from_runner_cwd(self):
        in_venv = '#!/usr/bin/env bash\nexec "$@"\n'
        base_files = {
            "pyproject.toml": "[tool.ruff]\n",
            "backend/manage.py": "print('ok')\n",
            "backend/scripts/in-venv": in_venv,
            "backend/app/tests/test_api.py": "",
        }
        for with_root_shell in (False, True):
            files = dict(base_files)
            if with_root_shell:
                files["manage.py"] = "#!/usr/bin/env bash\nexit 0\n"
            for launcher in (
                "env -C backend ./scripts/in-venv",
                "uv run --directory=backend ./scripts/in-venv",
            ):
                listed = f"{launcher} python manage.py test --settings app.test"
                with self.subTest(with_root_shell=with_root_shell, launcher=launcher):
                    repo = self.new_repo(files)
                    (repo / "backend/scripts/in-venv").chmod(0o755)
                    commands = gate_commands.derive_gate_commands_for(
                        repo, ["backend/app/tests/test_api.py"], [listed], include_changed_tests=True
                    )
                    filled = [
                        coder_gate_commands.fill_files(cmd, str(repo), paths=["backend/app/tests/test_api.py"])
                        for cmd in commands
                    ]
                    self.assertEqual(
                        [
                            f"{launcher} python -m ruff check --force-exclude app/tests/test_api.py",
                            f"{launcher} python manage.py test app.tests.test_api --settings app.test --noinput",
                        ],
                        filled,
                    )

        repo = self.new_repo(base_files)
        (repo / "backend/scripts/in-venv").chmod(0o755)
        project_listed = "uv run --project=backend python backend/manage.py test --settings app.test"
        commands = gate_commands.derive_gate_commands_for(
            repo, ["backend/app/tests/test_api.py"], [project_listed], include_changed_tests=True
        )
        filled = [
            coder_gate_commands.fill_files(cmd, str(repo), paths=["backend/app/tests/test_api.py"]) for cmd in commands
        ]
        self.assertEqual(
            [
                "uv run --project=backend python -m ruff check --force-exclude backend/app/tests/test_api.py",
                "uv run --project=backend python backend/manage.py test app.tests.test_api "
                "--settings app.test --noinput",
            ],
            filled,
        )

    def test_derived_ruff_gate_command_honors_repo_exclude_on_explicit_paths(self):
        repo = self.new_repo(
            {
                "pyproject.toml": '[tool.ruff]\nexclude = ["migrations/**"]\n',
                "migrations/0001_initial.py": "import os\n",
                "app/models.py": "VALUE = 1\n",
            }
        )
        commands = gate_commands.derive_gate_commands_for(
            repo, ["migrations/0001_initial.py", "app/models.py"], [], include_changed_tests=False
        )
        ruff_cmd = coder_gate_commands.fill_files(
            commands[0], str(repo), paths=["migrations/0001_initial.py", "app/models.py"]
        )
        passed = subprocess.run(ruff_cmd, shell=True, cwd=repo, capture_output=True, text=True)
        self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)

        (repo / "app/models.py").write_text("import os\n")
        failed = subprocess.run(ruff_cmd, shell=True, cwd=repo, capture_output=True, text=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("app/models.py", failed.stdout)
        self.assertNotIn("migrations/0001_initial.py", failed.stdout)

    def test_declared_repo_or_plan_lint_command_replaces_plain_ruff_check(self):
        repo_with_script = self.new_repo(
            {
                "pyproject.toml": RUFF_CONFIG,
                "tests/lint.sh": '#!/usr/bin/env bash\nruff check "$@"\n',
                "app/models.py": "",
            }
        )
        script_commands = gate_commands.derive_gate_commands(repo_with_script, "**File**: `app/models.py`\n")
        self.assertEqual(["bash tests/lint.sh {files:.py}", "python3 -m pytest {tests:.py}"], script_commands)

        repo_with_plan_lint = self.new_repo({"pyproject.toml": RUFF_CONFIG, "app/models.py": ""})
        phase = (
            "**File**: `app/models.py`\n\n#### Automated Verification:\n\n"
            "- [ ] **Lint**: complexity clean — `ruff check --select C901 app/models.py`\n"
        )
        plan_commands = gate_commands.derive_gate_commands(repo_with_plan_lint, phase)
        self.assertEqual(
            ["python3 -m pytest {tests:.py}", "ruff check --select C901 app/models.py"],
            plan_commands,
        )


TINY_TEST = (
    "import unittest\n\n\nclass TinyTest(unittest.TestCase):\n"
    "    def test_one(self):\n        self.assertTrue(True)\n\n"
    "    def test_two(self):\n        self.assertTrue(True)\n\n\n"
    "if __name__ == '__main__':\n    unittest.main()\n"
)


if __name__ == "__main__":
    unittest.main()
