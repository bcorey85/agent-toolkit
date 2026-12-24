#!/usr/bin/env python3
"""Run close preflight and keep the branch's local done commit, independent of review credit."""

import argparse
import json
import pathlib
import urllib.parse

import close_proof
import code_run_folder
import format_files
import gate_env
import git_raw_diff
import local_check
import plan_file_names
import plan_folder_files
import plan_format
import pre_commit_format
import review_credit
import script_utils
import verifier_rows_store
import worktree_snapshot

ACTION_CLOSE = "close"
ACTION_CLEANUP = "cleanup"
ACTION_ADDENDUM = "addendum"
ACTION_DONE = "done"
PREFLIGHT_READY = "ready"
ADR_YES = "yes"
ADR_NO = "no"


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
    name = urllib.parse.quote(branch, safe="")
    return pathlib.Path(common) / "close-state" / f"{name}.json"


def checked_cleanup_state(repo, state, path):
    task = state.get("task_dir")
    if (
        state.keys() != {"reviewed_tree", "task_dir", "adr"}
        or not isinstance(state["reviewed_tree"], str)
        or not isinstance(state["adr"], bool)
        or (task is not None and (not isinstance(task, str) or pathlib.Path(task).parent != repo / "docs/plans"))
    ):
        raise CloseError(f"{path}: invalid pending cleanup; resolve the boundary")
    tree = state["reviewed_tree"]
    if script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{tree}^{{tree}}") != tree:
        raise CloseError(f"{path}: invalid reviewed tree; resolve the boundary")
    return state


def status(repo, path):
    if not path.exists() and not path.is_symlink():
        return {"action": ACTION_CLOSE}
    state = script_utils.read_json_object(path, strict=True)
    if "reviewed_tree" in state:
        checked_cleanup_state(repo, state, path)
        raise CloseError("close cleanup is pending; complete guarded cleanup and run close_state.py done")
    base = state.get("done")
    if (
        state.keys() != {"done"}
        or not isinstance(base, str)
        or script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}") != base
        or not script_utils.is_ancestor(repo, base, "HEAD")
    ):
        raise CloseError(f"{path}: expected a full done commit ID that is an ancestor of HEAD; resolve the boundary")
    if require_git_output(repo, "status", "--porcelain", "--untracked-files=all"):
        raise CloseError("commit or set aside uncommitted changes before selecting an addendum")
    if require_git_output(repo, "rev-parse", "HEAD") == base:
        return {"action": ACTION_DONE, "commit": base}
    return {"action": ACTION_ADDENDUM, "base": base}


def has_ruff_only_fallback(repo):
    config = pre_commit_format.read_pre_commit_config(repo)
    return config.is_ruff_only() and bool(format_files.ruff_binary(repo, config.ruff_revisions(), fix=False))


def close_preflight(repo, args):
    code_run_folder.renew_review_run_id(repo)
    base = require_git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}")
    config = repo / pre_commit_format.PRE_COMMIT_CONFIG
    paths = script_utils.changed_files(repo, base, with_deleted=True)
    if config.is_file() and any((repo / path).is_file() for path in paths):
        env = gate_env.repo_check_env(repo)
        if not pre_commit_format.pre_commit_runner(repo, env) and not has_ruff_only_fallback(repo):
            raise CloseError(f"{config}: pre-commit unavailable in the check environment")
    return {"preflight": PREFLIGHT_READY}


def refuse_unmatched_task(repo):
    git_plans = require_git_output(repo, "rev-parse", "--path-format=absolute", "--git-path", "claude-plans")
    for root in (repo / "docs/plans", repo / "docs/eng-specs", pathlib.Path(git_plans)):
        if root.is_symlink():
            raise CloseError(f"{root}: cannot resolve a deletable task folder through a symlink")
        if root.exists():
            for candidate in root.iterdir():
                if candidate.is_dir() or candidate.is_symlink() or candidate.suffix == ".md":
                    raise CloseError(
                        f"unmatched plan or task candidate at {candidate}; pass the exact --task-dir "
                        "or confirm no associated task with --no-task"
                    )


