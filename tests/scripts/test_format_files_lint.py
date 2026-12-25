"""Linter selection and pre-commit exclusions for format_files.py."""

import contextlib
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths
from format_files_fixture import FAKE_RUFF, TOP_LEVEL_EXCLUDE_CONFIG

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import format_files
import oxlint_ignore

# Found before any test narrows PATH to its fake bin.
REAL_GIT = shutil.which("git")


HOOKS_PREFIX = "repos:\n  - repo: r\n    hooks:\n"


class PreCommitExcludeTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name) / "repo"
        self.repo.mkdir()
        self.bin = pathlib.Path(scratch.name) / "bin"
        self.bin.mkdir()
        self.calls = pathlib.Path(scratch.name) / "ruff-calls.txt"
        ruff = self.bin / "ruff"
        ruff.write_text(FAKE_RUFF.format(calls=self.calls, version="0.15.12"))
        ruff.chmod(0o755)
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_files(self, *names):
        for name in names:
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text("x = 1\n")

    def test_a_file_the_top_level_exclude_matches_is_neither_formatted_nor_linted(self):
        (self.repo / ".pre-commit-config.yaml").write_text(TOP_LEVEL_EXCLUDE_CONFIG)
        (self.repo / "pyproject.toml").write_text("[tool.ruff.format]\nquote-style = 'single'\n")
        names = ["app/migrations/0001_initial.py", "app/models.py", "src/frontend/src/locales/en/messages.ts"]
        self.write_files(*names)

        changed = format_files.run_formatters(str(self.repo), names, include_python=True, configured_only=True)

        self.assertEqual(changed, ["app/models.py"])
        self.assertEqual((self.repo / "app/migrations/0001_initial.py").read_text(), "x = 1\n")
        self.assertNotIn("migrations", self.calls.read_text())
        sorted_files = format_files.sort_files(
            str(self.repo), names, include_python=True, pre_commit=format_files.read_pre_commit_config(str(self.repo))
        )
        self.assertEqual((sorted_files.web, sorted_files.python), ([], ["app/models.py"]))

    def test_a_file_a_ruff_hooks_own_exclude_matches_is_left_out_of_that_hooks_command(self):
        config = (
            HOOKS_PREFIX + "      - id: ruff\n        exclude: ^gen/\n      - id: ruff-format\n"
            "      - id: mypy\n        exclude: ^app/\n"
        )
        for with_config_file in (False, True):
            with self.subTest(with_config_file=with_config_file):
                self.calls.unlink(missing_ok=True)
                (self.repo / ".pre-commit-config.yaml").write_text(config)
                if with_config_file:
                    (self.repo / "ruff.toml").write_text("")
                self.write_files("gen/x.py", "app/y.py")

                format_files.run_formatters(str(self.repo), ["gen/x.py", "app/y.py"], include_python=True)

                self.assertEqual(
                    self.calls.read_text().splitlines(),
                    ["format --force-exclude gen/x.py app/y.py", "check --fix --force-exclude app/y.py"],
                )

    def test_a_file_only_one_of_two_hooks_of_a_kind_excludes_still_goes_to_the_command(self):
        config = HOOKS_PREFIX + "      - id: ruff\n        exclude: ^gen/\n      - id: ruff-check\n"
        (self.repo / ".pre-commit-config.yaml").write_text(config)
        self.write_files("gen/x.py")

        format_files.run_formatters(str(self.repo), ["gen/x.py"], include_python=True)

        self.assertEqual(self.calls.read_text().splitlines(), ["check --fix --force-exclude gen/x.py"])

    def test_each_exclude_shape_reads_as_its_regex(self):
        shapes = {
            "exclude: ^gen/": "^gen/",
            "exclude: '^gen/'  # generated": "^gen/",
            "exclude: |\n          (?x)^(\n            gen/.* |\n\n            vendor/.*\n          )$": (
                "(?x)^(\n  gen/.* |\n\n  vendor/.*\n)$\n"
            ),
            "exclude: >\n          (?x)^(\n            gen/.* |\n\n            vendor/.*\n          )$\n"
            "          $": "(?x)^(\n  gen/.* |\n\n  vendor/.*\n)$ $\n",
            "exclude: >-  # folded\n          ^gen/": "^gen/",
            "exclude: >\n          ^gen/\n          |^vendor/": "^gen/ |^vendor/\n",
            "exclude: >\n          ^gen/\n\n          |^vendor/\n\n\n          |^dist/": (
                "^gen/\n|^vendor/\n\n|^dist/\n"
            ),
            "exclude: >\n          ^gen/\n            |^vendor/\n          |^dist/": "^gen/\n  |^vendor/\n|^dist/\n",
            "exclude: >\n          ^gen/\n        files: ^x/": "^gen/\n",
        }
        for value, regex in shapes.items():
            with self.subTest(value=value):
                config = HOOKS_PREFIX + f"      - id: ruff\n        {value}\n      - id: ruff-format\n"

                hooks = format_files.parse_ruff_hooks(config)

                self.assertEqual(
                    [(hook.hook_id, hook.exclude) for hook in hooks], [("ruff", regex), ("ruff-format", None)]
                )

    def test_an_exclude_the_parser_cannot_read_excludes_no_file(self):
        for value in ("", "|", ">-", "&anchor ^a/", "[^a/]", "'^a/", "^a(", "|\n          ^a("):
            with self.subTest(value=value):
                config = f"exclude: {value}\n" + HOOKS_PREFIX + f"      - id: ruff\n        exclude: {value}\n"

                parsed = format_files.PreCommitConfig(
                    config, format_files.parse_ruff_hooks(config), format_files.top_level_exclude(config)
                )

                self.assertEqual((parsed.exclude, parsed.ruff_hooks[0].exclude), (None, None))
                self.assertFalse(parsed.excludes("a/x.py"))

    def test_an_exclude_the_parser_cannot_read_is_named_on_stderr_with_its_line(self):
        config = "exclude: [^a/]\n" + HOOKS_PREFIX + "      - id: ruff\n        exclude: ^gen/\n"
        stderr = io.StringIO()

        with contextlib.redirect_stderr(stderr):
            top_level = format_files.top_level_exclude(config)
            hooks = format_files.parse_ruff_hooks(config)

        self.assertEqual((top_level, hooks[0].exclude), (None, "^gen/"))
        self.assertEqual(
            stderr.getvalue(),
            "format_files: .pre-commit-config.yaml:1: exclude value not read "
            "(expected a one-line regex or a | or > block)\n",
        )

    def test_a_hooks_exclude_is_not_the_top_level_exclude(self):
        config = HOOKS_PREFIX + "      - id: ruff\n        exclude: ^gen/\n"

        self.assertIsNone(format_files.top_level_exclude(config))


class WebLintFixTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name) / "repo"
        self.repo.mkdir()
        self.bin = pathlib.Path(scratch.name) / "bin"
        self.bin.mkdir()
        # Only the fake bin: a real oxlint or eslint on the machine's PATH would change the outcome.
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin)})
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.repo / "a.ts").write_text("const a = 1\n")

    def test_oxlint_gets_every_file_when_git_cannot_match_the_ignore_patterns(self):
        (self.repo / ".oxlintrc.json").write_text('{"ignorePatterns": ["a.ts"]}')

        files = format_files.web_lint_files(str(self.repo), "oxlint", ["a.ts", "b.ts"])

        self.assertEqual(files, ["a.ts", "b.ts"])

    def test_oxlint_config_ignore_patterns_fall_back_to_none_for_every_unusable_shape(self):
        config = self.repo / ".oxlintrc.json"
        for text in ("{not json", "[1]", '{"ignorePatterns": "a/"}', '{"ignorePatterns": [3, ""]}', "{}"):
            with self.subTest(text=text):
                config.write_text(text)
                with mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
                    self.assertEqual(oxlint_ignore.config_ignore_patterns(self.repo), [])
                if text == "{not json":
                    self.assertIn(f"oxlint_ignore: {config} does not parse", stderr.getvalue())
                else:
                    self.assertEqual(stderr.getvalue(), "")
        config.write_text('{"ignorePatterns": ["a/", 3, ""]}')
        self.assertEqual(oxlint_ignore.config_ignore_patterns(self.repo), ["a/"])

    def make_repo_a_git_work_tree(self):
        """Puts git on the fake PATH and makes the repo a git work tree, so the oxlint ignore sources are matched."""
        (self.bin / "git").symlink_to(REAL_GIT)
        subprocess.run([REAL_GIT, "init", "--quiet", str(self.repo)], check=True)

    def install_oxlint_that_lints_every_named_file(self):
        """A local oxlint that logs its arguments and fails on any file it is given: a release that lints a named file
        its ignore config leaves out."""
        calls = self.bin.parent / "oxlint-calls.txt"
        local_bin = self.repo / "node_modules" / ".bin"
        local_bin.mkdir(parents=True)
        oxlint = local_bin / "oxlint"
        oxlint.write_text(f'#!/bin/sh\necho "$@" >> {calls}\nexit 1\n')
        oxlint.chmod(0o755)
        return calls

    def test_a_file_under_a_folder_the_eslintignore_names_is_not_given_to_oxlint(self):
        self.make_repo_a_git_work_tree()
        (self.repo / ".oxlintrc.json").write_text("{}")
        (self.repo / ".eslintignore").write_text("# generated code\ngen/\n")
        (self.repo / "gen" / "deep").mkdir(parents=True)
        (self.repo / "gen" / "deep" / "b.ts").write_text("const b = 1\n")
        calls = self.install_oxlint_that_lints_every_named_file()

        format_files.run_formatters(str(self.repo), ["gen/deep/b.ts"], configured_only=True)

        self.assertFalse(calls.exists())

    def test_a_file_the_oxlint_config_ignore_patterns_name_is_not_given_to_oxlint(self):
        self.make_repo_a_git_work_tree()
        (self.repo / ".oxlintrc.json").write_text(
            '{\n  // generated clients\n  "ignorePatterns": ["gen/**", "**/*.gen.ts",],\n}\n'
        )
        (self.repo / "gen").mkdir()
        (self.repo / "gen" / "b.ts").write_text("const b = 1\n")
        (self.repo / "c.gen.ts").write_text("const c = 1\n")
        calls = self.install_oxlint_that_lints_every_named_file()

        format_files.run_formatters(str(self.repo), ["gen/b.ts", "a.ts", "c.gen.ts"], configured_only=True)

        self.assertEqual(calls.read_text(), "--fix a.ts\n")

    def test_a_tracked_file_the_ignore_sources_name_is_not_given_to_oxlint(self):
        self.make_repo_a_git_work_tree()
        (self.repo / ".oxlintrc.json").write_text('{"ignorePatterns": ["a.ts"]}')
        subprocess.run([REAL_GIT, "-C", str(self.repo), "add", "a.ts"], check=True)
        calls = self.install_oxlint_that_lints_every_named_file()

        format_files.run_formatters(str(self.repo), ["a.ts"], configured_only=True)

        self.assertFalse(calls.exists())

    def test_the_fix_pass_gives_oxlint_no_file_its_ignore_sources_name(self):
        self.make_repo_a_git_work_tree()
        (self.repo / ".oxlintrc.json").write_text("{}")
        (self.repo / ".eslintignore").write_text("gen/\n")
        (self.repo / "gen").mkdir()
        (self.repo / "gen" / "b.ts").write_text("const b = 1\n")
        calls = self.install_oxlint_that_lints_every_named_file()

        format_files.run_formatters(str(self.repo), ["gen/b.ts"], configured_only=True)
        self.assertFalse(calls.exists())

        format_files.run_formatters(str(self.repo), ["gen/b.ts", "a.ts"], configured_only=True)
        self.assertEqual(calls.read_text(), "--fix a.ts\n")

    def test_the_fix_pass_runs_an_installed_oxlint_the_repo_does_not_configure(self):
        oxlint_calls = self.bin.parent / "oxlint-local-calls.txt"
        local_bin = self.repo / "node_modules" / ".bin"
        local_bin.mkdir(parents=True)
        oxlint = local_bin / "oxlint"
        oxlint.write_text(f'#!/bin/sh\necho "$@" >> {oxlint_calls}\nexit 1\n')
        oxlint.chmod(0o755)
        (self.repo / "a.ts").write_text("const a = 1\n")

        format_files.run_formatters(str(self.repo), ["a.ts"], configured_only=True)

        self.assertIn("--fix a.ts", oxlint_calls.read_text())

    def test_a_path_installed_oxlint_is_fixed_from_path_without_npx(self):
        (self.repo / ".oxlintrc.json").write_text("{}")
        npx_calls = self.bin.parent / "npx-calls.txt"
        npx = self.bin / "npx"
        npx.write_text(f'#!/bin/sh\necho "$@" >> {npx_calls}\n')
        npx.chmod(0o755)
        oxlint_calls = self.bin.parent / "oxlint-calls.txt"
        oxlint = self.bin / "oxlint"
        oxlint.write_text(f'#!/bin/sh\necho "$@" >> {oxlint_calls}\n')
        oxlint.chmod(0o755)

        format_files.run_formatters(str(self.repo), ["a.ts"], configured_only=True)

        self.assertIn("--fix a.ts", oxlint_calls.read_text())
        self.assertFalse(npx_calls.exists())


