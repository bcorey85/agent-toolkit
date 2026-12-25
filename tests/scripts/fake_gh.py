"""A fake `gh` executable, for tests of the scripts that call gh.

The fake is a local script put first on PATH; no test reaches GitHub."""

import json
import os
import pathlib
import shutil
import tempfile
from unittest import mock

import stubs


def patch_path(test, stdout="", stderr="", code=0, sleep=0, body_prefix="", args_file=None):
    """Start a patch that puts a fake `gh` first on PATH: it runs the shell lines in `body_prefix`,
    writes its arguments one per line to `args_file` when given, prints `stdout` and `stderr`, sleeps, and exits `code`.
    Returns the folder that holds the fake `gh`; `test` stops the patch and removes the folder at cleanup."""
    folder = pathlib.Path(tempfile.mkdtemp(prefix="fake-gh-"))
    test.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    record = ""
    if args_file:
        record += f"printf '%s\\n' \"$@\" > '{args_file}'\n"
    body = f"{body_prefix}{record}sleep {sleep}\nprintf '%s' '{stdout}'\nprintf '%s' '{stderr}' >&2\nexit {code}"
    stubs.write_stub(folder / "gh", body)
    patcher = mock.patch.dict(os.environ, {"PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"})
    patcher.start()
    test.addCleanup(patcher.stop)
    return folder


def issue_answer(number, title, body="", labels=(), comments=()):
    """The object `gh issue view <n> --json number,title,body,labels,comments,url` prints. `comments` holds
    (login, createdAt, body) tuples."""
    return {
        "number": number,
        "title": title,
        "body": body,
        "labels": [{"name": name} for name in labels],
        "comments": [
            {"author": {"login": login}, "createdAt": created_at, "body": text} for login, created_at, text in comments
        ],
        "url": f"https://github.com/acme/widgets/issues/{number}",
    }


def patch_path_issues(test):
    """Start a patch that puts a fake `gh` first on PATH that answers `gh issue view <n> ...` with the file
    `issue-<n>.json` in the folder it returns, and fails with exit 1 for a number with no file. `test` stops the patch
    and removes the folder at cleanup."""
    folder = pathlib.Path(tempfile.mkdtemp(prefix="fake-gh-"))
    test.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    body = (
        f"answer='{folder}'/\"issue-$3.json\"\n"
        'if [ -f "$answer" ]; then cat "$answer"; exit 0; fi\n'
        'echo "GraphQL: Could not resolve to an Issue with the number of $3." >&2\n'
        "exit 1"
    )
    stubs.write_stub(folder / "gh", body)
    patcher = mock.patch.dict(os.environ, {"PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"})
    patcher.start()
    test.addCleanup(patcher.stop)
    return folder


def write_issue(folder, answer):
    (pathlib.Path(folder) / f"issue-{answer['number']}.json").write_text(json.dumps(answer))


def patch_path_without_gh(test):
    """Start a patch whose PATH holds only git, so `gh` cannot start; `test` stops it at cleanup."""
    folder = tempfile.mkdtemp(prefix="no-gh-")
    test.addCleanup(shutil.rmtree, folder, ignore_errors=True)
    os.symlink(shutil.which("git"), os.path.join(folder, "git"))
    patcher = mock.patch.dict(os.environ, {"PATH": folder})
    patcher.start()
    test.addCleanup(patcher.stop)