def existing_task(repo, explicit, no_task):
    if explicit is not None:
        task = repo / explicit
    else:
        resolver = script_utils.toolkit_script("ADR_RESOLVE_SCRIPT", "scripts/tools/resolve-task-dir.sh")
        result = script_utils.run_or_raise(["bash", resolver], CloseError, cwd=repo)
        if result.returncode == 4:
            if not no_task:
                refuse_unmatched_task(repo)
            return None
        if result.returncode != 0:
            raise CloseError(f"cannot resolve a deletable task folder: {result.stdout.strip()} {result.stderr.strip()}")
        if no_task:
            raise CloseError("--no-task requires no resolver match; use the resolved task folder")
        task = repo / str(result.stdout).strip()
    if task.parent != repo / "docs/plans" or task.resolve() != task or not task.is_dir():
        raise CloseError(f"{task}: pass an existing task folder directly under docs/plans")
    return task


def close_sources(repo, args):
    if args.no_task and (args.task_dir is not None or args.plan is not None):
        raise CloseError("--no-task cannot be combined with --task-dir or --plan")
    task = existing_task(repo, args.task_dir, args.no_task)
    plan = repo / args.plan if args.plan else None
    if plan is not None and (task is None or plan.parent != task or not plan.is_file()):
        raise CloseError("pass the existing plan file and its exact task folder")
    if plan is None and task is not None:
        candidate = plan_format.PlanFolder.of(task).plan
        if candidate.is_file():
            plan = candidate
    extra_files = plan_folder_files.extra_files(task) if task else []
    return {"task_dir": str(task) if task else None, "plan": str(plan) if plan else None, "extra_files": extra_files}


def adr_required(repo, plan):
    configured = plan_format.adr_required_in_plan(plan) if plan is not None else None
    return local_check.local_adr_default(repo) if configured is None else configured


def prepare_cleanup(repo, path, args):
    if path.exists():
        raise CloseError("this branch already has a close boundary or pending cleanup; run close_state.py status")
    current = worktree_snapshot.work_tree_tree(repo)
    sources = close_sources(repo, args)
    task = sources["task_dir"]
    if task is not None and args.task_dir is None:
        raise CloseError(f"{task}: cleanup requires the exact --task-dir selected before review")
    plan = pathlib.Path(sources["plan"]) if sources["plan"] else None
    if args.after_tick:
        if not args.plan or plan is None or args.reviewed_adr is None:
            raise CloseError("--after-tick requires --plan and its pre-tick --reviewed-adr decision")
        required = args.reviewed_adr == ADR_YES
        if plan_format.adr_required_in_plan(plan) != required:
            raise CloseError("the ADR decision changed after review; review the current plan before cleanup")
    else:
        required = adr_required(repo, plan)
    state = checked_cleanup_state(repo, {"reviewed_tree": args.reviewed_tree, "task_dir": task, "adr": required}, path)
    if current != args.reviewed_tree:
        if not args.after_tick or plan is None or not current:
            raise CloseError("the work tree changed after review; review the current work before preparing cleanup")
        excluded = f":(exclude,literal){plan.relative_to(repo)}"
        if require_git_output(repo, "diff", "--name-only", args.reviewed_tree, current, "--", ".", excluded):
            raise CloseError("work outside the ticked plan changed after review; review it before cleanup")
    uncovered = close_proof.problem(repo, plan, args.base) or verifier_rows_store.criteria_report_problem(
        repo, task, plan
    )
    if uncovered:
        raise CloseError(uncovered)
    write_state(path, state)
    return {
        "action": ACTION_CLEANUP,
        "adr": ADR_YES if required else ADR_NO,
        "task_dir": task,
        "extra_files": sources["extra_files"],
    }


def write_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.write_json_atomically(path, state)


def is_moved_note(entry, removed_task_blobs):
    """True for an added plain Markdown file under docs/, outside docs/decisions/, whose content is that of a file
    removed with the task folder."""
    in_notes_place = entry.path.startswith("docs/") and not entry.path.startswith(plan_file_names.DECISIONS_DIR)
    is_plain_markdown = entry.new_mode == "100644" and entry.path.endswith(".md")
    return entry.status == "A" and in_notes_place and is_plain_markdown and entry.new_sha in removed_task_blobs


def is_inside_task(path, task_prefix):
    """True for a path below the task folder, never the folder path itself; False when there is no task folder."""
    return bool(task_prefix) and path.startswith(task_prefix)


def unexplained_changes(repo, state, record):
    """The paths that differ from the reviewed tree and that close cleanup does not account for. `record` is the
    repo-relative decision record, or None."""
    output = require_git_output(
        repo, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", state["reviewed_tree"], "HEAD"
    )
    entries = git_raw_diff.raw_entries(output)
    task = state["task_dir"]
    task_prefix = f"{pathlib.Path(task).relative_to(repo).as_posix()}/" if task else None
    outside_task = [entry for entry in entries if not is_inside_task(entry.path, task_prefix)]
    removed_task_blobs = {
        entry.old_sha for entry in entries if is_inside_task(entry.path, task_prefix) and entry.status == "D"
    }
    return [
        entry.path for entry in outside_task if entry.path != record and not is_moved_note(entry, removed_task_blobs)
    ]


