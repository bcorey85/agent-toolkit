#!/usr/bin/env python3
"""Headless review loop over review_core.py for Claude Code, Antigravity and Pi; harness_call.py makes each call.

This shell holds zero loop state of its own; review_core.py owns all state transitions, guards, and round budgets.
"""

import argparse
import concurrent.futures
import json
import os
import pathlib
import shlex
import subprocess
import sys
import tempfile
from typing import NamedTuple, TypeGuard

sys.path[:0] = [
    str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib", "../code", "../tools")
]
import code_wait
import coder_report
import format_files
import full_check_receipt
import harness_call
import loop_credit
import merge_free_base
import notes_paths
import plan_edit
import plan_format
import review_core
import review_credit
import review_loop_plan
import review_row_vocab
import script_utils
import session_registry
import stray_guard
import verifier_rows
import worktree_snapshot
from harness_call import invoke_harness


class LaunchError(ValueError):
    """A launch flag (--base, --plan) that cannot be resolved against the repo."""


HERE = os.path.dirname(os.path.abspath(__file__))
FULL_CHECK = os.path.join(HERE, "full_check.py")
FULL_CHECK_LOG_NAME = "review-full-check.log"
DEFAULT_AGENTS_DIR = str(pathlib.Path(__file__).resolve().parents[2] / "agents")
CREDITED_REASONS = loop_credit.CREDITED_REASONS
CREDIT_RECORDED = loop_credit.CREDIT_RECORDED

RULINGS_SCHEMA = {
    "type": "object",
    "required": ["rulings"],
    "additionalProperties": False,
    "properties": {
        "rulings": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "ruling", "reason"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "minLength": 1},
                    "ruling": {"type": "string", "enum": [*review_core.VALID_RULINGS, "user"]},
                    "reason": {"type": "string", "minLength": 1},
                },
            },
        }
    },
}


def run_core(repo, state_path, operation, **inputs):
    """Format before recording reviewer replies, verifying fixes or running a resumed final check."""
    format_review_files(repo, state_path)
    return operation(state_path, **inputs)


def skipped_fixes(report, fixes):
    """Finding id -> the coder's reason, for each finding its report marks SKIPPED and is not covered by another."""
    skips = coder_report.skipped_findings(report, len(fixes))
    return {fixes[number - 1]["id"]: line for number, line in skips.items()}


def format_review_files(repo, state_path):
    """Run the repo's configured formatters on the files changed since the review base, so the check sees the tree
    already formatted, as the old loop did before each check."""
    state = review_core.load_state(state_path)
    paths = script_utils.changed_files(repo, state["base_commit"])
    format_files.run_formatters(
        repo, paths, include_python=True, configured_only=True, check_command=state.get("check_cmd") or ""
    )


def exit_if_checkout_held(repo):
    """Stops the run, touching nothing, when another live session holds the checkout: its edits would join the
    scope, and a fix pass or a put-back would revert them."""
    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    holder_refusal = session_registry.checkout_holder_refusal(repo, session_id, "review_driver")
    if holder_refusal is not None:
        sys.exit(holder_refusal)


def run_fix_step(harness, repo, action, opts, tmpdir, state_path):
    """One fix pass: on the round's fix findings, or on a fix_checks action on the failing check's output."""
    agents_dir = opts.get("agents_dir")
    fixes = action.get("fixes", [])
    check = action.get("check") or {}
    finding_texts = [review_loop_plan.finding_text(finding) for finding in fixes] or [
        f"The check command fails. Fix the cause. Its whole output, with the failing files, is in "
        f"{check.get('log')}.\nThe end of its output:\n{check.get('tail')}"
    ]
    list_dir = os.path.join(tmpdir, f"{action['action']}-round-{action['round']}")
    os.makedirs(list_dir, exist_ok=True)
    try:
        prompt = review_loop_plan.fix_prompt(repo, finding_texts, action, list_dir, agents_dir=agents_dir)
    except (OSError, plan_format.PlanFormatError) as error:
        sys.exit(f"review_driver: {error}")
    exit_if_checkout_held(repo)
    report = invoke_harness(
        harness,
        repo,
        prompt,
        model=model_for_role("coder", opts),
        effort=opts.get("effort"),
        tools=harness_call.load_role_tools(agents_dir, "coder"),
        skip_permissions=opts.get("skip_permissions", False),
        system_append=harness_call.preloaded_skills(agents_dir, "coder"),
    )
    exit_if_checkout_held(repo)
    report_text = report if isinstance(report, str) else json.dumps(report)
    _, ver = run_core(repo, state_path, review_core.verify, skipped=skipped_fixes(report_text, fixes))
    return ver["next"]


