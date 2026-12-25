"""Fingerprints of a checked work tree, and the record of a phase's targeted checks.

Targeted evidence is kept in `full-check/targeted-evidence.jsonl`: a start row per attempt, then one
completion row when every step passed or was excused. A step is excused when it failed only in tests that fail the
same way on the base commit; the completion row then lists it under `base_failures` and its `tested` stays false for
that step. A green test step whose only change to the tree is new files the same command also
creates on the base commit has them removed, and the row lists the step under `base_artifacts`. A step judged from a
recorded run of the same command (lib/command_runs.py) is listed under `reused`.
"""

import dataclasses
import datetime
import hashlib
import pathlib
import uuid

import notes_paths
import reviewed_tree
import script_utils
import transcript_time

TARGETED_EVIDENCE_GIT_PATH = "full-check/targeted-evidence.jsonl"


def current_fingerprint(repo, log=None):
    """The fingerprint (lib/reviewed_tree.py) of the work tree that holds `repo` now, `log` left out, or None when it
    cannot be taken."""
    try:
        return reviewed_tree.work_tree_fingerprint(repo, log)
    except (reviewed_tree.TreeFingerprintError, OSError):
        return None


def log_and_notes_free_fingerprint(repo, base, log=None, *, plan=None):
    """Fingerprint against `base` with the log, committed notes paths, and the exact in-repo Markdown `plan`,
    if supplied and valid as a notes path, left out.

    The plan digest is checked separately when the tick relies on phase evidence.
    """
    top = script_utils.repo_root(repo)
    if top is None or not base:
        return None

    entries, _errors = notes_paths.committed_notes_list(top, timeout=reviewed_tree.GIT_TIMEOUT_SECONDS)
    if plan:
        plan_path = pathlib.Path(plan)
        if plan_path.is_relative_to(top) and plan_path.suffix == notes_paths.NOTES_SUFFIX:
            entry = plan_path.relative_to(top).as_posix()
            if not notes_paths.notes_entry_error(entry):
                entries.append(entry)
    try:
        return reviewed_tree.work_tree_fingerprint(repo, log, base=base, notes_entries=entries)
    except (reviewed_tree.TreeFingerprintError, OSError):
        return None


def notes_base(repo):
    """The base `log_and_notes_free_fingerprint` is taken against at finish time: HEAD's commit, or the empty tree
    before the first commit; None when it cannot be read."""
    top = script_utils.repo_root(repo)
    if top is None:
        return None

    found = reviewed_tree.fingerprint_base(top)
    return found[1] if found else None


def current_head(repo):
    """The commit HEAD names in the work tree that holds `repo` ("unborn" before the first commit), or None when it
    cannot be read."""
    top = script_utils.repo_root(repo)
    if top is None:
        return None

    found = reviewed_tree.fingerprint_base(top)
    return found[0] if found else None


def resolve_check_base(repo, base):
    """Resolve a check's base to the commit recorded in its receipt."""
    if not base:
        return None
    return script_utils.git_output(repo, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}")


def targeted_evidence_rows(repo):
    path = script_utils.git_path(repo, TARGETED_EVIDENCE_GIT_PATH)
    return script_utils.read_jsonl(path) if path else []


def start_targeted_evidence(repo, base, plan, phase):
    """Invalidate prior targeted evidence before a new attempt can fail or be interrupted."""
    path = script_utils.git_path(repo, TARGETED_EVIDENCE_GIT_PATH)
    run_id = uuid.uuid4().hex
    if path:
        script_utils.append_jsonl(
            path,
            {
                "run_id": run_id,
                "base": base,
                "phase": phase,
                "plan": targeted_plan_path(repo, plan),
                "at": datetime.datetime.now(datetime.timezone.utc).timestamp(),
            },
        )
    return run_id


def targeted_plan_path(repo, plan):
    return str((pathlib.Path(repo) / plan).resolve()) if plan else None


def plan_digest(plan):
    if not plan:
        return None
    try:
        return hashlib.sha256(pathlib.Path(plan).read_bytes()).hexdigest()
    except OSError:
        return None