def require_cleanup(repo, state, adr):
    task = state["task_dir"]
    if task is not None and (pathlib.Path(task).exists() or pathlib.Path(task).is_symlink()):
        raise CloseError(f"task folder remains: {task}; run guarded close cleanup")
    record = None
    if state["adr"]:
        if not adr:
            raise CloseError("commit the ADR before recording done")
        target = repo / adr
        if target.parent != repo / plan_file_names.DECISIONS_DIR or target.suffix != ".md" or target.is_symlink():
            decisions_folder = plan_file_names.DECISIONS_DIR.rstrip("/")
            raise CloseError(f"the close ADR must be a Markdown file in {decisions_folder}")
        relative = target.relative_to(repo).as_posix()
        if not target.is_file() or not require_git_output(
            repo, "--literal-pathspecs", "ls-tree", "HEAD", "--", relative
        ):
            raise CloseError(f"commit the ADR at {target} before recording done")
        changed_in_cleanup = require_git_output(
            repo, "diff", "--name-only", state["reviewed_tree"], "HEAD", "--", f":(literal){relative}"
        )
        if not changed_in_cleanup and not review_credit.branch_changed_path(repo, relative, state["reviewed_tree"]):
            raise CloseError(f"{target} did not change during close cleanup")
        record = relative
    elif adr:
        raise CloseError("this close has ADR: no")
    unexplained = unexplained_changes(repo, state, record)
    if unexplained:
        raise CloseError(
            "the committed tree differs from the reviewed work outside close cleanup: " + ", ".join(unexplained)
        )


def record_done(repo, path, args):
    if not path.is_file():
        raise CloseError("prepare close cleanup before recording done")
    state = checked_cleanup_state(repo, script_utils.read_json_object(path, strict=True), path)
    head = require_git_output(repo, "rev-parse", "HEAD")
    require_cleanup(repo, state, args.adr)
    if require_git_output(repo, "status", "--porcelain", "--untracked-files=all"):
        raise CloseError("commit reviewed work and close cleanup before recording done")
    if require_git_output(repo, "rev-parse", "HEAD") != head:
        raise CloseError("HEAD moved during close; check the committed cleanup again")
    write_state(path, {"done": head})
    return {"action": ACTION_DONE, "commit": head}


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    verbs = parser.add_subparsers(dest="verb", required=True)
    for verb in ("status", "resolve-task", "preflight", "adr-default", "check-plan", "prepare-cleanup", "done"):
        command = verbs.add_parser(verb)
        command.add_argument("repo")
        if verb == "preflight":
            command.add_argument("--base", required=True)
        elif verb in {"resolve-task", "prepare-cleanup"}:
            command.add_argument("--plan")
            command.add_argument("--task-dir")
            command.add_argument("--no-task", action="store_true", help="confirm no associated task after no match")
            if verb == "prepare-cleanup":
                command.add_argument("--reviewed-tree", required=True)
                command.add_argument("--after-tick", action="store_true")
                command.add_argument("--reviewed-adr", choices=(ADR_YES, ADR_NO))
                command.add_argument("--base", help="the close's base, for a verdict that cites a base run")
        elif verb == "check-plan":
            command.add_argument("--plan", required=True)
        elif verb == "done":
            command.add_argument("--adr")
    return parser.parse_args(argv)


def run(args):
    repo = script_utils.repo_root(args.repo)
    if repo is None:
        raise CloseError(f"not a Git checkout: {args.repo}")
    if args.verb == "adr-default":
        return {"adr": ADR_YES if local_check.local_adr_default(repo) else ADR_NO}
    if args.verb == "check-plan":
        plan = repo / args.plan
        required = plan_format.adr_required_in_plan(plan)
        if required is None:
            raise CloseError(f"{plan}: write a single ADR: yes or ADR: no line before the first section")
        return {"adr": ADR_YES if required else ADR_NO}
    if args.verb == "resolve-task":
        return close_sources(repo, args)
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
    except (
        CloseError,
        OSError,
        ValueError,
        plan_format.PlanFormatError,
        worktree_snapshot.WorkTreeTreeError,
        script_utils.GitCallError,
    ) as error:
        print(json.dumps({"stop": str(error)}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