def model_for_role(role, opts):
    if opts.get("model"):
        return opts["model"]
    if role == "coder" and opts.get("fix_model"):
        return opts["fix_model"]
    if role != "coder" and opts.get("review_model"):
        return opts["review_model"]
    role_text = harness_call.read_role_file(opts.get("agents_dir"), role)
    return script_utils.frontmatter_value(role_text, "model")


def reviewer_findings(harness, repo, role, action, schema_json, opts):
    """Retry once if finding-payload validation raises ValueError."""
    prompt = review_loop_plan.role_review_prompt(role, action, repo, agents_dir=opts.get("agents_dir"))
    agent = review_loop_plan.base_role(role)
    for _attempt in range(2):
        reply = invoke_harness(
            harness,
            repo,
            prompt,
            schema_json=schema_json,
            model=model_for_role(agent, opts),
            effort=opts["effort"],
            tools=harness_call.load_role_tools(opts.get("agents_dir"), agent),
            skip_permissions=opts["skip_permissions"],
            read_only=True,
            system_append=harness_call.preloaded_skills(opts.get("agents_dir"), agent),
        )
        try:
            return review_core.validate_finding_payload(reply, reviewer=role)
        except ValueError as error:
            if isinstance(reply, dict) and isinstance(reply.get("findings"), list):
                prompt += (
                    f"\n\nRejected findings: {json.dumps(reply['findings'])}\n"
                    f"Correct the previous findings response: {error}. "
                    "Keep valid findings and return the complete findings list."
                )
    raise RuntimeError(f"{role} returned two invalid replies; round {action['round']} not recorded")


def run_review_step(harness, repo, action, schema_json, opts, tmpdir, state_path):
    roles = action["reviewers"]
    if harness == "pi":
        patch = pathlib.Path(tmpdir) / f"round-{action['round']}.diff"
        with patch.open("wb") as output:
            subprocess.run(
                ["git", "diff", "--no-ext-diff", "--no-textconv", action["base_commit"], "--"],
                cwd=repo,
                check=True,
                stdout=output,
            )
        action = {**action, "tracked_diff": str(patch.resolve())}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(len(roles), 1)) as pool:
        futures = [pool.submit(reviewer_findings, harness, repo, role, action, schema_json, opts) for role in roles]
        results = [future.result() for future in futures]
    combined = [finding for findings in results for finding in findings]
    _, rec = run_core(repo, state_path, review_core.record_findings, incoming=combined, reviewers=roles)
    return rec["next"]


def valid_rulings(reply) -> TypeGuard[dict[str, list[dict[str, str]]]]:
    if not isinstance(reply, dict) or reply.keys() != RULINGS_SCHEMA["properties"].keys():
        return False
    if not isinstance(reply["rulings"], list):
        return False
    fields = RULINGS_SCHEMA["properties"]["rulings"]["items"]["properties"]
    for ruling in reply["rulings"]:
        if not isinstance(ruling, dict) or ruling.keys() != fields.keys():
            return False
        if not all(isinstance(value, str) and value for value in ruling.values()):
            return False
        if ruling["ruling"] not in fields["ruling"]["enum"]:
            return False
    return True