class ReadOnlyRuffTest(unittest.TestCase):
    def test_a_read_only_lint_takes_path_ruff_until_an_installed_one_matches_the_pre_commit_rev(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = pathlib.Path(scratch) / "repo"
            fake_bin = pathlib.Path(scratch) / "bin"
            venv_bin = repo / ".venv" / "bin"
            venv_bin.mkdir(parents=True)
            fake_bin.mkdir()
            (repo / ".pre-commit-config.yaml").write_text(TOP_LEVEL_EXCLUDE_CONFIG)
            revisions = format_files.read_pre_commit_config(str(repo)).ruff_revisions()

            host_ruff = fake_bin / "ruff"
            host_ruff.write_text(FAKE_RUFF.format(calls=os.devnull, version="0.17.6"))
            host_ruff.chmod(0o755)
            stderr = io.StringIO()
            with mock.patch.dict(os.environ, {"PATH": str(fake_bin)}), contextlib.redirect_stderr(stderr):
                unmatched = format_files.ruff_binary(str(repo), revisions, fix=False)

            venv_ruff = venv_bin / "ruff"
            venv_ruff.write_text(FAKE_RUFF.format(calls=os.devnull, version="0.15.12"))
            venv_ruff.chmod(0o755)
            with mock.patch.dict(os.environ, {"PATH": str(fake_bin)}):
                matched = format_files.ruff_binary(str(repo), revisions, fix=False)

        self.assertEqual(("ruff", ".venv/bin/ruff"), (unmatched, matched))
        self.assertIn("linting with PATH Ruff", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
