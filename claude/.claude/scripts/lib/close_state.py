#!/usr/bin/env python3
"""Run close preflight and keep the branch's local done commit, independent of review credit."""

import argparse
import json
import pathlib

import gate_env
import local_check
import plan_format
import pre_commit_format
import script_utils
import worktree_snapshot


class CloseError(Exception):
    """A close prerequisite was not met."""


def require_git_output(repo, *args):
    output = script_utils.git_output(repo, *args, timeout=30)
    if output is None:
        raise CloseError(f"git {' '.join(args)} failed in {repo}")
    return output


def branch_state_path(repo):
    branch = script_utils.current_branch(repo)
    if not branch:
        raise CloseError("check out a branch before closing it")
    common = require_git_output(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return script_utils.state_file_path(pathlib.Path(common) / "close-state", branch, ".json")


def status(repo, path):
    state = script_utils.read_json_object(path, strict=True) if path.exists() else {}
    if not state:
        return {"action": "close"}
    if "reviewed_tree" in state:
        raise CloseError("close cleanup is pending; complete guarded cleanup and run close_state.py done")
    base = state.get("done")
    if not isinstance(base, str) or not script_utils.is_ancestor(repo, base, "HEAD"):
        raise CloseError(f"{path}: the done commit is invalid or not an ancestor of HEAD; resolve the boundary")
    if require_git_output(repo, "status", "--porcelain", "--untracked-files=all"):
        raise CloseError("commit or set aside uncommitted changes before selecting an addendum")
    if require_git_output(repo, "rev-parse", "HEAD") == base:
        return {"action": "done", "commit": base}
    return {"action": "addendum", "base": base}


def close_preflight(repo, args):
    base = require_git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    config = repo / pre_commit_format.PRE_COMMIT_CONFIG
    paths = script_utils.changed_files(repo, base, with_deleted=True)
    if config.is_file() and any((repo / path).is_file() for path in paths):
        env = gate_env.repo_check_env(repo, args.plan)
        if not pre_commit_format.pre_commit_runner(repo, env):
            raise CloseError(f"{config}: pre-commit unavailable in the check environment")
    return {"preflight": "ready"}


def existing_task(repo, explicit):
    resolver = script_utils.toolkit_script("ADR_RESOLVE_SCRIPT", "scripts/tools/resolve-task-dir.sh")
    command = ["bash", resolver]
    if explicit:
        command.append(explicit)
    result = script_utils.run_or_raise(command, CloseError, cwd=repo)
    if result.returncode == 4 and not explicit:
        home = script_utils.run_or_raise(["bash", resolver, "--branch-home"], CloseError, cwd=repo, check=True)
        path = pathlib.Path(str(home.stdout).strip())
        return path if path.exists() or path.is_symlink() else None
    if result.returncode != 0:
        raise CloseError(f"cannot resolve a deletable task folder: {result.stdout.strip()} {result.stderr.strip()}")
    return repo / str(result.stdout).strip()


def adr_required(repo, plan):
    configured = plan_format.adr_required_in_plan(plan) if plan is not None else None
    return local_check.local_adr_default(repo) if configured is None else configured


def prepare_cleanup(repo, path, args):
    if path.exists():
        raise CloseError("this branch already has a close boundary or pending cleanup; run close_state.py status")
    task = existing_task(repo, args.task_dir)
    if task is not None and task.parent != repo / "docs/plans":
        raise CloseError(f"{task}: a deletable close task must be a single folder under docs/plans")
    plan = repo / args.plan if args.plan else None
    if plan is not None and (task is None or plan.parent != task):
        raise CloseError("pass the plan file and its exact task folder")
    if plan is None and task is not None:
        candidate = plan_format.PlanFolder.of(task).plan
        if candidate.is_file():
            plan = candidate
    reviewed = worktree_snapshot.work_tree_tree(repo)
    required = adr_required(repo, plan)
    if not reviewed:
        raise CloseError("cannot identify the reviewed tree")
    write_state(path, {"reviewed_tree": reviewed, "task_dir": str(task) if task else None, "adr": required})
    return {"action": "cleanup", "adr": "yes" if required else "no", "task_dir": str(task) if task else None}


def write_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.write_json_atomically(path, state)


def require_cleanup(repo, state, adr):
    task = state["task_dir"]
    if task is not None and (pathlib.Path(task).exists() or pathlib.Path(task).is_symlink()):
        raise CloseError(f"task folder remains: {task}; run guarded close cleanup")
    if remaining := existing_task(repo, None):
        raise CloseError(f"task folder remains: {remaining}; resolve it explicitly")
    allowed = [f":(exclude,literal){pathlib.Path(task).relative_to(repo)}"] if task else []
    if state["adr"]:
        if not adr:
            raise CloseError("commit the ADR before recording done")
        target = repo / adr
        if target.parent != repo / "docs/decisions" or target.suffix != ".md" or target.is_symlink():
            raise CloseError("the close ADR must be a Markdown file in docs/decisions")
        relative = target.relative_to(repo).as_posix()
        if not target.is_file() or not require_git_output(
            repo, "--literal-pathspecs", "ls-tree", "HEAD", "--", relative
        ):
            raise CloseError(f"commit the ADR at {target} before recording done")
        if not require_git_output(
            repo, "diff", "--name-only", state["reviewed_tree"], "HEAD", "--", f":(literal){relative}"
        ):
            raise CloseError(f"{target} did not change during close cleanup")
        allowed.append(f":(exclude,literal){relative}")
    elif adr:
        raise CloseError("this close has ADR: no")
    if require_git_output(repo, "diff", "--name-only", state["reviewed_tree"], "HEAD", "--", ".", *allowed):
        raise CloseError("the committed tree differs from the reviewed work outside close cleanup")


def record_done(repo, path, args):
    if not path.is_file():
        raise CloseError("prepare close cleanup before recording done")
    state = script_utils.read_json_object(path, strict=True)
    if not state.get("reviewed_tree") or not isinstance(state.get("adr"), bool) or "task_dir" not in state:
        raise CloseError("no prepared close cleanup for this branch")
    head = require_git_output(repo, "rev-parse", "HEAD")
    require_cleanup(repo, state, args.adr)
    if require_git_output(repo, "status", "--porcelain", "--untracked-files=all"):
        raise CloseError("commit reviewed work and close cleanup before recording done")
    if require_git_output(repo, "rev-parse", "HEAD") != head:
        raise CloseError("HEAD moved during close; check the committed cleanup again")
    write_state(path, {"done": head})
    return {"action": "done", "commit": head}


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    verbs = parser.add_subparsers(dest="verb", required=True)
    for verb in ("status", "preflight", "adr-default", "prepare-cleanup", "done"):
        command = verbs.add_parser(verb)
        command.add_argument("repo")
        if verb == "preflight":
            command.add_argument("--base", required=True)
            command.add_argument("--plan")
        elif verb == "prepare-cleanup":
            command.add_argument("--plan")
            command.add_argument("--task-dir")
        elif verb == "done":
            command.add_argument("--adr")
    return parser.parse_args(argv)


def run(args):
    repo = script_utils.repo_root(args.repo)
    if repo is None:
        raise CloseError(f"not a Git checkout: {args.repo}")
    if args.verb == "adr-default":
        return {"adr": "yes" if local_check.local_adr_default(repo) else "no"}
    if args.verb == "preflight":
        return close_preflight(repo, args)
    path = branch_state_path(repo)
    if args.verb == "status":
        return status(repo, path)
    if args.verb == "prepare-cleanup":
        return prepare_cleanup(repo, path, args)
    return record_done(repo, path, args)


def main(argv=None):
    try:
        result = run(arguments(argv))
    except (CloseError, OSError, ValueError, plan_format.PlanFormatError, worktree_snapshot.WorkTreeTreeError) as error:
        print(json.dumps({"stop": str(error)}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