def run_rule_asks_step(harness, repo, action, opts, state_path, user_asks):
    """Rules each ask not yet handed to the user; an ask on a protected file and each id the ruler hands to the user go
    to `user_asks`."""
    protected = harness_call.HARNESS_PROTECTED_FILES.get(harness, ())
    for ask in action["asks"]:
        if review_core.is_protected_file(ask["file"], protected):
            user_asks.add(ask["id"])
    asks = [ask for ask in action["asks"] if ask["id"] not in user_asks]
    if not asks:
        return action
    schema_json = json.dumps(RULINGS_SCHEMA, separators=(",", ":"))
    reply = invoke_harness(
        harness,
        repo,
        review_loop_plan.rule_asks_prompt(asks, notes=action.get("notes")),
        schema_json=schema_json,
        model=model_for_role("coder", opts),
        effort=opts["effort"],
        tools="Read,Glob,Grep",
        skip_permissions=opts["skip_permissions"],
        read_only=True,
    )
    if not valid_rulings(reply):
        user_asks.update(ask["id"] for ask in asks)
        return action
    by_id = {r["id"]: r for r in reply["rulings"]}
    last_next = action
    for ask in asks:
        ruling = by_id.get(ask["id"])
        if not ruling or ruling.get("ruling") not in review_core.VALID_RULINGS:
            user_asks.add(ask["id"])
            continue
        _, res = review_core.rule_on_finding(
            state_path,
            ask["id"],
            ruling["ruling"],
            reason=ruling["reason"],
            ruled_by=review_core.RULED_BY_SESSION,
        )
        last_next = res["next"]
    return last_next


def drive_review(harness, repo, state_path, opts, action, rule_asks=False):
    user_asks = set()

    with tempfile.TemporaryDirectory() as tmpdir:
        schema_json = json.dumps(review_core.FINDINGS_SCHEMA, separators=(",", ":"))

        while action["action"] != "done":
            kind = action["action"]
            if kind == "review":
                action = run_review_step(harness, repo, action, schema_json, opts, tmpdir, state_path)
            elif kind == "ask":
                if not rule_asks:
                    return action
                action = run_rule_asks_step(harness, repo, action, opts, state_path, user_asks)
                if action["action"] == "ask" and all(ask["id"] in user_asks for ask in action["asks"]):
                    return action
            elif kind in ("fix", "fix_checks"):
                action = run_fix_step(harness, repo, action, opts, tmpdir, state_path)
            else:
                raise RuntimeError(f"unexpected action: {kind}")

    return action


def credit_refusal(action, repo, criteria_run=False, base_ref=None):
    """None when the last action earns review credit, else why it does not. The shared loop_credit gate checks
    the final tree, including any confirmed base failure outside the round cap."""
    if action["action"] != "done":
        return f"the loop stopped on {action['action']}"
    if action["blocker"]:
        return "the loop stopped on a blocker"
    if action["open"]:
        return "findings are still open"
    return loop_credit.reason_refusal(repo, action["reason"], criteria_run, base_ref)


def review_evidence(state_path):
    """Use one final checkpoint for both the criteria base and the reviewers credited against it."""
    state = script_utils.read_json_object(state_path)
    base = state.get("base_commit")
    review = {"scope": state.get("review_scope"), "reviewers": state.get("reviewers_run", [])}
    return (base if isinstance(base, str) and base else None), review


def record_review_credit(action, repo, base_ref, harness, criteria=None, review=None, plan=None):
    """Never reuse an earlier verdict if this attempt failed before publishing one."""
    if criteria and criteria.get("error"):
        return "criteria verification failed"
    criteria_run = criteria is not None
    refusal = credit_refusal(action, repo, criteria_run, base_ref)
    if refusal:
        return refusal
    by = os.environ.get("CLAUDE_CODE_SESSION_ID") or f"review-driver/{harness}"
    return loop_credit.write_verified_credit(repo, base_ref, by, criteria_run, review, plan, no_plan=not plan)


def moved_credit_paths(repo, saved_tree, now_tree):
    """The paths that differ between the two trees and count for review credit."""
    notes_entries = notes_paths.reported_notes_list(repo, "review-credit")
    changed = stray_guard.changed_paths(repo, saved_tree, now_tree)
    return [path for path in changed if review_credit.counts_for_credit(path, notes_entries)]


