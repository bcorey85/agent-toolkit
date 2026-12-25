"""Tests for gate_commands.py: the runner of a repo's Python tools and the command of a package's binary."""

import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.CODE_DIR))
import check_discovery
import gate_commands


class LockFileRunnerFallbackTest(unittest.TestCase):
    def new_repo(self, repo_files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        repo = pathlib.Path(folder.name)
        for name, text in repo_files.items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(text)
        return repo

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


class PackageBinaryCommandTest(unittest.TestCase):
    def test_an_npm_package_in_a_subfolder_has_no_binary_command_but_pnpm_and_yarn_do(self):
        # `npm --prefix <dir> exec` runs the binary in the caller's folder, not <dir>.
        self.assertIsNone(gate_commands.package_binary_command("npm", "pkg", "tsc --noEmit"))
        self.assertEqual(
            "pnpm -C pkg exec tsc --noEmit", gate_commands.package_binary_command("pnpm", "pkg", "tsc --noEmit")
        )
        self.assertEqual(
            "yarn --cwd pkg run tsc --noEmit", gate_commands.package_binary_command("yarn", "pkg", "tsc --noEmit")
        )
        self.assertEqual("npm exec -- tsc --noEmit", gate_commands.package_binary_command("npm", "", "tsc --noEmit"))


if __name__ == "__main__":
    unittest.main()
