"""How a repo starts its own tools, read from its files: package manager, package scripts and binaries, JavaScript test
runner and Python runner."""

import pathlib
import shlex
import shutil
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import check_scope
import gate_env
import script_utils

# The lock file that names a package manager, then the program that runs a package script.
PACKAGE_MANAGERS = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("package-lock.json", "npm"))
DEFAULT_PACKAGE_MANAGER = "npm"
TYPECHECK_SCRIPTS = ["typecheck", "type-check", "check-types", "tsc"]
PYTHON_RUNNERS = (
    ("uv.lock", ["uv", "run"]),
    ("poetry.lock", ["poetry", "run"]),
    ("pdm.lock", ["pdm", "run"]),
    ("Pipfile.lock", ["pipenv", "run"]),
)


def nearest_directory_with(repo_dir, rel_path, manifest_name):
    manifest = script_utils.nearest_file_upward((repo_dir / rel_path).parent, manifest_name, repo_dir)
    return manifest.parent if manifest else None


def lock_file_manager(folder):
    """The program the lock file in `folder` names (pnpm-lock.yaml, yarn.lock, package-lock.json), else None."""
    for lock_file, program in PACKAGE_MANAGERS:
        if (folder / lock_file).is_file():
            return program
    return None


def package_manager(folder):
    """The program that runs a package script, by the lock file in the folder, else npm."""
    return lock_file_manager(folder) or DEFAULT_PACKAGE_MANAGER


def nested_package_manager(repo_dir, package_dir):
    """The package manager of the lock file in `package_dir`, else the repo root's."""
    return lock_file_manager(package_dir) or package_manager(repo_dir)


def package_script_command(manager, package_rel, arguments):
    # `<manager> [<folder flag> <dir>] <arguments>`: one simple command, with no `cd` before it.
    if not package_rel:
        return f"{manager} {arguments}"
    folder_flag = check_scope.PACKAGE_FOLDER_FLAGS[manager][0]
    return f"{manager} {folder_flag} {shlex.quote(package_rel)} {arguments}"


def launched_binary(manager, binary_command):
    # The manager's launcher and the binary: `exec -- tool ...`, `exec tool ...` or `run tool ...`.
    launcher = " ".join(check_scope.PACKAGE_BINARY_LAUNCHERS[manager])
    return f"{launcher} {binary_command}"


def package_binary_command(manager, package_rel, binary_command):
    # A dependency's binary: `npm exec -- tool ...`, `pnpm exec tool ...` or `yarn run tool ...`, with the folder flag
    # in a package folder. None for npm in a subfolder: `npm --prefix <dir> exec` runs the binary in the caller's
    # folder, not <dir>.
    if manager == "npm" and package_rel:
        return None
    return package_script_command(manager, package_rel, launched_binary(manager, binary_command))


def package_folder_binary_command(manager, package_rel, binary_command):
    """The step that runs a dependency's binary in the package folder `package_rel`. For npm in a subfolder, where
    `npm --prefix <dir> exec` runs the binary in the caller's folder, the step changes into the folder in a subshell."""
    command = package_binary_command(manager, package_rel, binary_command)
    if command:
        return command
    return f"(cd {shlex.quote(package_rel)} && {manager} {launched_binary(manager, binary_command)})"


def typecheck_script_name(scripts):
    """The name of the package script that type-checks, or None."""
    return next((name for name in TYPECHECK_SCRIPTS if name in scripts), None)


def js_test_runner(dependencies):
    """The test runner a package's dependencies name: `vitest run`, `jest` or None."""
    if "vitest" in dependencies:
        return "vitest run"
    return "jest" if "jest" in dependencies else None


def project_venv_runner(repo_dir):
    # The `-m` runner of the first project virtualenv that holds a python, else None.
    for venv in gate_env.VENV_FOLDERS:
        if (repo_dir / venv / "bin/python").is_file():
            return [f"{venv}/bin/python", "-m"]
    return None


def project_python_runner(repo_dir, env=None):
    # The runner the repo's lock file or virtualenv names, or None when it names none. A lock file's runner counts only
    # when the program is on the PATH gate_env.toolchain_env gives for `env` (default os.environ); otherwise the project
    # virtualenv runs them. With neither, the lock file's runner stays, so the run names the missing program.
    venv_runner = project_venv_runner(repo_dir)
    for lock_file, runner in PYTHON_RUNNERS:
        if not (repo_dir / lock_file).is_file():
            continue
        if venv_runner is None:
            return runner
        check_path = gate_env.toolchain_env(repo_dir, env).get("PATH")
        if shutil.which(runner[0], path=check_path):
            return runner
        return venv_runner
    return venv_runner