def read_seed(findings_path):
    """Use normalized identities for resume, but never revalidate a default reviewer as a named author."""
    if findings_path is None:
        return None
    try:
        with open(findings_path, encoding="utf-8") as handle:
            return review_core.validate_finding_payload(json.load(handle))
    except (OSError, ValueError) as error:
        raise LaunchError(f"--findings {findings_path}: {error}") from error


def has_new_findings(state, incoming):
    known_ids = review_core.known_finding_ids(state)
    return any(review_core.finding_id(item) not in known_ids for item in incoming)


def resume_refusal(repo, state, incoming):
    """None when --resume may continue the saved run, else why it cannot: a done run continues only when it ended on a
    credited reason, the findings file holds nothing the saved run lacks (except a run a `rule` call just ended on
    all_asks_rejected, which this resume finishes), and no path that counts for credit changed since."""
    if state["phase"] != "done":
        return None
    reason = state.get("done_reason")
    ended = f"ended {reason}"
    if has_new_findings(state, incoming) and not state.get("rejected_pending_resume"):
        return f"{ended} and new findings were given"
    if reason not in CREDITED_REASONS:
        return ended
    creditable = {state.get("review_tree")}
    # The round budget ends after a verified fix pass that no later round reviews.
    if reason == review_core.MAX_ROUNDS_REACHED:
        creditable.add(state.get("accepted_tree"))
    try:
        now_tree = worktree_snapshot.work_tree_tree(repo)
        for saved_tree in filter(None, creditable):
            if not moved_credit_paths(repo, saved_tree, now_tree):
                return None
    except (script_utils.GitCallError, worktree_snapshot.WorkTreeTreeError) as error:
        return f"{ended} and its tree cannot be compared ({error})"
    return f"{ended} and the work tree moved past the code it reviewed"


def criteria_inputs(repo, target):
    """The CriteriaInputs for --criteria, or a LaunchError naming what cannot be read."""
    try:
        return verifier_rows.resolve_inputs(repo, target)
    except verifier_rows.CriteriaError as error:
        raise LaunchError(f"--criteria {target}: {error}") from error


def verifier_harness_reply(harness, repo, prompt, opts):
    """The plan-verifier's reply object: a harness run of its role file with the verdict schema, not read-only."""
    instructions = harness_call.role_body(opts.get("agents_dir"), "plan-verifier")
    return invoke_harness(
        harness,
        repo,
        prompt,
        schema_json=json.dumps(verifier_rows.VERDICT_SCHEMA),
        model=model_for_role("plan-verifier", opts),
        effort=opts.get("effort"),
        tools=harness_call.load_role_tools(opts.get("agents_dir"), "plan-verifier"),
        skip_permissions=opts.get("skip_permissions", False),
        system_append=instructions.strip(),
    )


def verified_criteria(harness, repo, base, inputs, opts, entry):
    """Fill `entry` from one plan-verifier run against `base`, and log its rows. Raises CriteriaError, RuntimeError,
    ValueError or OSError. A failure before the writes start logs nothing; a logger failure during them names the rows
    not logged."""
    if not base:
        raise verifier_rows.CriteriaError("the review state holds no base commit to verify against")
    choice = verifier_rows.branch_for_rows(repo)
    if choice.problem:
        print(
            f"review_driver: branch unresolved; any criteria rows written will carry failed=[branch]: {choice.problem}",
            file=sys.stderr,
        )
    head = script_utils.git_output(repo, "rev-parse", "HEAD") or ""
    prompt = verifier_rows.verifier_prompt(inputs, repo, head, base)
    reply = verifier_harness_reply(harness, repo, prompt, opts)
    record = verifier_rows.record_verdict(repo, choice.name, base, inputs, reply)
    entry["checklist"] = (
        []
        if record.not_applicable
        else verifier_rows.checklist(inputs, record.rows, verifier_rows.hotspots(repo, base))
    )
    entry.update(result=record.result, rows=record.rows, gaps=record.gaps, deferred=record.deferred, logged=True)


