"""Coder gate command scope and package manager folder flags."""

import importlib
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths
from coder_gate_test_support import GIT_IDENTITY, CommandCheckScopeCase, load_check_scope

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import coder_gate_commands

check_scope = load_check_scope()
check_scan = importlib.import_module("check_scan")
pytest_config = importlib.import_module("pytest_config")


class CommandCheckScopeTests(CommandCheckScopeCase):
    def test_an_npm_prefix_exec_step_scopes_against_the_callers_folder(self):
        scanned_cwds = {}

        def record_cwd(simple_command, scan, assigned_names):
            scanned_cwds[simple_command.written_command] = simple_command.cwd

        with mock.patch.object(check_scan, "scan_words", record_cwd):
            check_scan.scan_command("npm --prefix pkg exec -- vitest run x", self.project, check_scan.CheckScan())
            check_scan.scan_command("pnpm -C pkg exec vitest run x", self.project, check_scan.CheckScan())

        self.assertEqual(self.project, scanned_cwds["npm --prefix pkg exec -- vitest run x"])
        self.assertEqual(self.project / "pkg", scanned_cwds["pnpm -C pkg exec vitest run x"])

    def test_a_directory_only_test_path_is_whole_only_when_it_is_the_repos_test_root(self):
        (self.project / "tests/unit").mkdir(parents=True)
        (self.project / "spec").mkdir()
        (self.project / "src/tests").mkdir(parents=True)
        cases = {
            "pytest tests/": "whole",
            "pytest tests": "whole",
            "pytest ./tests": "whole",
            "python -m pytest -q tests/": "whole",
            "pytest tests/unit": "targeted",
            "pytest tests/unit/": "targeted",
            "pytest tests/test_x.py": "targeted",
            "pytest src/tests": "targeted",
            "pytest spec": "targeted",
            "pytest tests/ --ignore=tests/slow": "targeted",
            "pytest tests/ -k slow": "targeted",
            "pytest tests/ tests/unit": "targeted",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_a_selection_flag_with_its_value_attached_and_a_rerun_flag_are_a_scope(self):
        cases = {
            "pytest -kfoo": "targeted",
            "uv run pytest -kfoo": "targeted",
            "pytest -mslow": "targeted",
            "npm test -- --testNamePattern=foo": "targeted",
            "npx jest --testPathPattern=src": "targeted",
            "pytest --lf": "targeted",
            "pytest --last-failed": "targeted",
            "pytest --sw": "targeted",
            "pytest --collect-only": "targeted",
            "pytest -q": "whole",
            "python -m unittest tests.test_a": "targeted",
            "python -m unittest -v tests.test_a": "targeted",
            "python -m unittest": "none",
            "python -m unittest discover": "none",
            "python -m unittest -v discover -s tests": "none",
            "python -m unittest -kfoo": "targeted",
            "python -m unittest discover -k foo": "targeted",
            "python -m unittest discover -s tests -p test_a*.py": "targeted",
            "python -m unittest discover tests test_a.py": "targeted",
            "python -m unittest discover tests": "none",
            "npx vitest run --test-name-pattern=foo": "targeted",
            "bun test --test-name-pattern=foo": "targeted",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_a_test_root_folder_is_a_path_for_a_javascript_test_run(self):
        (self.project / "tests").mkdir()

        for command in ("npx jest tests", "vitest tests", "npm test tests", "bun test tests"):
            with self.subTest(command):
                self.assertEqual("targeted", self.scope(command))

    def test_a_directory_only_test_path_is_whole_only_when_the_paths_cover_every_test_root(self):
        (self.project / "spec").mkdir()
        (self.project / "integration").mkdir()
        (self.project / "pytest.ini").write_text("[pytest]\ntestpaths = spec integration\n")
        cases = {
            "pytest spec": "targeted",
            "pytest integration/": "targeted",
            "pytest spec integration": "whole",
            "pytest integration ./spec/": "whole",
            "pytest spec integration -k slow": "targeted",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_a_flagged_command_is_scanned_in_its_flag_folder_with_the_bare_words(self):
        scanned = []
        scan = check_scan.CheckScan()
        with mock.patch.object(check_scan, "scan_words", side_effect=lambda command, *_: scanned.append(command)):
            check_scan.scan_command("pnpm -C pkg exec vitest run a.test.ts", str(self.project), scan)
            check_scan.scan_command("cd pkg && pnpm exec vitest run a.test.ts", str(self.project), scan)

        flagged, changed_directory = scanned
        self.assertEqual(self.project / "pkg", pathlib.Path(flagged.cwd))
        self.assertEqual(["pnpm", "exec", "vitest", "run", "a.test.ts"], flagged.words)
        self.assertEqual(changed_directory.words, flagged.words)
        self.assertEqual(pathlib.Path(changed_directory.cwd), pathlib.Path(flagged.cwd))

    def test_a_flagged_command_naming_every_test_root_of_its_flag_folder_reads_as_whole(self):
        package = self.project / "pkg"
        (package / "spec").mkdir(parents=True)
        (package / "integration").mkdir()
        (package / "pytest.ini").write_text("[pytest]\ntestpaths = spec integration\n")
        # Only a pytest run reads test roots, and no folder-flag package manager runs pytest, so the scope is read at
        # the scan: the flagged form hands the scope reader the same folder and words as the `cd` form, and
        # that folder holds the test roots the words name.
        scanned = []
        for path_words in ("spec integration", "spec"):
            scanned.clear()
            scan = check_scan.CheckScan()
            with mock.patch.object(check_scan, "scan_words", side_effect=lambda command, *_: scanned.append(command)):
                check_scan.scan_command(f"pnpm -C pkg exec pytest {path_words}", str(self.project), scan)
                check_scan.scan_command(f"cd pkg && pnpm exec pytest {path_words}", str(self.project), scan)

            flagged, changed_directory = scanned
            self.assertEqual(changed_directory.words, flagged.words, path_words)
            self.assertEqual(pathlib.Path(changed_directory.cwd), pathlib.Path(flagged.cwd), path_words)
            self.assertEqual({"spec", "integration"}, pytest_config.configured_test_roots(flagged.cwd), path_words)
            self.assertEqual(
                check_scope.direct_check_scope(changed_directory.words, changed_directory.cwd),
                check_scope.direct_check_scope(flagged.words, flagged.cwd),
                path_words,
            )

    def test_a_tests_folder_beside_the_testpaths_is_not_a_test_root(self):
        (self.project / "tests").mkdir()
        (self.project / "spec").mkdir()
        (self.project / "pytest.ini").write_text("[pytest]\ntestpaths = spec\n")
        cases = {
            "pytest spec": "whole",
            "pytest tests": "targeted",
            "pytest spec tests": "targeted",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_testpaths_globs_name_the_test_root_folders_they_match(self):
        (self.project / "tests/unit").mkdir(parents=True)
        (self.project / "tests/slow").mkdir()
        (self.project / "pkg_a/tests").mkdir(parents=True)
        (self.project / "pkg_b/tests").mkdir(parents=True)
        configs = {
            "tests/*": {
                "pytest tests/unit tests/slow": "whole",
                "pytest tests/unit": "targeted",
                "pytest tests": "targeted",
            },
            "pkg_*/tests": {"pytest pkg_a/tests pkg_b/tests": "whole", "pytest pkg_a/tests": "targeted"},
        }
        for testpaths, cases in configs.items():
            (self.project / "pytest.ini").write_text(f"[pytest]\ntestpaths = {testpaths}\n")
            for command, expected in cases.items():
                with self.subTest(testpaths=testpaths, command=command):
                    self.assertEqual(expected, self.scope(command))

    def test_testpaths_naming_a_file_keep_the_file_as_a_test_root(self):
        (self.project / "tests").mkdir()
        (self.project / "test_smoke.py").write_text("")
        (self.project / "pytest.ini").write_text("[pytest]\ntestpaths = tests test_smoke.py\n")
        cases = {"pytest tests": "targeted", "pytest tests test_smoke.py": "whole"}
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_a_directory_only_test_path_with_no_tests_folder_is_targeted(self):
        self.assertEqual("targeted", self.scope("pytest tests/"))

    def test_the_pytest_testpaths_of_the_repo_are_a_test_root(self):
        (self.project / "spec").mkdir()
        configs = {
            "pytest.ini": "[pytest]\ntestpaths = spec\n",
            "tox.ini": "[pytest]\ntestpaths =\n    spec\n",
            "setup.cfg": "[tool:pytest]\ntestpaths = spec\n",
            "pyproject.toml": "[tool.pytest.ini_options]\ntestpaths = ['spec']\n",
        }
        for name, text in configs.items():
            with self.subTest(name):
                config_file = self.project / name
                config_file.write_text(text)
                try:
                    self.assertEqual("whole", self.scope("pytest spec"))
                    self.assertEqual("whole", self.scope("pytest spec/"))
                finally:
                    config_file.unlink()

    def test_a_test_root_folder_is_a_path_for_a_lint_run(self):
        (self.project / "tests").mkdir()

        for command in ("ruff check tests", "eslint tests", "npm run lint tests"):
            with self.subTest(command):
                self.assertEqual("targeted", self.scope(command))

    def test_a_pyproject_testpaths_string_is_a_test_root(self):
        (self.project / "spec").mkdir()
        (self.project / "pyproject.toml").write_text("[tool.pytest.ini_options]\ntestpaths = 'spec'\n")

        self.assertEqual("whole", self.scope("pytest spec"))

    def test_a_pyproject_that_cannot_be_read_names_no_testpaths(self):
        (self.project / "spec").mkdir()
        (self.project / "pyproject.toml").write_text("[tool.pytest.ini_options\n")

        self.assertEqual("targeted", self.scope("pytest spec"))

    def test_a_direct_command_is_judged_whole_targeted_or_none(self):
        cases = {
            "pytest": "whole",
            "npm run build": "whole",
            "FOO=1 pytest .": "whole",
            "pytest tests/test_x.py": "targeted",
            "jest --onlyChanged": "targeted",
            "git status": "none",
            "pytest 'unclosed": "unresolved",
            "poetry run pytest": "whole",
            "pipenv run pytest": "whole",
            "poetry run pytest tests/test_x.py": "targeted",
            ".venv/bin/python -m pytest": "whole",
            ".venv/bin/python -m pytest tests/test_x.py": "targeted",
            "python manage.py test": "whole",
            "pipenv run python manage.py test": "whole",
            "python manage.py test --noinput": "whole",
            "python manage.py test app.tests": "targeted",
            "python manage.py migrate": "none",
            "python manage.py test -v 2": "whole",
            "python manage.py test --settings x": "whole",
            "./manage.py test": "whole",
            "python backend/manage.py test": "whole",
            "poetry run python backend/manage.py test app.tests": "targeted",
            "python3.12 -m pytest": "whole",
            "uv run pytest": "whole",
            "timeout 60 docker exec c pytest": "whole",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_a_runner_read_by_its_flags_is_targeted_on_a_name_or_selector_and_none_without(self):
        targeted = (
            "cargo test empty_input",
            "cargo test tests/foo.rs",
            "cargo test -p core",
            "cargo test --package=core",
            "cargo test --test integration",
            "cargo test --test=integration",
            "cargo test --bench=parse",
            "cargo test --lib",
            "cargo test --doc",
            "cargo test --bins",
            "cargo nextest run parser",
            "cargo nextest run -E 'test(parser)'",
            "cargo nextest run -E='test(parser)'",
            "go test -run TestX ./...",
            "go test -run=TestX ./...",
            "go test ./pkg/...",
            "go test .",
            "rspec spec",
            "rspec -e login",
            "bundle exec rspec spec/models/user_spec.rb",
            "mypy src",
            "pyright src",
            "phpunit tests",
            "phpunit --filter testLogin",
            "phpunit --filter=testLogin",
            "bats -p test/login.bats",
            "docker compose exec web cargo test tests/x.rs",
            "mypy -p app",
            "go test -fuzz=FuzzParse",
            "mypy --module=app",
            "rspec --pattern=spec/models",
            "rspec --only-failures",
            "bats --filter=login",
            "cargo nextest run --skip=slow",
            "cargo nextest run --run-ignored only",
            "cargo nextest run --run-ignored=ignored-only",
            "cargo nextest run --partition hash:1/2",
            "cargo nextest run --partition=count:1/3",
            "cargo test -- --ignored",
            "npx rspec spec",
            "npx mypy src",
            "bunx mypy src",
            "phpunit --group=slow",
            "phpunit --testsuite=unit",
            "dotnet test --filter=Login",
            "bats --filter-tags=smoke",
            "rspec --tag=slow",
            "rspec --example=login",
            "go test -skip=TestX ./...",
            "mypy --package=app",
            "cargo nextest run --filterset='test(x)'",
            "cargo test --tests",
            "rspec --next-failure",
            "cargo test --bin=app",
            "cargo test --example=demo",
            "cargo test --examples",
            "cargo test --benches",
            "cargo nextest run --filter-expr=x",
            "tsc src/a.ts",
            "npx tsc src/a.ts",
        )
        whole_runs_read_none = (
            "mypy .",
            "pyright .",
            "rspec .",
            "phpunit .",
            "bats .",
            "dotnet test .",
            "cargo test",
            "cargo nextest run",
            "cargo +nightly test",
            "cargo test --manifest-path=/r/a/Cargo.toml",
            "cargo test --target-dir target/x",
            "cargo test --color always",
            "cargo clippy --workspace -- -D warnings",
            "go test ./...",
            "go vet -p 4 ./...",
            "go test -coverprofile cover/c.out ./...",
            "go build -o bin/app ./...",
            "go test -mod vendor ./...",
            "tsc -p packages/web/tsconfig.json",
            "npx tsc --project packages/web/tsconfig.json",
            "tsc -t es2020 --noEmit",
            "dotnet test --project src/App",
            "dotnet test --logger trx",
            "bats -p",
            "rspec --format documentation",
            "bundle exec rspec --format progress",
            "phpunit --configuration phpunit.xml",
            "mypy --python-version 3.11",
            "pyright --pythonversion 3.11",
            "go test -coverpkg ./pkg/... ./...",
            "go test -bench . ./...",
            "go test -benchtime 2s -trace t.out ./...",
            "go test -fuzztime 10s ./...",
            "phpunit -d memory_limit=1G",
            "cargo nextest run --retries 2",
            "phpunit --coverage-clover coverage.xml",
            "rspec --out results.txt .",
            "go test -buildmode pie ./...",
            "cargo test --workspace -- --format terse",
            "cargo test -- --logfile out.txt",
            "bats -j 4 .",
            "pyright --level error .",
            'dotnet test --collect "Code Coverage"',
            "cargo nextest run --run-ignored all",
            "cargo nextest run --run-ignored=default",
            "cargo nextest run -P ci",
            "phpunit --cache-directory .cache",
            "phpunit --processes 4",
            "phpunit --log-tap out.tap",
            "rspec --failure-exit-code 2",
            "rspec --deprecation-out log.txt",
            "rspec -O .rspec-ci",
            "dotnet test --results-directory out",
            "dotnet test -e CI=1",
            "dotnet test --blame-hang-timeout 5m",
            "mypy --always-true DEBUG .",
        )

        for command in targeted:
            with self.subTest(targeted=command):
                self.assertEqual("targeted", self.scope(command))

        # A whole run of these runners stays "none", so the coder gate lets a coder run it.
        for command in whole_runs_read_none:
            with self.subTest(whole=command):
                self.assertEqual("none", self.scope(command))

    def test_a_run_that_excludes_part_of_the_suite_is_targeted(self):
        excluding_runs = (
            "cargo clippy --workspace --exclude foo -- -D warnings",
            "cargo test --workspace --exclude=foo",
            "cargo nextest run --workspace --exclude foo",
            "mypy --exclude tests .",
            "mypy --exclude=tests .",
            "rspec --exclude-pattern spec/slow/**",
            "rspec --exclude-pattern=spec/slow/**",
            "phpunit --exclude-group slow",
            "phpunit --exclude-group=slow",
            "phpunit --exclude-filter=testSlow",
            "phpunit --exclude-testsuite unit",
            "phpunit --exclude-testsuite=unit",
            "bats --negative-filter=slow .",
            "python manage.py test --exclude-tag slow",
            "python manage.py test --exclude-tag=slow",
            "pytest --ignore=tests/slow",
            "pytest --ignore-glob=tests/slow*",
            "pytest --deselect=tests/test_a.py::t",
            "npx vitest run --exclude=src/slow",
            "npx jest --testPathIgnorePatterns=slow",
            "npm test -- --testPathIgnorePatterns=slow",
            "npm test -- --exclude-tag=slow",
            "yarn test --exclude-tag=slow",
            "npx eslint --ignore-pattern=src/gen .",
            "npx eslint --ignore-path=.eslintignore .",
            "ruff check --exclude=src/gen",
            "ruff check --extend-exclude=src/gen",
        )

        for command in excluding_runs:
            with self.subTest(command=command):
                self.assertEqual("targeted", self.scope(command))

    def test_a_run_with_a_flag_that_leaves_nothing_out_is_whole(self):
        whole_runs = (
            "pytest --import-mode=importlib",
            "npx vitest run --reporter=verbose",
            "npx eslint --max-warnings=0 .",
            "ruff check --output-format=github",
            "python manage.py test --settings=x",
            "ruff check --ignore=E501 .",
        )

        for command in whole_runs:
            with self.subTest(command=command):
                self.assertEqual("whole", self.scope(command))


class PackageFolderFlagTests(unittest.TestCase):
    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.repo = pathlib.Path(temp_directory.name).resolve()
        self.env = {**os.environ, **GIT_IDENTITY}
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True, env=self.env)
        (self.repo / "pkg" / "src").mkdir(parents=True)
        (self.repo / "pkg" / "src" / "a.ts").write_text("export {}\n")
        (self.repo / "other.ts").write_text("export {}\n")

    def test_files_resolve_against_the_folder_a_package_manager_flag_names(self):
        commands = {
            "pnpm": "pnpm -C pkg exec eslint {files:.ts}",
            "npm": "npm --prefix pkg exec -- eslint {files:.ts}",
            "yarn": "yarn --cwd pkg run eslint {files:.ts}",
        }
        for manager, command in commands.items():
            with self.subTest(manager=manager):
                filled = coder_gate_commands.fill_files(command, str(self.repo))
                if manager == "npm":
                    # npm exec runs in the caller's folder, so the paths stay repo-relative.
                    self.assertEqual(command.replace("{files:.ts}", "other.ts pkg/src/a.ts"), filled)
                    continue

                self.assertEqual(command.replace("{files:.ts}", "src/a.ts"), filled)

    def test_an_npm_prefix_exec_step_runs_in_the_repo_folder(self):
        command = "npm --prefix pkg exec -- vitest run {files}"

        self.assertEqual(str(self.repo), coder_gate_commands.command_directory(command, str(self.repo)))

    def test_command_directory_reads_the_folder_flag_a_cd_and_an_env_prefix(self):
        cases = {
            "pnpm -C": "pnpm -C pkg exec eslint x.ts",
            "npm --prefix": "npm --prefix pkg run lint",
            "yarn --cwd": "yarn --cwd pkg run eslint x.ts",
            "env prefix": "CI=1 pnpm -C pkg exec eslint x.ts",
            "cd wins over a flag": "cd pkg && pnpm -C other exec eslint x.ts",
        }
        for label, command in cases.items():
            with self.subTest(label):
                found = coder_gate_commands.command_directory(command, str(self.repo))
                self.assertEqual(str(self.repo / "pkg"), found, label)
        unflagged = coder_gate_commands.command_directory("pnpm exec eslint x.ts", str(self.repo))
        self.assertEqual(str(self.repo), unflagged)

    def test_package_folder_split(self):
        cases = [
            (["pnpm", "-C", "pkg", "exec", "x"], "pkg", ["pnpm", "exec", "x"]),
            (["pnpm", "-C"], None, ["pnpm", "-C"]),
            (["pnpm", "exec", "-C", "x"], None, ["pnpm", "exec", "-C", "x"]),
            (["npm", "-C", "pkg", "test"], None, ["npm", "-C", "pkg", "test"]),
            ([], None, []),
        ]
        for words, folder, bare in cases:
            with self.subTest(words=words):
                self.assertEqual((folder, bare), check_scope.package_folder_split(words))

    def test_package_exec_runner_reads_binary_runs_only(self):
        cases = [
            ("npm --prefix pkg exec -- vitest run x", ["vitest", "run", "x"]),
            ("npm exec vitest", ["vitest"]),
            ("pnpm -C pkg exec tsc --noEmit", ["tsc", "--noEmit"]),
            ("yarn --cwd pkg run eslint x.ts", ["eslint", "x.ts"]),
            ("yarn --cwd pkg run typecheck", None),
            ("yarn run lint", None),
            ("npm run lint", None),
            ("pnpm -C pkg test", None),
        ]
        for command, wanted in cases:
            with self.subTest(command=command):
                _, bare_words = check_scope.package_folder_split(command.split())
                self.assertEqual(wanted, check_scope.package_exec_runner(bare_words))

    def test_yarn_run_scripts_stay_checks(self):
        for script in ("lint", "build", "typecheck", "test"):
            with self.subTest(script=script):
                self.assertTrue(check_scope.is_check(f"yarn run {script}"))
        self.assertEqual("whole", check_scan.command_check_scope("yarn run test", str(self.repo)))
        self.assertEqual("whole", check_scan.command_check_scope("yarn run build", str(self.repo)))
        self.assertEqual("targeted", check_scan.command_check_scope("yarn run test a.test.ts", str(self.repo)))

    def test_a_script_run_with_a_folder_flag_scores_as_without_it(self):
        pairs = [
            ("npm --prefix pkg test -- src/a.test.ts", "npm test -- src/a.test.ts"),
            ("pnpm -C pkg test -- src/a.test.ts", "pnpm test -- src/a.test.ts"),
            ("yarn --cwd pkg test -- src/a.test.ts", "yarn test -- src/a.test.ts"),
            ("npm --prefix pkg run build", "npm run build"),
            ("pnpm -C pkg run build", "pnpm run build"),
            ("yarn --cwd pkg run build", "yarn run build"),
        ]
        for flagged, plain in pairs:
            with self.subTest(flagged=flagged):
                self.assertEqual(
                    check_scan.command_check_scope(plain, str(self.repo)),
                    check_scan.command_check_scope(flagged, str(self.repo)),
                )
                self.assertNotEqual("none", check_scan.command_check_scope(flagged, str(self.repo)))
        for command in ("npm --prefix pkg run typecheck", "pnpm -C pkg run typecheck", "yarn --cwd pkg run typecheck"):
            with self.subTest(command=command):
                self.assertTrue(check_scope.is_check(command))

    def test_a_binary_run_with_a_folder_flag_scores_as_the_bare_binary(self):
        plain = "npx tsc --noEmit"
        flagged_commands = (
            "npm --prefix pkg exec -- tsc --noEmit",
            "pnpm -C pkg exec tsc --noEmit",
            "yarn --cwd pkg run tsc --noEmit",
        )
        for flagged in flagged_commands:
            with self.subTest(flagged=flagged):
                self.assertEqual(
                    check_scan.command_check_scope(plain, str(self.repo)),
                    check_scan.command_check_scope(flagged, str(self.repo)),
                )
                self.assertTrue(check_scope.is_check(flagged))

    def test_a_folder_flag_command_with_a_targeted_test_file_is_no_whole_check(self):
        commands = (
            "pnpm -C pkg exec vitest run src/a.test.ts",
            "npm --prefix pkg exec -- vitest run src/a.test.ts",
            "yarn --cwd pkg run vitest run src/a.test.ts",
        )
        for command in commands:
            with self.subTest(command=command):
                self.assertFalse(check_scan.runs_whole_check(command, str(self.repo)))
                self.assertEqual("targeted", check_scan.command_check_scope(command, str(self.repo)))


if __name__ == "__main__":
    unittest.main()
