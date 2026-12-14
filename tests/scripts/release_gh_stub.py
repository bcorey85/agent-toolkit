"""Run the toolkit-release workflow's inline script against a stub `gh` that serves a real git repo.

`workflow_script` extracts the script text from the workflow, `ReleaseGhStub` runs it with the stub first on PATH
and logs every write the script would make. `python3 tests/scripts/release_gh_stub.py --repo . --master <rev>` is
a dry run over a repo's real notes."""

import argparse
import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import textwrap
from typing import NamedTuple

from gh_stub import GIT_ENV

REPO = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "toolkit-release.yml"
STEP_NAME = "Release the master tip as the next semver tag"
NOTES_PATH = "docs/changes/notes"
NOT_FOUND = 404
UNEXPECTED_CALL = 64


class WorkflowScriptError(Exception):
    """The release step cannot be extracted as the script the runner executes."""


def workflow_script(path=WORKFLOW):
    """The dedented `run:` text of the release step."""
    lines = pathlib.Path(path).read_text().splitlines()
    step_index = next((i for i, line in enumerate(lines) if line.strip() == f"- name: {STEP_NAME}"), None)
    if step_index is None:
        raise WorkflowScriptError(f"step {STEP_NAME!r} not found in {path}")
    run_index = next((i for i in range(step_index + 1, len(lines)) if lines[i].strip() == "run: |"), None)
    if run_index is None:
        raise WorkflowScriptError(f"step {STEP_NAME!r} has no run block in {path}")
    run_indent = len(lines[run_index]) - len(lines[run_index].lstrip())
    block = []
    for line in lines[run_index + 1 :]:
        indent = len(line) - len(line.lstrip())
        if line.strip() and indent <= run_indent:
            break
        block.append(line)
    script = textwrap.dedent("\n".join(block)) + "\n"
    if "${{" in script:
        raise WorkflowScriptError("the run block holds a ${{ expression, so the runner would execute other text")
    return script


class ScriptRun(NamedTuple):
    returncode: int
    stdout: str
    stderr: str
    writes: list

    @property
    def output(self):
        return self.stdout + self.stderr


def git_output(repo, *arguments):
    environment = {**os.environ, **GIT_ENV}
    result = subprocess.run(["git", "-C", str(repo), *arguments], env=environment, capture_output=True, check=True)
    return result.stdout


def tags_from_repo(repo):
    """Every `v*` tag of the repo as a stub tag entry, with no Release."""
    names = git_output(repo, "tag", "--list", "v*").decode().split()
    tags = {}
    for name in names:
        rev = git_output(repo, "rev-parse", f"{name}^{{commit}}").decode().strip()
        tags[name] = {"rev": rev, "release": False}
    return tags


class ReleaseGhStub:
    """A folder holding the stub `gh`, its state and its write log."""

    def __init__(self, folder, repo, master, passing=1, tags=None):
        self.folder = pathlib.Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.bin = self.folder / "bin"
        self.bin.mkdir(exist_ok=True)
        master_rev = git_output(repo, "rev-parse", f"{master}^{{commit}}").decode().strip()
        state = {
            "repo": str(repo),
            "master": master_rev,
            "passing": passing,
            "tags": tags if tags is not None else {},
        }
        (self.folder / "state.json").write_text(json.dumps(state))
        self.write_wrapper()

    def write_wrapper(self):
        source = (
            f"#!{sys.executable}\n"
            "import pathlib, sys\n"
            f"sys.path.insert(0, {str(pathlib.Path(__file__).resolve().parent)!r})\n"
            "import release_gh_stub\n"
            f"sys.exit(release_gh_stub.stub_main(sys.argv[1:], pathlib.Path({str(self.folder)!r})))\n"
        )
        stub = self.bin / "gh"
        stub.write_text(source)
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)

    def writes(self):
        log = self.folder / "writes.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    def run(self, bump):
        environment = {
            **os.environ,
            **GIT_ENV,
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_REPOSITORY": "o/r",
            "GH_TOKEN": "token",
            "BUMP": bump,
        }
        script = workflow_script()
        result = subprocess.run(["bash", "-c", script], env=environment, capture_output=True, text=True)
        return ScriptRun(result.returncode, result.stdout, result.stderr, self.writes())


class StubFailureError(Exception):
    def __init__(self, message, code):
        super().__init__(message)
        self.message = message
        self.code = code


def log_write(folder, entry):
    with (folder / "writes.jsonl").open("a") as log:
        log.write(json.dumps(entry) + "\n")


def resolve_rev(state, rev):
    tag = state["tags"].get(rev)
    return tag["rev"] if tag is not None else rev


