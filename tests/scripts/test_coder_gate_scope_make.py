"""Coder gate Makefile, Docker and Bash hook refusal scope tests."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from coder_gate_test_support import GATE_SCRIPT, CommandCheckScopeCase


class MakeAndHookScopeTests(CommandCheckScopeCase):
    def test_make_scope_is_read_from_the_makefile(self):
        eight_deep = "".join(f"t{number}: t{number + 1}\n" for number in range(8)) + "t8:\n\tpytest\n"
        cases = [
            (
                "a runner wrapper is read through",
                {"Makefile": "test:\n\tpytest\n"},
                [("poetry run make test", "whole")],
            ),
            (
                "a recipe that runs the whole suite is whole",
                {"Makefile": "test:\n\tpytest\n"},
                [("make test", "whole")],
            ),
            (
                "a recipe that names a test file is targeted",
                {"Makefile": "test:\n\tpytest tests/test_x.py\n"},
                [("make test", "targeted")],
            ),
            (
                "no target runs the first goal",
                {"Makefile": ".PHONY: test lint\nlint:\n\truff check src\ntest:\n\tpytest\n"},
                [("make", "targeted")],
            ),
            (
                "no target honors the default goal variable",
                {"Makefile": ".DEFAULT_GOAL := test\nlint:\n\truff check src\ntest:\n\tpytest\n"},
                [("make", "whole")],
            ),
            (
                "prerequisites are followed",
                {"Makefile": "check: lint test\nlint:\n\truff check src\ntest:\n\t@pytest\n"},
                [("make check", "whole")],
            ),
            (
                "make recursion in a recipe is followed",
                {"Makefile": "all:\n\t$(MAKE) test\ntest:\n\t-pytest\n"},
                [("make all", "whole")],
            ),
            ("prerequisites that form a cycle end", {"Makefile": "a: b\nb: a\n"}, [("make a", "none")]),
            ("recursion deeper than the cap is unresolved", {"Makefile": eight_deep}, [("make t0", "unresolved")]),
            (
                "the directory option picks the makefile",
                {"sub/Makefile": "test:\n\tpytest\n", "Makefile": "test:\n\tpytest tests/a.py\n"},
                [
                    ("make -C sub test", "whole"),
                    ("make --directory=sub test", "whole"),
                    ("cd sub && make test", "whole"),
                    ("make test", "targeted"),
                ],
            ),
            (
                "the file option picks the makefile",
                {"ci.mk": "test:\n\tpytest\n", "Makefile": "test:\n\tpytest tests/a.py\n"},
                [("make -f ci.mk test", "whole"), ("make --file=ci.mk test", "whole"), ("make -fci.mk test", "whole")],
            ),
            (
                "variables in a recipe are expanded",
                {
                    "Makefile": "RUNNER = pytest\nARGS ?=\nBRACED := ${RUNNER}\ntest:\n\t$(RUNNER) $(ARGS)\n"
                    "other:\n\t${BRACED} tests/a.py\n"
                },
                [("make test", "whole"), ("make other", "targeted")],
            ),
            (
                "a recipe continued over lines is joined",
                {"Makefile": "test:\n\tpytest \\\n\t  tests/test_x.py\n"},
                [("make test", "targeted")],
            ),
            (
                "a variable argument is let through",
                {"Makefile": "test:\n\tpytest $(FILE)\n"},
                [("make test FILE=tests/test_x.py", "unresolved")],
            ),
            (
                "a variable assignment before make is let through",
                {"Makefile": "test:\n\tpytest $(TESTS)\n"},
                [("TESTS=tests/a.py make test", "unresolved")],
            ),
            (
                "order-only prerequisites are followed",
                {"Makefile": "check: lint | test\nlint:\n\truff check tests/a.py\ntest:\n\tpytest\n"},
                [("make check", "whole")],
            ),
            (
                "order-only prerequisites alone are followed",
                {"Makefile": "check: | test\ntest:\n\tpytest\n"},
                [("make check", "whole")],
            ),
            (
                "recipe lines inside a define block belong to no rule",
                {"Makefile": "test:\n\tpytest tests/a.py\ndefine HELP\n\tpytest\nendef\n"},
                [("make test", "targeted")],
            ),
            (
                "a target whose chain ran past the depth cap is read again by a shorter path",
                {"Makefile": "check: p test\np: q\nq: test\ntest: u\nu: v\nv:\n\tpytest\n"},
                [("make check", "whole")],
            ),
            (
                "recursion into another directory reads that directory's makefile",
                {
                    "Makefile": "test:\n\tpytest tests/a.py\nall:\n\t$(MAKE) -C sub test\n",
                    "sub/Makefile": "test:\n\tpytest\n",
                },
                [("make all", "whole")],
            ),
            (
                "recursion inside another directory reads that directory's makefile",
                {"Makefile": "test:\n\tpytest tests/a.py\n", "sub/Makefile": "all:\n\t$(MAKE) test\ntest:\n\tpytest\n"},
                [("make -C sub all", "whole")],
            ),
            ("no makefile is let through", {}, [("make test", "unresolved")]),
            ("no such target is let through", {"Makefile": "lint:\n\truff check src\n"}, [("make test", "unresolved")]),
            (
                "a whole recipe command beats an unresolved one",
                {"Makefile": "test:\n\tpytest\n"},
                [("make missing test", "whole")],
            ),
            (
                "a recipe that runs through docker is judged by the command inside",
                {"Makefile": "test:\n\t@docker compose run --rm app npm test\n"},
                [("make test", "whole")],
            ),
        ]
        for label, makefiles, commands in cases:
            with self.subTest(label):
                for path, text in makefiles.items():
                    folder, _, name = path.rpartition("/")
                    self.write_makefile(text, folder=folder, name=name)
                for command, expected in commands:
                    self.assertEqual(expected, self.scope(command), command)
                for path in makefiles:
                    (self.project / path).unlink()

    def test_an_assignment_dropped_by_a_wrapper_lets_make_through_and_a_wrapper_inside_docker_is_peeled(self):
        self.write_makefile("test:\n\tnpm test\n")
        cases = {
            "env TESTS=a make test": "unresolved",
            "TESTS=a make test": "unresolved",
            "docker exec x timeout 60 make test": "whole",
            "docker exec x env TESTS=a make test": "unresolved",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_an_assignment_before_a_docker_call_lets_the_inner_make_through_only_when_the_call_forwards_it(self):
        self.write_makefile("test:\n\tpytest\n")
        cases = {
            "COMPOSE_PROJECT_NAME=x docker compose exec app make test": "whole",
            "FILE=x docker compose exec -e OTHER app make test": "whole",
            "FILE=x docker compose exec -e FILE=y app make test": "unresolved",
            "docker compose exec -e FILE=tests/a.py app make test": "unresolved",
            "FILE=x docker compose exec -e FILE app make test": "unresolved",
            "FILE=x docker compose run --rm --env FILE app make test": "unresolved",
            "FILE=x docker exec --env=FILE app make test": "unresolved",
            "FILE=x docker exec -eFILE app make test": "unresolved",
            "A=1 FILE=x docker compose exec -e FILE app make test": "unresolved",
            "FILE=x docker compose exec -e FILE app pytest": "whole",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_make_that_runs_no_recipe_is_none(self):
        self.write_makefile("test:\n\tpytest\n")
        options = (
            "-n",
            "--dry-run",
            "--just-print",
            "--recon",
            "-q",
            "--question",
            "--help",
            "-h",
            "-t",
            "--touch",
            "-nk",
            "-sn",
        )
        for option in options:
            with self.subTest(option=option):
                self.assertEqual("none", self.scope(f"make {option} test"))
        self.assertEqual("none", self.scope("make -n test FILE=x"))
        self.assertEqual("none", self.scope("docker compose exec app make -n test"))
        self.assertEqual("whole", self.scope("make -s -j4 test"))

    def test_make_that_prints_the_data_base_or_sets_output_sync_still_runs_the_recipe(self):
        self.write_makefile("test:\n\tpytest\n")

        for option in ("-p", "--print-data-base", "-Onone", "-O"):
            with self.subTest(option=option):
                self.assertEqual("whole", self.scope(f"make {option} test"))

    def test_a_recipe_after_an_include_export_define_or_vpath_line_still_belongs_to_its_rule(self):
        lines_before_the_recipe = {
            "include": "include other.mk",
            "dash include": "-include other.mk",
            "sinclude": "sinclude other.mk",
            "export with assignment": "export FOO = 1",
            "export without assignment": "export FOO",
            "unexport": "unexport FOO",
            "vpath": "vpath %.c src",
            "define block": "define HELP\nTHE TEXT\n\tnot a recipe\nA = 1\nendef",
            "nested define block": "define OUTER\ndefine INNER\nx\nendef\ny\nendef",
            "exported define block": "export define HELP\nx\nendef",
        }
        for name, line in lines_before_the_recipe.items():
            with self.subTest(name=name):
                self.write_makefile(f"test:\n{line}\n\tpytest\n")

                self.assertEqual("whole", self.scope("make test"))

    def test_docker_exec_and_run_are_judged_by_the_command_inside(self):
        cases = {
            "docker compose exec -T app pytest": "whole",
            "docker-compose run --rm -e A=1 app pytest": "whole",
            "docker exec -it -w /app web npm test": "whole",
            "docker run --rm --name x -v /a:/b image pytest": "whole",
            "docker run --memory 1g --cpus 2 app pytest": "whole",
            "docker compose exec app pytest tests/test_x.py": "targeted",
            "docker compose exec app ls": "none",
            "docker compose up -d": "none",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(expected, self.scope(command))

    def test_the_refusal_text_shows_the_recipe_command_and_the_make_call_as_written(self):
        self.write_makefile("test:\n\tPYTHONPATH=. pytest\n")

        recipe_reason = self.gate.whole_package_reason("make test", self.project)
        docker_reason = self.gate.whole_package_reason("docker compose exec app make test", self.project)

        self.assertIn("`make test` runs `PYTHONPATH=. pytest` in target `test`", recipe_reason)
        self.assertIn("`docker compose exec app make test` runs `PYTHONPATH=. pytest` in target `test`", docker_reason)

    def test_the_bash_hook_names_the_target_and_recipe_command_it_refuses(self):
        self.write_makefile("test:\n\t@docker compose exec -T app pytest\n")
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        event = {"agent_type": "coder", "cwd": str(self.project), "tool_input": {"command": "make test"}}

        done = subprocess.run(
            [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
            input=json.dumps(event),
            env=environment,
            capture_output=True,
            text=True,
        )

        decision = json.loads(done.stdout)["hookSpecificOutput"]
        self.assertEqual("deny", decision["permissionDecision"])
        reason = decision["permissionDecisionReason"]
        self.assertIn("`make test` runs `docker compose exec -T app pytest` in target `test`", reason)
        self.assertIn("targeted command", reason)

    def test_the_bash_hook_denies_command_text_it_cannot_read(self):
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        event = {
            "agent_type": "coder",
            "cwd": str(self.project),
            "tool_input": {"command": "python3 -m pytest tests/a.py; ls *(.)"},
        }

        done = subprocess.run(
            [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
            input=json.dumps(event),
            env=environment,
            capture_output=True,
            text=True,
        )

        self.assertEqual(0, done.returncode, done.stderr)
        output = json.loads(done.stdout)["hookSpecificOutput"]
        self.assertEqual("deny", output["permissionDecision"])

    def test_the_bash_hook_lets_a_targeted_make_target_through(self):
        self.write_makefile("test:\n\tpytest tests/test_x.py\n")
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        event = {"agent_type": "coder", "cwd": str(self.project), "tool_input": {"command": "make test"}}

        done = subprocess.run(
            [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
            input=json.dumps(event),
            env=environment,
            capture_output=True,
            text=True,
        )

        self.assertEqual("", done.stdout)
        self.assertEqual(0, done.returncode)
        self.assertEqual("", done.stderr)

    def test_a_code_fork_cannot_write_a_repo_file_through_bash(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        event = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "agent_type": "code-fork",
            "cwd": str(self.project),
            "tool_input": {"command": "printf 'app = 1\\n' > src/app.py"},
        }

        done = subprocess.run(
            [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
            input=json.dumps(event),
            env=environment,
            capture_output=True,
            text=True,
        )

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("deny", json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_the_bash_hook_refuses_a_coders_shell_write_into_a_repo_file_and_not_the_main_sessions(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        writes = {
            "cd src && cat >> app.py <<'EOF'\nx = 1\nEOF": "src/app.py",
            "sed -i 's/a/b/' src/app.py && sed -n 1p src/app.py": "src/app.py",
            "cp /tmp/app.py.bak src/app.py": "src/app.py",
            "python3 - <<'EOF'\np = 'src/app.py'\nopen(p, 'w').write('x')\nEOF": "src/app.py",
            "python3 -c \"open('src/app.py', 'w').write('x')\"": "src/app.py",
            "perl -pi -e 's/a/b/' src/app.py": "src/app.py",
            "mv /tmp/app.py src/app.py": "src/app.py",
            "install -m 644 /tmp/app.py src/app.py": "src/app.py",
            "cp -rt src /tmp/x.py": "src/x.py",
            "mv -vt src /tmp/x.py": "src/x.py",
            "cp -tsrc /tmp/x.py": "src/x.py",
            "cp --target=src /tmp/x.py": "src/x.py",
            "python3 - <<'EOF'\nfrom pathlib import Path\np = Path('src/app.py')\np.write_text('x')\nEOF": "src/app.py",
            "python3 -c \"from pathlib import Path; Path('src/app.py').open('w')\"": "src/app.py",
            "f=src/app.py && sed -i 's/a/b/' \"$f\"": "src/app.py",
            (
                "python3 - <<'EOF'\ndef sub(p, a, b):\n    open(p, 'w').write(a + b)\nsub('src/app.py', 'a', 'b')\nEOF"
            ): "src/app.py",
        }
        reads = [
            "S=/tmp/scratch; for n in 1 2; do cp $S/base.db $S/run$n.db; done",
            "sed -n 1p src/app.py",
            "cp src/app.py /tmp/app.py.bak",
            "git mv src/app.py src/main.py",
            "python3 -m pytest src/app.py",
            "npx prettier --write src/app.py",
            "python3 -c \"print(open('src/app.py', 'r').read())\"",
            "sed -i '' 's/a/b/' /tmp/app.py",
            "python3 -c \"p = 'src/app.py'\nfor p in ['/tmp/q']: open(p, 'w')\"",
        ]
        for command, written_path in [*writes.items(), *((command, None) for command in reads)]:
            outcomes = {}
            for agent_type in ("coder", None):
                event = {"agent_type": agent_type, "cwd": str(self.project), "tool_input": {"command": command}}
                done = subprocess.run(
                    [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
                    input=json.dumps(event),
                    env=environment,
                    capture_output=True,
                    text=True,
                )
                outcomes[agent_type] = done.stdout

            with self.subTest(command=command):
                self.assertEqual("", outcomes[None])
                if written_path is None:
                    self.assertEqual("", outcomes["coder"])
                    continue

                decision = json.loads(outcomes["coder"])["hookSpecificOutput"]
                self.assertEqual("deny", decision["permissionDecision"])
                self.assertIn(written_path, decision["permissionDecisionReason"])
                self.assertIn("with Write or Edit", decision["permissionDecisionReason"])

    def test_coder_intra_repo_mv_allowed_and_restricted(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        environment = {**os.environ, "CLAUDE_TOOLKIT_TELEMETRY": "0"}
        (self.project / "src" / "sub").mkdir(parents=True, exist_ok=True)
        (self.project / "src" / "app.py").write_text("app = 1\n")
        (self.project / "src" / "safe.txt").write_text("safe\n")
        (self.project / "src" / "sub" / ".env").write_text("SECRET=1\n")
        (self.project / "tmp_claude").mkdir()
        (self.project / "tmp_claude" / "settings.json").write_text("{}\n")
        (self.project / ".claude").mkdir()
        (self.project / ".env").symlink_to(self.project / "src" / "safe.txt")
        outside = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside, ignore_errors=True)
        outside_file = outside / "payload.py"
        outside_file.write_text("evil = 1\n")
        link_to_outside = self.project / "src" / "escape_link.py"
        link_to_outside.symlink_to(outside_file)

        def run_hook(command, agent_type="coder"):
            event = {"agent_type": agent_type, "cwd": str(self.project), "tool_input": {"command": command}}
            done = subprocess.run(
                [sys.executable, "-B", str(GATE_SCRIPT), "bash-hook"],
                input=json.dumps(event),
                env=environment,
                capture_output=True,
                text=True,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            return done.stdout

        for allowed in (
            "mv src/app.py src/renamed.py",
            "mv -t src/sub src/app.py",
            "mv src/app.py .env.example",
        ):
            with self.subTest(allowed=allowed):
                self.assertEqual("", run_hook(allowed, "coder"))
                self.assertIn("deny", run_hook(allowed, "code-fork"))

        for denied in (
            f"mv {outside_file} src/app.py",
            "mv src/escape_link.py src/renamed.py",
            "mv src/nonexistent.py src/renamed.py",
            'mv "$SRC" src/renamed.py',
            "mv src/*.py src/sub/",
            "mv src/app.py .env",
            "mv src/app.py .env.local",
            "mv src/app.py .mcp.json",
            "mv src/app.py .claude/settings.json",
            "mv src/app.py .claude/settings.local.json",
            "mv src/app.py .git/hooks/pre-commit",
            "mv src/app.py .git/config",
            "mv -T tmp_claude .claude",
            "mv tmp_claude sub/.claude",
            f"env -C {outside} mv payload.py {self.project / 'src' / 'app.py'}",
            "printf 'src/app.py\\n' | xargs -I{} mv {} src/renamed.py",
            'f=src/sub/.env && mv "$f" .',
        ):
            with self.subTest(denied=denied):
                out = run_hook(denied, "coder")
                self.assertTrue(out, f"expected deny for {denied}")
                decision = json.loads(out)["hookSpecificOutput"]
                self.assertEqual("deny", decision["permissionDecision"])


if __name__ == "__main__":
    unittest.main()
