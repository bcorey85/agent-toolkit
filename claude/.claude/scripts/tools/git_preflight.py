#!/usr/bin/env python3
"""Read-only pre-flight check before handing the user a git apply, commit, or push command.

Verifies every common hand-off failure mode without mutating the working tree:
  --patch <file>     run `git apply --check <file>`
  --commit           run the repo's active pre-commit hook checks (or dry-run dotfiles change-file-check / rule-anchors)
  --push             fetch origin/<branch> and run `git merge-tree --write-tree` to catch rebase/merge conflicts
  --no-direct-trunk  refuse when HEAD is directly on master or main

Exit 0 when every requested check passes; exit 1 with actionable failure lines otherwise.
"""

import argparse
import os
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
from script_utils import GitCallError, current_branch, head_commit_or_unborn, run_git

TRUNK_BRANCHES = frozenset({"main", "master"})


def check_patch(repo, patch_path):
    if not os.path.isfile(patch_path):
        return [f"patch: file not found: {patch_path}"]
    done = run_git(repo, "apply", "--check", patch_path)
    if done.returncode != 0:
        detail = done.stderr or done.stdout
        return [_git_failure("patch", "apply --check", detail)]
    return []


def _git_failure(check, command, detail):
    return f"{check}: git {command} failed: {detail.strip()}"


def _branch_read_failure(check):
    return _git_failure(check, "branch --show-current", "no branch was read")


def check_no_direct_trunk(repo):
    branch = current_branch(repo)
    if branch is None:
        return [_branch_read_failure("trunk")]
    if branch in TRUNK_BRANCHES:
        return [f"trunk: HEAD is directly on '{branch}'; use a branch or worktree instead"]
    return []


def _tracked_diff_problems(repo, detail):
    """The problems of a failed `git diff HEAD`: none in a repo with no commit yet, which has no HEAD to diff."""
    try:
        if head_commit_or_unborn(repo) is None:
            return []
    except GitCallError as error:
        detail = f"{detail.strip()}; {error}"
    return [_git_failure("commit-hook", "diff HEAD", detail)]


def _change_payload(repo):
    """(payload, problems): the name-status input of change-file-check, and one line for each git call that failed."""
    # Include tracked changes plus untracked files (as `A\0<path>\0`) so new change notes count before `git add`.
    problems = []
    payload = b""
    diff = subprocess.run(
        ["git", "-C", str(repo), "diff", "HEAD", "--name-status", "-z", "--no-renames"],
        capture_output=True,
        check=False,
    )
    if diff.returncode != 0:
        detail = diff.stderr.decode(errors="replace")
        problems += _tracked_diff_problems(repo, detail)
    else:
        payload = diff.stdout

    untracked = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard", "-z"],
        capture_output=True,
        check=False,
    )
    if untracked.returncode != 0:
        detail = untracked.stderr.decode(errors="replace")
        problems.append(_git_failure("commit-hook", "ls-files", detail))
    else:
        for item in untracked.stdout.split(b"\0"):
            if item:
                payload += b"A\0" + item + b"\0"
    return payload, problems


def check_commit_hooks(repo):
    # A repo with neither hook below runs no other git call, so a folder that is no repo would pass.
    probed = run_git(repo, "rev-parse", "--git-dir")
    if probed.returncode != 0:
        return [_git_failure("commit-hook", "rev-parse --git-dir", probed.stderr)]

    problems = []
    repo_path = pathlib.Path(repo)
    change_check = repo_path / ".githooks" / "change-file-check"
    if change_check.is_file() and os.access(change_check, os.X_OK):
        payload, failures = _change_payload(repo)
        problems += failures
        if payload:
            checked = subprocess.run(
                [str(change_check)],
                input=payload,
                capture_output=True,
                cwd=str(repo),
                check=False,
            )
            if checked.returncode != 0:
                detail = (checked.stderr.decode(errors="replace") or checked.stdout.decode(errors="replace")).strip()
                problems.append(f"commit-hook: {detail}")

    rule_anchors = repo_path / "claude" / ".claude" / "scripts" / "tools" / "rule-anchors.sh"
    if rule_anchors.is_file() and (repo_path / "docs" / "rule-anchors.md").is_file():
        checked = subprocess.run(
            ["bash", str(rule_anchors), "check"],
            capture_output=True,
            text=True,
            cwd=str(repo),
            check=False,
        )
        if checked.returncode != 0:
            lines = (checked.stdout or checked.stderr).strip().splitlines()
            detail = lines if len(lines) <= 6 else lines[:5] + lines[-1:]
            problems.append("commit-hook: rule-anchors.sh check failed:\n  " + "\n  ".join(detail))
    return problems