def notes_tree(state, route):
    rev_and_path = route.removeprefix("git/trees/")
    rev, _, path = rev_and_path.partition(":")
    resolved = resolve_rev(state, rev)
    environment = {**os.environ, **GIT_ENV}
    result = subprocess.run(
        ["git", "-C", state["repo"], "ls-tree", f"{resolved}:{path}"],
        env=environment,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise StubFailureError(f"gh: Not Found (HTTP {NOT_FOUND}): {rev_and_path}\n", 1)
    entries = []
    for line in result.stdout.splitlines():
        description, _, entry_path = line.partition("\t")
        _mode, kind, sha = description.split()
        entries.append({"path": entry_path, "type": kind, "sha": sha})
    return {"truncated": False, "tree": entries}


def field_values(arguments):
    fields = {}
    for index, argument in enumerate(arguments):
        if argument == "-f":
            key, _, value = arguments[index + 1].partition("=")
            fields[key] = value
    return fields


def post_ref(folder, state, arguments):
    fields = field_values(arguments)
    tag_name = fields["ref"].removeprefix("refs/tags/")
    if tag_name in state["tags"]:
        raise StubFailureError("gh: Reference already exists (HTTP 422)\n", 1)
    log_write(folder, {"kind": "post_ref", "ref": fields["ref"], "sha": fields["sha"]})
    return {"ref": fields["ref"]}


def api_payload(folder, state, route, arguments):
    is_post = "--method" in arguments and arguments[arguments.index("--method") + 1] == "POST"
    if is_post and route == "git/refs":
        return post_ref(folder, state, arguments)
    if route == "git/ref/heads/master":
        return {"object": {"sha": state["master"]}}
    if route.startswith("actions/workflows/script-tests.yml/runs"):
        return {"total_count": state["passing"]}
    if route == "git/matching-refs/tags/v":
        return [{"ref": f"refs/tags/{name}", "object": {"sha": tag["rev"]}} for name, tag in state["tags"].items()]
    if route.startswith("git/trees/"):
        return notes_tree(state, route)
    raise StubFailureError(f"gh stub: unexpected api call {route}\n", UNEXPECTED_CALL)


def api_call(folder, state, arguments):
    endpoint = next(argument for argument in arguments if argument.startswith("repos/"))
    route = endpoint.split("/", 3)[3]
    if route.startswith("git/blobs/"):
        sha = route.removeprefix("git/blobs/")
        environment = {**os.environ, **GIT_ENV}
        blob = subprocess.run(
            ["git", "-C", state["repo"], "cat-file", "blob", sha], env=environment, capture_output=True
        )
        if blob.returncode != 0:
            raise StubFailureError(f"gh: Not Found (HTTP {NOT_FOUND}): blob {sha}\n", 1)
        sys.stdout.flush()
        sys.stdout.buffer.write(blob.stdout)
        return 0
    payload = json.dumps(api_payload(folder, state, route, arguments))
    if "--jq" not in arguments:
        sys.stdout.write(payload + "\n")
        return 0
    jq_filter = arguments[arguments.index("--jq") + 1]
    filtered = subprocess.run(["jq", "-r", jq_filter], input=payload, capture_output=True, text=True)
    sys.stdout.write(filtered.stdout)
    sys.stderr.write(filtered.stderr)
    return filtered.returncode


def release_view(state, arguments):
    tag = state["tags"].get(arguments[2])
    if tag is not None and tag["release"]:
        return 0
    sys.stderr.write("release not found\n")
    return 1


def release_create(folder, arguments):
    body = ""
    if "-F" in arguments:
        body = pathlib.Path(arguments[arguments.index("-F") + 1]).read_text()
    log_write(folder, {"kind": "release_create", "tag": arguments[2], "args": arguments, "body": body})
    return 0


def stub_main(arguments, folder):
    state = json.loads((folder / "state.json").read_text())
    with (folder / "calls.log").open("a") as calls:
        calls.write(" ".join(arguments) + "\n")
    try:
        if arguments[:1] == ["api"]:
            return api_call(folder, state, arguments)
        if arguments[:2] == ["release", "view"]:
            return release_view(state, arguments)
        if arguments[:2] == ["release", "create"]:
            return release_create(folder, arguments)
        raise StubFailureError("gh stub: unexpected call " + " ".join(arguments) + "\n", UNEXPECTED_CALL)
    except StubFailureError as failure:
        sys.stderr.write(failure.message)
        return failure.code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--master", required=True)
    parser.add_argument("--bump", default="auto")
    options = parser.parse_args()
    repo = pathlib.Path(options.repo).resolve()
    with tempfile.TemporaryDirectory() as folder:
        stub = ReleaseGhStub(folder, repo, options.master, tags=tags_from_repo(repo))
        result = stub.run(options.bump)
    print("--- stdout ---")
    print(result.stdout)
    print("--- stderr ---")
    print(result.stderr)
    print(f"--- exit code {result.returncode} ---")
    for write in result.writes:
        print(f"would write: {json.dumps(write, indent=2)}")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