def run_criteria_stage(harness, repo, base, inputs, opts, action):
    """The result's `criteria` entry. The plan-verifier runs only when the loop ended `done` with no blocker (`action`
    is the loop's last action). A failed run sets `error` and prints it to stderr. A failure before the row writes
    start logs nothing; a logger failure during them names the rows not logged."""
    entry = {
        "result": None,
        "rows": [],
        "gaps": [],
        "deferred": [],
        "checklist": [],
        "logged": False,
        "skipped": None,
        "error": None,
    }
    blocker = action.get("blocker")
    if action["action"] != "done" or blocker:
        entry["skipped"] = f"the loop ended {action['action']}" + (" on a blocker" if blocker else "")
        return entry
    try:
        verified_criteria(harness, repo, base, inputs, opts, entry)
    except (verifier_rows.CriteriaError, RuntimeError, ValueError, OSError) as error:
        entry["error"] = str(error)
        print(f"review_driver: criteria stage failed: {error}", file=sys.stderr)
    return entry


def resolved_base(repo, base):
    """BaseResolution(given, commit, used) with later merge commits folded out."""
    commit = script_utils.git_output(repo, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    if not commit:
        raise LaunchError(f"--base {base} names no commit in {repo}")
    try:
        resolution = merge_free_base.resolve_base(repo, commit.strip(), base)
        folded = merge_free_base.merge_free_base(repo, resolution.used)
        return resolution._replace(used=folded)
    except merge_free_base.MergeConflictError as error:
        raise LaunchError(
            f"--base {base}: {str(error).rstrip('.')}. Resolve or revert merge {error.merge}, or "
            "pass a --base that comes after it. Nothing was launched."
        ) from error
    except (merge_free_base.NoMergeBaseError, merge_free_base.MergeBaseGitError) as error:
        raise LaunchError(f"--base {base}: {str(error).rstrip('.')}. Nothing was launched.") from error


def launch_plan(repo, given):
    """The plan path relative to the repo root, or '' for no plan. A plan folder gives its plan file, and a folder
    with none (a ticket-only task dir) gives no plan."""
    if not given:
        return ""
    folder = repo / given
    if folder.is_dir():
        try:
            plan_file = plan_format.find_plan_in_dir(folder)
        except plan_format.PlanFormatError as error:
            raise LaunchError(f"--plan {given}: {error}") from error
        if plan_file is None:
            return ""
        given = plan_file
    relative = script_utils.repo_relative(repo, given)
    if relative is None or not (repo / relative).is_file():
        raise LaunchError(f"--plan {given} is not a file inside the repo {repo}")
    return relative


def start_base(repo, base):
    """The commit a new review diffs against, merge commits folded out: the given base, else the newest branch commit
    whose tree a recorded credit matches, else the branch's merge base with the default branch, else HEAD."""
    if base is not None:
        return resolved_base(repo, base).used
    try:
        used, reason = review_credit.standalone_base(repo)
    except (merge_free_base.MergeConflictError, merge_free_base.MergeBaseGitError, OSError) as error:
        raise LaunchError(f"{error} Nothing was launched.") from error
    if used is None:
        return "HEAD"
    print(f"review_driver: No --base was given: {reason}", file=sys.stderr)
    return used


def full_check_command(repo, state_path, base, plan, phase, ci_gate, *, targeted=False):
    """The shell command that runs full_check.py for this review. `base` is the folded base, or None when the caller
    gave no --base."""
    log_file = os.path.join(os.path.dirname(state_path), FULL_CHECK_LOG_NAME)
    argv = [sys.executable, FULL_CHECK, repo, "--log", log_file]
    if targeted:
        argv.append("--targeted")
    if base:
        argv += ["--base", base]
    if plan and phase:
        argv += ["--plan", plan, "--phase", phase]
    if ci_gate:
        argv += ["--ci-gate", ci_gate]
    return shlex.join(argv)


def record_driver_pid(repo):
    """Write this process's pid to <git dir>/code-phase/pid, where fork_children.py finds a running review to stop."""
    folder = code_wait.phase_dir_or_none(repo)
    if folder is None:
        return
    folder.mkdir(parents=True, exist_ok=True)
    script_utils.write_text_atomically(folder / code_wait.PID_FILE, f"{os.getpid()}\n")


def parse_args(argv):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--harness", required=True, choices=sorted(harness_call.HARNESS_PROTECTED_FILES))
    parser.add_argument("--repo", default=".")
    parser.add_argument(
        "--base",
        default=None,
        help=(
            "default: the newest branch commit whose tree a recorded review credit matches, else the branch's "
            "merge base with the default branch (the whole branch), else HEAD; uncommitted work is always "
            "reviewed"
        ),
    )
    parser.add_argument("--state", required=True)
    check_group = parser.add_mutually_exclusive_group()
    check_group.add_argument("--check", default=None, help="custom verification command for an unscoped run")
    check_group.add_argument(
        "--full-check",
        action="store_true",
        help="run full_check.py (targeted when --scope is set), with this run's base, plan and phase",
    )
    parser.add_argument(
        "--ci-gate", default=None, help="with unscoped --full-check: a CI run the user ruled is the test gate"
    )
    notes_group = parser.add_mutually_exclusive_group()
    notes_group.add_argument("--notes", default=None)
    notes_group.add_argument("--notes-file", default=None, help="a file whose text is the caller notes")
    parser.add_argument(
        "--plan",
        default=None,
        help="repo-relative plan path for the reviewer brief; default: the code-phase run file's plan, as live /review",
    )
    parser.add_argument("--phase", default=None, help="the plan phase under review")
    parser.add_argument("--max-rounds", type=int, default=review_core.DEFAULT_MAX_ROUNDS)
    parser.add_argument("--model", default=None, help="override model for all roles")
    parser.add_argument("--review-model", default=None, help="override model for reviewer roles")
    parser.add_argument("--fix-model", default=None, help="override model for coder fix passes")
    parser.add_argument("--effort", default=None)
    parser.add_argument(
        "--agents-dir",
        default=DEFAULT_AGENTS_DIR,
        help="directory of <role>.md prompt files (frontmatter stripped; Output Format also stripped for the coder)",
    )
    parser.add_argument("--skip-permissions", action="store_true")
    parser.add_argument(
        "--rule-asks",
        action="store_true",
        help="headless mode: a model rules each ask; an ask it hands to the user pauses the loop",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "continue the saved run when it is not done, or when it ended credited on an unmoved tree and no "
            "--findings is given; any other saved run is replaced by a new run (stderr says so)"
        ),
    )
    parser.add_argument(
        "--findings",
        default=None,
        help="JSON findings file matching review_core schema to seed round one (fix before review)",
    )
    parser.add_argument(
        "--criteria",
        default=None,
        help="a ticket, task dir or plan: verify criteria after a clean unscoped loop; scoped runs defer to close",
    )
    parser.add_argument(
        "--lane",
        default=None,
        choices=review_row_vocab.LANES,
        help="the lane this loop's finding, run and metrics rows are written for; with no lane no rows are written",
    )
    parser.add_argument("--scope", default=None, choices=review_row_vocab.SCOPES, help="the scope of the rows")
    args = parser.parse_args(argv)
    if args.harness == "pi" and not args.model:
        parser.error("--harness pi requires --model (for example openai-codex/gpt-6.2-astra)")
    try:
        review_core.validate_start(args.max_rounds, args.lane, args.scope)
    except review_core.StartError as error:
        parser.error(str(error))
    if args.ci_gate and not args.full_check:
        parser.error("--ci-gate needs --full-check")
    return args


