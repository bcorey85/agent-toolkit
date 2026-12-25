"""Tests for check_output.py: which failures show a tool that could not start, and which lines name a failed test."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import check_output
import check_scan
import check_scope
import criteria_verdict
import test_run_output

CROSS = chr(0xD7)
PASS, NOT_PASS = "pass", "not pass"
NO_TESTS_RAN_FLAG = criteria_verdict.NO_TEST_MATCHED_FLAG
P, F, FZ, NT, NR = (
    check_output.PASSED,
    check_output.FAILED,
    check_output.FAILED_EXIT_ZERO,
    check_output.NO_TESTS_RAN,
    check_output.NOT_RUN,
)

# (name, command, exit code, output, verdict)
VERDICT_ROWS = (
    ("pass", "pytest tests/", 0, "===== 3 passed in 0.10s =====", P),
    (
        "plain fail",
        "pytest tests/",
        1,
        "FAILED tests/a.py::t - boom\n===== 1 failed, 2 passed in 0.1s =====",
        F,
    ),
    (
        "exit 0 fail",
        "npm test",
        0,
        " Test Files  1 failed (1)\n      Tests  1 failed | 2 passed (3)",
        FZ,
    ),
    ("piped tail", "pytest tests/ | tail -5", 0, "1 failed, 2 passed in 0.1s", FZ),
    (
        "django 0",
        "python manage.py test app",
        0,
        "Found 0 test(s).\nRan 0 tests in 0.000s\n\nNO TESTS RAN",
        NT,
    ),
    ("pytest 0", "pytest tests/ -k nothing", 0, "===== 42 deselected in 0.20s =====", NT),
    (
        "vitest 0",
        "npx vitest run -t totals",
        0,
        " Test Files  1 skipped (1)\n      Tests  7 skipped (7)",
        NT,
    ),
    (
        "cargo 0",
        "cargo test fault_codes",
        0,
        "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 11 filtered out",
        NT,
    ),
    (
        "chained 0",
        "python manage.py test app && pytest tests/",
        0,
        "Ran 0 tests in 0.000s\n\nOK\n===== 3 passed in 0.10s =====",
        NT,
    ),
    ("logs phrase", "pytest tests/", 0, "no tests ran\n===== 3 passed in 0.10s =====", NT),
    ("jest passNo", "npx jest --passWithNoTests", 0, "No tests found, exiting with code 0", NT),
    ("jest 0 total", "npm test", 0, "Test Suites: 0 total\nTests:       0 total\n", NT),
    ("non-test log", "cat ci.log", 0, "no tests ran\n===== 3 passed in 0.10s =====", P),
    ("filtered fail", "pytest tests/ -k totals", 0, "===== 1 failed in 0.10s =====", FZ),
    ("cat fail", "cat run.log", 0, "1 failed, 2 passed in 0.1s", FZ),
    ("bash fail", "bash tests/run.sh", 0, "1 failed, 2 passed in 0.1s", FZ),
    ("negated fail", "! pytest new_test.py", 0, "1 failed, 2 passed in 0.1s", FZ),
    ("negated filt", "! pytest t.py::test_new", 0, "1 failed in 0.10s", FZ),
    ("tail fail", "tail -5 run.log", 0, "1 failed, 2 passed in 0.1s", FZ),
    ("tail -n fail", "tail -n 50 run.log", 0, "1 failed, 2 passed in 0.1s", FZ),
    ("unreadable", "npm test; ls *(.)", 0, "no tests ran", NT),
    ("timeout", "pytest tests/", None, "", NR),
)
COARSE_OUTCOME = {P: PASS, F: NOT_PASS, FZ: NOT_PASS, NT: NOT_PASS}

COMMAND_ROWS = (
    ("pytest", True, "whole"),
    ("vitest", True, "whole"),
    ("jest", True, "whole"),
    ("npm test", True, "whole"),
    ("npm run lint", False, "whole"),
    ("cargo test", True, "none"),
    ("cargo test -p x", True, "targeted"),
    ("cargo nextest run", True, "none"),
    ("go test ./...", True, "none"),
    ("manage.py test app", True, "targeted"),
    ("ruff check", False, "whole"),
    ("tsc", False, "none"),
    ("bash tests/run.sh", False, "none"),
    ("cat run.log", False, "none"),
    ("! pytest x", True, "targeted"),
    ("cd a && pytest b.py", True, "targeted"),
    ("npm test && git diff", True, "whole"),
    ("mocha", True, "none"),
    ("npx mocha", True, "none"),
    ("make test-unit", True, "unresolved"),
    ("make -C x test", True, "unresolved"),
    ("just test", True, "none"),
    ("deno test", True, "none"),
    ("pnpm --filter api test", True, "none"),
)

NOT_RUNS_TESTS = (
    "git grep -n test -- src\nruff check tests/\ntest -f out.txt\nnpm run lint\ncd tests && ls\nruff check test\n"
    "npx eslint test\nmypy test-utils\nnpm install test-x\nnpm i test-utils\npnpm add test-helpers\n"
    "npm -D install test-x\n[ -f pytest ]"
)
RUNS_TESTS = (
    "npm run test:unit\ngo test ./pkg/...\nFOO=1 vitest run a.test.ts\nnpx mocha a.js\nnpm run typecheck && npm test\n"
    "cd pkg && npm test\n(cd pkg && pytest)\na&&pytest\npipenv run python backend/manage.py test app.tests\n"
    "make test-consistency ARGS=a.test.ts\npnpm --filter api test\nmake install test\nmake update test\n"
    "just install test\npnpm --filter add test\npython -m unittest tests.test_a\nuv run python3 -m unittest discover\n"
    "python3 tests/parallel_tests.py test_a.py\npython3 tests/parallel_tests.py\n"
    "nice -n 19 env CARGO_BUILD_JOBS=4 cargo nextest run --lib -E 'test(widget_sorts)'"
)
QUOTES_SUMMARY = (
    "cat a.log\ncd tests && ls\n! pytest x\nFOO=1 cat a.log\ntail -5 run.log\nhead run.log\nsed -n 1p run.log\n"
    "cat run.log | tail\nless run.log\nsort run.log | uniq\nawk 1 run.log\nwc -l run.log\nexport FOO=1; rg x\n"
    "[ -f run.log ] && cat run.log\nunset FOO; ls"
)
PRINTS_SUMMARY = 'bash tests/run.sh\ncd pkg && bash tests/run.sh\ncat a.log; pytest\ncat "a\npytest x | tail -5'
VITEST_ENV_GUARD = (
    "Error: Refusing to run the test suite — the environment does not look disposable:\n"
    "  - DATABASE_URL is not set\n\n Test Files  1 failed (1)\n      Tests  no tests\n"
)
PRISMA_UNSET = "error: Environment variable not found: DATABASE_URL.\n"
DJANGO_REFUSED = (
    'django.db.utils.OperationalError: connection to server at "127.0.0.1", port 5432 failed: Connection refused\n'
)


class CheckOutputTest(unittest.TestCase):
    def test_a_runner_that_cannot_start_is_named_unless_a_test_failed(self):
        failed_tests = (
            "FAIL: test_nested (test_memory_cap_scope.NestedCappedRunTest.test_nested)\n"
            "AssertionError: 0 != 1 : Failed to start transient scope unit: Unit run-p1-i2.scope was already "
            "loaded or has a fragment file.\n"
            "Failed to start transient scope unit: Unit run-p1-i2.scope was already loaded.\n"
            "Ran 19 tests in 2.1s\n\nFAILED (failures=1)\n",
            "FAIL: test_x (m.T)\nCommand not found: uv\n",
            "FAILED t.py::x - boom\nFailed to start transient scope unit: Unit run-p1-i2.scope was already loaded.\n",
        )
        for output in failed_tests:
            with self.subTest(output=output[:35]):
                self.assertIsNone(check_output.cannot_start_line(1, output))
        cannot_start = (
            "error: Failed to spawn: `pytest`\n  Caused by: No such file or directory (os error 2)",
            "Command not found: pytest",
            "Error: the command pytest could not be found within PATH or Pipfile's [scripts].",
            "Failed to start transient scope unit: Unit run-p123-i456.scope was already loaded or has a fragment file.",
        )
        for output in cannot_start:
            with self.subTest(cannot_start=output[:30]):
                self.assertEqual(output.splitlines()[0], check_output.cannot_start_line(2, output))

    def test_failing_test_lines(self):
        cargo_out = "\n".join(
            (
                "     Running tests/worker.rs (target/debug/deps/worker-1f2e)",
                "test worker_drains_the_queue ... ok",
                "       FAIL [  30.645s] (1890/1890) ledger::worker worker_exits_after_three_cache_busy_passes",
                "    test worker_exits_after_three_cache_busy_passes ... FAILED",
                "    thread 'worker_exits_after_three_cache_busy_passes' (2641884) panicked at tests/worker.rs:936:5:",
                "    assertion `left == right` failed: the worker kept running",
                "      left: 4\n     right: 3",
                "    note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace",
                "\ntest result: FAILED. 1889 passed; 1 failed; 0 ignored",
            )
        )
        self.assertEqual(
            [
                "FAIL [  30.645s] (1890/1890) ledger::worker worker_exits_after_three_cache_busy_passes",
                "test worker_exits_after_three_cache_busy_passes ... FAILED",
                "thread 'worker_exits_after_three_cache_busy_passes' (2641884) panicked at tests/worker.rs:936:5:",
            ],
            check_output.failing_test_lines(cargo_out),
        )
        self.assertEqual(
            ["thread 'tests::x_total' panicked at src/lib.rs:8:9:"],
            check_output.failing_test_lines(
                "thread 'tests::x_total' panicked at src/lib.rs:8:9:\n"
                "assertion `left == right` failed\n  left: 3\n right: 4"
            ),
        )
        multi = "\n".join(
            (
                "FAILED tests/test_a.py::test_one - assert 1 == 2",
                "ERROR tests/test_b.py - ImportError",
                "FAIL: test_x (app.tests.T)",
                "ERROR: test_y (app.tests.T)",
                " FAIL  src/a.test.ts > suite > case",
                f"   {CROSS} case 2",
                "FAILED tests/test_a.py::test_one - assert 1 == 2",
                "plain line",
            )
        )
        self.assertEqual(
            [
                "FAILED tests/test_a.py::test_one - assert 1 == 2",
                "ERROR tests/test_b.py - ImportError",
                "FAIL: test_x (app.tests.T)",
                "ERROR: test_y (app.tests.T)",
                "FAIL  src/a.test.ts > suite > case",
                f"{CROSS} case 2",
            ],
            check_output.failing_test_lines(multi),
        )
        logger_lines = "\n".join(
            (
                "ERROR django.request Internal Server Error: /api/export",
                "ERROR: some message from a logger",
                "ERROR something went wrong",
                "FAIL: test_x (a.B)",
                "FAILED tests/x.py::t - assert 1 == 2",
                "FAILED tests/y.py - collection error",
                "ERROR tests/z.py - ImportError",
                "ERROR: tests.test_broken (unittest.loader._FailedTest.tests.test_broken)",
                "ERROR: test_x (app.tests.T.test_x) (i=1)",
                "ERROR tests/test_a.py::test_b[param one] - x",
                "ERROR tests/x.py::T::t[x y]",
                "ERROR tests/a.py::t[a][b]",
            )
        )
        self.assertEqual(
            [
                "FAIL: test_x (a.B)",
                "FAILED tests/x.py::t - assert 1 == 2",
                "FAILED tests/y.py - collection error",
                "ERROR tests/z.py - ImportError",
                "ERROR: tests.test_broken (unittest.loader._FailedTest.tests.test_broken)",
                "ERROR: test_x (app.tests.T.test_x) (i=1)",
                "ERROR tests/test_a.py::test_b[param one] - x",
                "ERROR tests/x.py::T::t[x y]",
                "ERROR tests/a.py::t[a][b]",
            ],
            check_output.failing_test_lines(logger_lines),
        )
        capped_out = "\n".join(f"FAILED tests/test_a.py::test_{n}" for n in range(30)) + "\n" + "x\n" * 50
        self.assertEqual(20, len(check_output.failing_test_lines(capped_out)))
        unittest_out = (
            "FAIL: test_totals (orders.tests.OrderTest)\n" + "-" * 70 + "\nTraceback (most recent call last):\n"
            '  File "orders/tests.py", line 9, in test_totals\n    self.assertEqual(1, 2)\n'
            "AssertionError: 1 != 2\n\nRan 2 tests in 0.001s\n\nFAILED (failures=1)"
        )
        self.assertEqual(["FAIL: test_totals (orders.tests.OrderTest)"], check_output.failing_test_lines(unittest_out))

    def test_ansi_coloured_output(self):
        self.assertEqual(
            ["FAIL: test_x"], check_output.failing_test_lines("\x1b[31mFAIL: test_x\x1b[0m\nAssertionError: boom\n")
        )
        self.assertEqual(
            "Command not found: uv", check_output.cannot_start_line(1, "\x1b[31mCommand not found: uv\x1b[0m\n")
        )

    def test_importing_check_output_loads_no_makefile_or_pytest_config_reader(self):
        probe = "import sys, check_output; print(sorted({'makefile_text', 'pytest_config'} & set(sys.modules)))"
        env = {**os.environ, "PYTHONPATH": str(toolkit_paths.LIB_DIR)}
        loaded = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True, check=True)
        self.assertEqual(loaded.stdout.strip(), "[]")


class EnvironmentGapTest(unittest.TestCase):
    def test_environment_gap_and_sh_missing_tool(self):
        rows = (
            ("vitest env guard", VITEST_ENV_GUARD, "- DATABASE_URL is not set"),
            ("prisma unset variable", PRISMA_UNSET, "error: Environment variable not found: DATABASE_URL."),
            ("django refused connection", DJANGO_REFUSED, DJANGO_REFUSED.strip()),
            (
                "node refused",
                "Error: connect ECONNREFUSED 127.0.0.1:5432\n",
                "Error: connect ECONNREFUSED 127.0.0.1:5432",
            ),
            (
                "prisma unreachable",
                "Can't reach database server at `localhost:5432`\n",
                "Can't reach database server at `localhost:5432`",
            ),
        )
        for name, output, expected in rows:
            with self.subTest(name):
                self.assertEqual(expected, check_output.environment_gap_line(1, output))
        self.assertIsNone(
            check_output.environment_gap_line(1, '4 |     raise RuntimeError("DATABASE_URL is not set; ...")\n')
        )
        self.assertIsNone(
            check_output.environment_gap_line(1, "  - DATABASE_URL is not set\n Tests  2 failed | 3 passed (5)\n")
        )
        self.assertIsNone(check_output.environment_gap_line(0, PRISMA_UNSET))
        self.assertEqual("tsc", check_output.missing_tool(127, "sh: line 1: tsc: command not found\n"))


class CheckVerdictTest(unittest.TestCase):
    """check_verdict and the pass rule that calls it read every row the same way."""

    def criteria_outcome(self, command, code, output):
        verdict = criteria_verdict.judge_item(command, f"`{command}` exits 0", code, output)
        return (PASS if verdict.outcome == "GREEN" else NOT_PASS), verdict

    def test_verdict_edge_cases(self):
        command, output = "! pytest t.py -k nothing", "===== 42 deselected in 0.20s ====="
        self.assertEqual(P, check_output.check_verdict(command, 0, output))
        self.assertEqual("RED", criteria_verdict.judge_item(command, f"`{command}` exits 0", 0, output).outcome)
        self.assertEqual(P, check_output.check_verdict("rg -t py pytest scripts/", 0, "no tests ran"))
        self.assertEqual(
            NT,
            check_output.check_verdict(
                "npm test", 0, "\x1b[1mTest Suites:\x1b[22m 0 total\n\x1b[1mTests:\x1b[22m       0 total\n"
            ),
        )

    def test_check_verdict_and_the_criteria_pass_rule_agree_on_each_command_and_output(self):
        for name, command, code, output, verdict in VERDICT_ROWS:
            with self.subTest(name):
                self.assertEqual(verdict, check_output.check_verdict(command, code, output))
                if code is None:
                    continue
                criteria_result, item = self.criteria_outcome(command, code, output)
                self.assertEqual(COARSE_OUTCOME[verdict], criteria_result)
                if verdict == NT:
                    self.assertEqual(NO_TESTS_RAN_FLAG, item.flag)
                    self.assertIn(criteria_verdict.NO_TEST_MATCHED_NOTE, item.output)
                if verdict == FZ:
                    self.assertIsNone(item.flag)
                    self.assertIn(criteria_verdict.SUMMARY_FAILURE_NOTE, item.output)


class CommandClassificationTest(unittest.TestCase):
    """check_scope and check_scan answer every command question once."""

    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.repo = pathlib.Path(temp_directory.name)

    def test_each_command_gets_one_answer_from_check_scope_and_check_scan(self):
        for command, runs_tests, scope in COMMAND_ROWS:
            with self.subTest(command=command):
                self.assertEqual(runs_tests, check_scope.runs_tests(command))
                self.assertEqual(scope, check_scan.command_check_scope(command, self.repo))
                self.assertEqual(
                    command != "cat run.log" and command != "! pytest x",
                    check_output.prints_own_runner_summary(command),
                )

    def test_a_test_step_after_a_cd_piece_is_judged_in_the_directory_it_moved_to(self):
        (self.repo / "backend" / "tests").mkdir(parents=True)
        cases = {
            "cd backend; pytest tests": "whole",
            "cd backend || pytest tests/test_a.py": "targeted",
            "cd backend || \\\npytest tests/test_a.py": "targeted",
            "{ ruff check .; pytest tests/test_a.py; }": "targeted",
            "if true; then ruff check .; pytest tests/test_a.py; fi": "targeted",
            "{ ruff check . || pytest tests/test_a.py; }": "targeted",
        }
        for step, expected in cases.items():
            with self.subTest(step=step):
                self.assertEqual(expected, check_scan.step_check_scope(step, self.repo))

    def test_runs_tests_repo_runner_scope_and_summary_printing(self):
        runs = set(RUNS_TESTS.splitlines())
        for command in NOT_RUNS_TESTS.splitlines() + RUNS_TESTS.splitlines():
            with self.subTest(runs_tests=command):
                self.assertEqual(command in runs, check_scope.runs_tests(command))
        for command, scope in (
            ("python3 tests/parallel_tests.py test_a.py", "targeted"),
            ("python3 tests/parallel_tests.py test_a.py test_b.py", "targeted"),
            ("python3 tests/parallel_tests.py", "whole"),
        ):
            with self.subTest(scope=command):
                self.assertEqual(scope, check_scan.command_check_scope(command, self.repo))
        prints = set(PRINTS_SUMMARY.splitlines())
        for command in QUOTES_SUMMARY.splitlines() + PRINTS_SUMMARY.splitlines():
            with self.subTest(prints=command):
                self.assertEqual(command in prints, check_scope.prints_own_runner_summary(command))

    def test_filtered_runs_and_cargo_clippy(self):
        no_pass = "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 11 filtered out"
        filtered = (
            "cargo test fault_codes",
            "cargo test -- fault_codes",
            "cargo +nightly test fault_codes",
            "pytest -k fault",
            "make test -k fault",
            "cargo test --skip foo",
        )
        whole = (
            "cargo test",
            "cargo test -p core",
            "cargo test --lib",
            "cargo test --features a --color always",
            "pytest",
            "cargo test --retries 2",
            'echo "cargo test x"',
            "cargo test --",
            "cargo test 2>&1",
            "cargo test > log",
            "cargo test --lib 2>&1",
            "cargo test -E x",
            "cargo test -A warnings",
            "cargo test -W unused",
            "cargo test -D warnings",
            "cargo test --test-threads 4",
        )
        for command in filtered:
            with self.subTest(filtered=command):
                self.assertTrue(check_scope.names_test_filter(command))
                self.assertTrue(test_run_output.matches_no_test(command, 0, no_pass))
        for command in whole:
            with self.subTest(whole=command):
                self.assertFalse(check_scope.names_test_filter(command))
                self.assertFalse(test_run_output.matches_no_test(command, 0, no_pass))
        quoted = 'echo "cargo test x"'
        self.assertFalse(check_scope.runs_tests(quoted))
        self.assertEqual("none", check_scan.command_check_scope(quoted, self.repo))
        self.assertFalse(check_scope.names_test_filter(quoted))
        for command in ("echo 'cargo clippy' && cargo test --test orders", "git grep -n 'cargo clippy' -- crate"):
            steps = check_scope.step_words_after_wrappers(command)
            self.assertFalse(any(check_scope.step_runs_cargo_clippy(words) for words in steps))
        for command in (
            "cd crate && nice -n 19 cargo +nightly clippy --lib",
            "cargo --locked clippy --lib",
            "cargo --manifest-path crate/Cargo.toml clippy",
        ):
            steps = check_scope.step_words_after_wrappers(command)
            self.assertTrue(any(check_scope.step_runs_cargo_clippy(words) for words in steps))


class CheckOutputMissingToolTest(unittest.TestCase):
    def test_missing_tool(self):
        found = (
            ("bash", "bash: pipenv: command not found", "pipenv"),
            ("sh", "/bin/sh: line 1: uv: command not found", "uv"),
            ("dash", "sh: 1: poetry: not found", "poetry"),
            ("zsh", "zsh: command not found: pdm", "pdm"),
            ("pyenv", "pyenv: pipenv: command not found", "pipenv"),
            ("after output", "collecting\nbash: ruff: command not found\n", "ruff"),
            ("ansi", "\x1b[31mbash: ruff: command not found\x1b[0m", "ruff"),
        )
        for msg, output, tool in found:
            with self.subTest(msg):
                self.assertEqual(tool, check_output.missing_tool(127, output))
        none_cases = (
            "",
            "bash: line 1: pipenv: command not found",
            "sh: 1: ./scripts/foo.sh: not found",
            "/bin/sh: 1: /opt/run/foo.sh: not found",
            "AssertionError: uv: command not found",
            "bash: ./run.sh: No such file or directory",
            "bash: ./scripts/foo.sh: command not found",
            "pyenv: version `3.12.4' is not installed",
        )
        for output in none_cases:
            with self.subTest(output=output):
                self.assertIsNone(check_output.missing_tool(127, output))
        self.assertIsNone(check_output.missing_tool(1, "bash: pipenv: command not found"))
        self.assertEqual(
            "sh: 1: ./scripts/foo.sh: not found",
            check_output.cannot_start_line(127, "sh: 1: ./scripts/foo.sh: not found"),
        )