def _remote_has_trunk(repo, remote):
    listed = run_git(repo, "ls-remote", "--symref", remote, "HEAD", "refs/heads/main", "refs/heads/master")
    if listed.returncode != 0:
        return None, _git_failure("push", f"ls-remote {remote}", listed.stderr)
    # A symref-only line (`ref: ...`) carries no commit, so it counts as no trunk.
    for line in listed.stdout.splitlines():
        if "\t" in line and not line.startswith("ref: "):
            return True, None
    return False, None


def _missing_remote_ref_problem(repo, remote, branch):
    if branch.lower() in TRUNK_BRANCHES:
        return []
    has_trunk, error = _remote_has_trunk(repo, remote)
    if error:
        return [error]
    if not has_trunk:
        return [
            f"push: remote '{remote}' has no trunk branch; push 'main' or 'master' first "
            f"so '{branch}' does not become the default branch"
        ]
    return []


def check_push_conflicts(repo, remote="origin", remote_branch=None, *, no_fetch=False):
    branch = remote_branch
    if not branch:
        branch = current_branch(repo)
        if branch is None:
            return [_branch_read_failure("push")]
    if not branch:
        return ["push: detached HEAD; specify --branch"]

    if not no_fetch:
        fetched = run_git(repo, "fetch", remote, branch)
        if fetched.returncode != 0:
            # First push of a brand-new branch: remote ref does not exist yet -> verify remote has a trunk.
            if "couldn't find remote ref" in fetched.stderr:
                return _missing_remote_ref_problem(repo, remote, branch)
            return [_git_failure("push", f"fetch {remote} {branch}", fetched.stderr)]

    upstream = f"{remote}/{branch}"
    verified = run_git(repo, "rev-parse", "-q", "--verify", upstream)
    # Exit 1 is git's answer for a ref that does not exist.
    if verified.returncode == 1:
        return []
    if verified.returncode != 0:
        return [_git_failure("push", f"rev-parse {upstream}", verified.stderr)]
    return _merge_conflicts(repo, upstream)


def _merge_conflicts(repo, upstream):
    merged = run_git(repo, "merge-tree", "--write-tree", "--name-only", "HEAD", upstream)
    if merged.returncode == 0:
        return []
    if merged.returncode == 1:
        lines = [line.strip() for line in merged.stdout.splitlines() if line.strip()]
        # Line 0 is the tree OID; subsequent non-empty lines before blank/CONFLICT messages are conflicted paths.
        conflicts = [
            line for line in lines[1:] if not line.startswith("CONFLICT ") and not line.startswith("Auto-merging ")
        ]
        conflict_list = ", ".join(conflicts) if conflicts else "unknown files"
        return [f"push: merge/rebase against {upstream} would conflict in: {conflict_list}"]
    return [_git_failure("push", "merge-tree", merged.stderr)]


def _requested_problems(repo, args):
    # Every check starts git inside the repo folder, which raises when there is none.
    if not repo.is_dir():
        return [f"repo: not a directory: {repo}"]

    problems = []
    if args.patch is not None:
        problems += check_patch(repo, args.patch)
    if args.no_direct_trunk:
        problems += check_no_direct_trunk(repo)
    if args.commit:
        problems += check_commit_hooks(repo)
    if args.push:
        problems += check_push_conflicts(repo, remote_branch=args.branch, no_fetch=args.no_fetch)
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only pre-flight checks before user-facing git commands.")
    parser.add_argument("--repo", default=".", help="Repository path (default: cwd)")
    parser.add_argument("--patch", default=None, help="Verify a patch file with git apply --check")
    parser.add_argument("--commit", action="store_true", help="Verify pre-commit hook requirements")
    parser.add_argument("--push", action="store_true", help="Dry-run fetch + merge-tree for conflicts")
    parser.add_argument("--branch", default=None, help="Remote branch name for --push (default: current branch)")
    parser.add_argument("--no-fetch", action="store_true", help="Skip git fetch in --push (for offline/unit tests)")
    parser.add_argument("--no-direct-trunk", action="store_true", help="Fail if HEAD is on main or master")
    args = parser.parse_args(argv)

    repo = pathlib.Path(args.repo).resolve()
    problems = _requested_problems(repo, args)
    if problems:
        for problem in problems:
            print(f"PREFLIGHT FAIL: {problem}", file=sys.stderr)
        return 1
    print("PREFLIGHT OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