def require_phase_evidence(payload, repo, target, base):
    """Block a clean scoped review with no targeted-check evidence on the current tree; never write credit."""
    if target.scope != review_row_vocab.SCOPE_PHASE or payload.get("reason") not in CREDITED_REASONS:
        return
    plan, phase = target.plan, target.phase
    if not plan or not phase:
        return
    if not target.already_checked and (payload.get("blocker") or payload.get("open")):
        return
    resolved_plan = (pathlib.Path(repo) / plan).resolve()
    evidence = full_check_receipt.current_phase_evidence(repo, resolved_plan, phase, base)
    if evidence:
        return
    deferred_refusal = plan_edit.deferred_phase_refusal(repo, resolved_plan, phase, base)
    if deferred_refusal:
        payload["blocker"] = deferred_refusal
        return
    if target.already_checked:
        payload["blocker"] = "the previous phase review no longer covers the targeted check; review again"
        return
    payload["blocker"] = "phase review has no current targeted check evidence"


class ReviewTarget(NamedTuple):
    base: str
    plan: str | None
    phase: str | None
    scope: str | None
    already_checked: bool = False


def review_target(args, plan, seed):
    """Resolve the source once.

    Before check_final runs, retain whether the saved run was done with no final check due.
    """
    if args.resume and os.path.isfile(args.state):
        saved = review_core.load_state(args.state)
        refusal = resume_refusal(args.repo, saved, seed or [])
        if not refusal:
            return ReviewTarget(
                saved.get("base_commit", args.base),
                saved.get("plan", plan),
                saved.get("phase_name", args.phase),
                saved.get("review_scope"),
                saved.get("phase") == "done" and not saved.get("final_check_due"),
            ), saved
        print(f"review_driver: the saved run {refusal}; starting a new run: {args.state}", file=sys.stderr)
    return ReviewTarget(start_base(args.repo, args.base), plan, args.phase, args.scope), None