def write_targeted_evidence(
    repo,
    run_id,
    log,
    tree,
    base,
    plan,
    phase,
    tested,
    base_failures=(),
    base_artifacts=(),
    *,
    reused=(),
    untested_code=(),
):
    """Record completed targeted verification. `base_failures` lists the steps
    excused because every failure also fails on the base commit, each {"command", "base", "base_run", "tests": {test:
    hash}};
    `base_artifacts` lists the steps whose new untracked files the same command also creates on the base commit and
    that were removed, each {"command", "base", "base_run", "paths"}; `reused` lists the steps judged from a recorded
    run, each {"command", "run_id", "source", "at"}; a row carries each field only when it is not empty.
    `untested_code` names the changed code files of a check that ran no test."""
    log = str(pathlib.Path(log).resolve())
    path = script_utils.git_path(repo, TARGETED_EVIDENCE_GIT_PATH)
    if path and tree:
        plan = targeted_plan_path(repo, plan)
        row = {
            "run_id": run_id,
            "tree": tree,
            "log": log,
            "tested": tested,
            "head": current_head(repo),
            "base": base,
            "plan": plan,
            "phase": phase,
            "plan_digest": plan_digest(plan),
        }
        row["notes_tree"] = targeted_notes_fingerprint(repo, row)
        row["at"] = datetime.datetime.now(datetime.timezone.utc).timestamp()
        if base_failures:
            row["base_failures"] = list(base_failures)
        if base_artifacts:
            row["base_artifacts"] = list(base_artifacts)
        if reused:
            row["reused"] = list(reused)
        if untested_code:
            row["untested_code"] = list(untested_code)
        script_utils.append_jsonl(path, row)


def targeted_row_covers_tree(repo, row):
    """Match HEAD and the fingerprint against the receipt base.

    The fingerprint excludes notes and the log, and may also exclude the exact in-repo Markdown plan when
    the receipt has a phase and plan digest.
    """
    if not row.get("tree") or not row.get("notes_tree") or not row.get("log"):
        return False
    if not row.get("head") or row["head"] != current_head(repo):
        return False
    return row["notes_tree"] == targeted_notes_fingerprint(repo, row)


def targeted_notes_fingerprint(repo, row):
    plan = row.get("plan") if row.get("phase") and row.get("plan_digest") else None
    return log_and_notes_free_fingerprint(repo, row["base"], row["log"], plan=plan)


@dataclasses.dataclass(frozen=True)
class TargetedCallScope:
    """Identity and transcript time window of one successful targeted call; base/log may be shell-expanded."""

    plan: str | None
    phase: str | None
    started: float | None
    finished: float | None
    base: str | None
    log: str | None


def base_from_targeted_call(repo, scope):
    """Match the latest targeted start and finish to this call and the current tree.

    The fingerprint excludes notes and the log, and may also exclude the exact in-repo Markdown plan when
    the receipt has a phase and plan digest.
    """
    rows = targeted_evidence_rows(repo)
    if len(rows) < 2:
        return None
    started, finished = rows[-2:]
    if not finished.get("run_id") or started.get("run_id") != finished["run_id"] or started.get("tree"):
        return None
    if not targeted_evidence_in_call(scope, started.get("at"), finished.get("at")):
        return None
    base = finished.get("base")
    if not isinstance(base, str) or not base or (scope.base and scope.base != base):
        return None
    if scope.log and finished.get("log") != scope.log:
        return None
    identity = (scope.plan, scope.phase, base)
    for row in (started, finished):
        if (row.get("plan"), row.get("phase"), row.get("base")) != identity:
            return None
    if scope.base is None and resolve_check_base(repo, base) != base:
        return None
    return base if targeted_row_covers_tree(repo, finished) else None


def targeted_evidence_in_call(scope, started, finished):
    return transcript_time.is_within_call(started, finished, scope.started, scope.finished)


def latest_phase_attempt(repo, plan, phase, base, started):
    return next(
        (
            row
            for row in reversed(targeted_evidence_rows(repo))
            if row.get("plan") == str(plan)
            and row.get("phase") == phase
            and row.get("base") == base
            and isinstance(row.get("at"), (int, float))
            and row["at"] >= started
        ),
        None,
    )