def review_check(args, target):
    if target.scope:
        if args.check:
            sys.exit("review_driver: scoped reviews derive their targeted check; omit --check")
        return full_check_command(args.repo, args.state, target.base, target.plan, target.phase, None, targeted=True)
    if args.full_check:
        folded_base = target.base if args.base else None
        return full_check_command(args.repo, args.state, folded_base, target.plan, target.phase, args.ci_gate)
    return args.check or None


def launch_review(args, target, saved, notes, seed):
    check = None if saved is not None and not target.scope else review_check(args, target)
    if saved is not None and notes and notes != saved.get("notes"):
        review_core.set_notes(args.state, notes)
    exit_if_checkout_held(args.repo)
    if saved is not None:
        _, step = run_core(args.repo, args.state, review_core.check_final, check=check)
    else:
        _, step = review_core.start_review_loop(
            args.state,
            args.repo,
            target.base,
            check=check,
            notes=notes or None,
            plan=target.plan,
            phase=target.phase or None,
            max_rounds=args.max_rounds,
            lane=args.lane,
            scope=target.scope,
            protected_files=harness_call.HARNESS_PROTECTED_FILES[args.harness],
            seeded_findings_follow=seed is not None,
        )
        if seed is not None:
            _, step = review_core.record_findings(args.state, seed, seeded=True)
    return step["next"]


def main(argv=None):
    args = parse_args(argv)
    args.repo = os.path.abspath(args.repo)
    args.state = os.path.abspath(args.state)
    record_driver_pid(args.repo)
    notes = pathlib.Path(args.notes_file).read_text(encoding="utf-8") if args.notes_file else args.notes
    try:
        plan = launch_plan(pathlib.Path(args.repo), args.plan) or None
        seed = read_seed(args.findings)
        target, saved = review_target(args, plan, seed)
        criteria = None if args.criteria is None else criteria_inputs(args.repo, args.criteria)
    except LaunchError as error:
        print(f"review_driver: {error}", file=sys.stderr)
        return 2

    action = launch_review(args, target, saved, notes, seed)
    payload = drive_review(args.harness, args.repo, args.state, vars(args), action, args.rule_asks)
    base, review = review_evidence(args.state)
    if target.scope:
        require_phase_evidence(payload, args.repo, target, base)
        payload["credit"] = loop_credit.CLOSE_CHECK_REQUIRED
    else:
        if criteria is not None:
            payload["criteria"] = run_criteria_stage(args.harness, args.repo, base, criteria, vars(args), payload)
        review_plan = (saved or {}).get("plan", plan)
        payload["credit"] = record_review_credit(
            payload, args.repo, base, args.harness, payload.get("criteria"), review, review_plan
        )
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
