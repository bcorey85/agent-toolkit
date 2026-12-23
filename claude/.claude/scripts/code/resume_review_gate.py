"""The resume record of a /code run and the check that a resume which changed source got a review.

phase_start.py --resume writes <run folder>/resume.json: {"repo", "head", "tree", "at", "denied"}, plus `work_tree` (the
full work-tree fingerprint), `plan` and `plan_digest` (the phase's plan file and its content digest), `notes_length`
(the run-notes.txt length now) and `feedback_digest` (the digest of the feedback this resume got). The code-fork's Write
of stop.md asks resume_block_reason first (gates/fork_write_scope.py): a resume whose tree moved with no review loop
started in the run is blocked once; then a stop that repeats the previous stop's `To go on:` line with nothing changed
is blocked once (`repeat_denied`) until it names a `Repeat stop:` step. A later phase_start.py --resume asks
repeat_stop_unchanged before it moves stop.md aside.

A missing resume.json means the run is not a resume, so the check passes (fail-open). So does a run folder that holds a
loop-dir file, whatever resume.json holds, or a review state file newer than the record (its `at`, or for a record that
cannot be read, the file's own time). So does a targeted check of the run's ordinary phase (phase.json; never a closing
phase) that finished after the record and covers the tree as it stands. An unreadable resume.json or a failed
fingerprint raises; the gate that calls this blocks the Write, naming the review to run (fail-closed), on every try
until the review loop writes its state. A failed git call in the path list gives a wrong list (changed paths missing, or
declared notes paths left in), not a raise.
"""

import hashlib
import json
import pathlib
import sys
import time

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / folder) for folder in ("lib", "code")]

import code_run_folder
import full_check_receipt
import notes_paths
import plan_format
import reviewed_tree
import script_utils
import stop_file_names
import stop_lines


class ResumeRecordError(ValueError):
    """A resume.json that is not an object with the five keys."""


RESUME_FILE = "resume.json"
RESUME_KEYS = ("repo", "head", "tree", "at", "denied")
# Optional keys of a record: the repeat-stop checks skip a record that lacks them.
REPEAT_RECORD_KEYS = ("work_tree", "notes_length", "feedback_digest")
SHOWN_PATHS = 5
REPEAT_BLOCK_TEXT = (
    "[fork-write-scope] this stop repeats the last stop's `To go on:` line, and nothing changed since "
    "phase_start.py --resume (same HEAD, same work tree, same plan file). Write it again with a `Repeat stop: "
    "<the one step that clears it>` line above `To go on:`."
)
UNREADABLE_RESUME_TEXT = (
    "[fork-write-scope] the resume record {resume_file} cannot be checked ({error}), so stop.md "
    "cannot be written. Run step 4's review loop (~/.claude/skills/_shared/review-loop.md, "
    "--base <phase base>, the sha phase_start.py printed) on the resume diff; stop.md can be "
    "written once the loop has written its state file, <run folder>/review-loop.md - blocked."
)
BLOCK_TEXT = (
    "[fork-write-scope] this /code resume changed source since phase_start.py --resume ({count} path(s): "
    "{shown}), and no review loop ran on it. Run step 4's review loop (_shared/review-loop.md, "
    "--base <phase base>, the sha phase_start.py printed) before the stop; write the stop again only "
    "when the run ends before review."
)


def write_resume(run_folder, record):
    script_utils.write_text_atomically(pathlib.Path(run_folder) / RESUME_FILE, json.dumps(record, indent=2) + "\n")


def record_resume(run_folder, repo, note="", plan=None):
    """Write the resume record: the repo's HEAD and its reviewed tree against that HEAD, now. `note` is the feedback
    this resume got, already saved in run-notes.txt; `plan` is the plan file of its phase. Raises when the repo has no
    HEAD or cannot be fingerprinted."""
    head = script_utils.head_commit(repo)
    if head is None:
        raise script_utils.GitCallError(f"resume_review_gate: {repo} has no HEAD commit, so the resume has no base")

    fingerprint = reviewed_tree.notes_free_fingerprint(repo, base=head)
    if fingerprint is None:
        raise script_utils.GitCallError(f"resume_review_gate: could not fingerprint the tree of {repo} against {head}")

    try:
        work_tree = reviewed_tree.work_tree_fingerprint(repo)
    except reviewed_tree.TreeFingerprintError as error:
        raise script_utils.GitCallError(
            f"resume_review_gate: could not fingerprint the work tree of {repo}: {error}"
        ) from error
    if work_tree is None:
        raise script_utils.GitCallError(f"resume_review_gate: {repo} is in no work tree")

    notes = run_notes_text(pathlib.Path(run_folder))
    top, tree_hash = fingerprint
    record = {
        "repo": top,
        "head": head,
        "tree": tree_hash,
        "at": time.time(),
        "denied": False,
        "work_tree": work_tree,
        "plan": plan,
        "plan_digest": full_check_receipt.plan_digest(plan),
        "notes_length": len(notes),
        "feedback_digest": feedback_digest(note_line(note)),
    }
    write_resume(run_folder, record)


def run_notes_text(run_folder):
    """The run's run-notes.txt, or "" when it has none."""
    notes_file = pathlib.Path(run_folder) / stop_file_names.RUN_NOTES_FILE
    if not notes_file.is_file():
        return ""
    return notes_file.read_text()


def feedback_digest(feedback):
    return hashlib.sha256(feedback.encode()).hexdigest()


def note_line(note):
    """A note as the text it adds to run-notes.txt."""
    return f"{note}\n" if note else ""


def clear_resume(run_folder):
    """Remove the resume record, so a plain phase start is not a resume."""
    (pathlib.Path(run_folder) / RESUME_FILE).unlink(missing_ok=True)


def read_resume(resume_file):
    """The parsed record. Raises ResumeRecordError for text that is not an object with the five keys."""
    try:
        record = json.loads(resume_file.read_text())
    except json.JSONDecodeError as error:
        raise ResumeRecordError(f"{resume_file}: not JSON: {error}") from error
    if not isinstance(record, dict):
        raise ResumeRecordError(f"{resume_file}: top level is not an object")

    missing = [key for key in RESUME_KEYS if key not in record]
    if missing:
        raise ResumeRecordError(f"{resume_file}: missing {missing}; expected keys {list(RESUME_KEYS)}")
    return record


def changed_source_paths(repo, head):
    """The paths changed against `head` that are not notes paths."""
    entries = notes_paths.reported_notes_list(repo, "resume-review-gate")
    changed = script_utils.changed_files(repo, head, with_deleted=True)
    return [path for path in changed if not notes_paths.is_notes_path(path, entries)]


def review_state_since(run_folder, since):
    """Whether a review loop wrote its state file in the run folder at or after `since` (epoch seconds)."""
    for name in stop_file_names.REVIEW_STATE_FILES:
        state_file = run_folder / name
        if state_file.is_file() and state_file.stat().st_mtime >= since:
            return True
    return False


def is_ordinary_phase(plan, phase):
    """Whether the plan lists phase `phase` once and it is no closing phase. A plan that cannot be read gives False."""
    try:
        plan_lines = pathlib.Path(plan).read_text().splitlines()
    except (OSError, UnicodeDecodeError) as error:
        print(f"[fork-write-scope] the phase check does not count, plan {plan} not read: {error}", file=sys.stderr)
        return False
    entries = plan_format.parse_plan_with_closing_phases(plan_lines)["entries"]
    closing_skills = [entry["closing"] for entry in entries if entry["number"] == phase]
    return closing_skills == [None]


def phase_check_covers_tree(repo, since):
    """Whether the latest targeted check of the run's ordinary phase, from `since` on, covers the tree as it stands.
    In phase scope that check is the whole review: the loop sends no reviewer."""
    binding = code_run_folder.phase_binding(repo)
    plan, phase, base = binding.get("plan"), binding.get("phase"), binding.get("base")
    if not plan or not phase or not base:
        return False
    if not is_ordinary_phase(plan, phase):
        return False
    row = full_check_receipt.latest_phase_attempt(repo, plan, phase, base, since)
    if row is None:
        return False
    return full_check_receipt.targeted_row_covers_tree(repo, row)


def unchanged_since_resume(record, repo):
    """Whether the repo's head commit, work tree and plan file are the ones the resume record holds. The plan is read
    on its own because a git-ignored plan is in no work-tree fingerprint."""
    if script_utils.head_commit(repo) != record["head"]:
        return False
    if full_check_receipt.plan_digest(record.get("plan")) != record.get("plan_digest"):
        return False
    return reviewed_tree.work_tree_fingerprint(repo) == record["work_tree"]


def repeat_stop_unchanged(run_folder, repo, note):
    """True when stop.md of the run folder carries a `Repeat stop:` line and nothing changed since the last resume
    record: same HEAD, same full work tree, and no new feedback, or the same feedback as that resume got. New feedback
    is what run-notes.txt gained since the record plus `note`, this resume's not yet saved one.
    Fail-open on purpose: a missing stop or record, a record without the repeat fields, or a read error lets the resume
    go on, with a stderr line for an error."""
    run_folder = pathlib.Path(run_folder)
    stop_file = run_folder / stop_file_names.STOP_FILE
    resume_file = run_folder / RESUME_FILE
    if not stop_file.is_file() or not resume_file.is_file():
        return False

    try:
        if stop_lines.repeat_stop_line(stop_file.read_text()) is None:
            return False
        record = read_resume(resume_file)
        if not all(key in record for key in REPEAT_RECORD_KEYS):
            return False
        if not unchanged_since_resume(record, repo):
            return False
        feedback = run_notes_text(run_folder)[record["notes_length"] :] + note_line(note)
    except (OSError, TypeError, ResumeRecordError, reviewed_tree.TreeFingerprintError) as error:
        print(f"resume_review_gate: repeat-stop check skipped, the resume goes on: {error}", file=sys.stderr)
        return False
    if not feedback:
        return True
    return feedback_digest(feedback) == record["feedback_digest"]


def repeat_block_reason(stop_path, content):
    """The block text for a stop.md Write that repeats the previous stop's `To go on:` line with nothing changed since
    the resume and names no `Repeat stop:` step, else None. Given once per resume: the record then holds
    `repeat_denied`. Fail-open on purpose: an error here prints a stderr line and lets the Write through."""
    run_folder = pathlib.Path(stop_path).parent
    resume_file = run_folder / RESUME_FILE
    previous_stop = run_folder / stop_file_names.PREVIOUS_STOP_FILE
    if not resume_file.is_file() or not previous_stop.is_file():
        return None

    go_on = stop_lines.go_on_line(content)
    if go_on is None or stop_lines.repeat_stop_line(content) is not None:
        return None

    try:
        record = read_resume(resume_file)
        if "work_tree" not in record or record.get("repeat_denied"):
            return None
        if not stop_lines.same_go_on(go_on, stop_lines.go_on_line(previous_stop.read_text())):
            return None
        if not unchanged_since_resume(record, record["repo"]):
            return None
        write_resume(run_folder, {**record, "repeat_denied": True})
    except (OSError, ResumeRecordError, reviewed_tree.TreeFingerprintError) as error:
        print(f"[fork-write-scope] repeat-stop check skipped, the stop is written: {error}", file=sys.stderr)
        return None
    return REPEAT_BLOCK_TEXT


def resume_block_reason(stop_path, content=""):
    """The block text for a stop.md Write in a resume run: first the review reason (source moved with no review loop),
    then the repeat reason (the stop repeats the last one with nothing changed). Else None. Each block is given once:
    the record then holds `denied` or `repeat_denied`."""
    review_reason = review_block_reason(stop_path)
    if review_reason is not None:
        return review_reason
    return repeat_block_reason(stop_path, content)


def stop_write_block_reason(stop_path, content=""):
    """Shared stop.md gate for fork_write_scope.py and write_stop.py. Fail-closed on an unreadable resume record or
    unfingerprintable tree."""
    resolved = pathlib.Path(stop_path).expanduser().resolve()
    if resolved.name != stop_file_names.STOP_FILE:
        return None
    try:
        return resume_block_reason(resolved, content)
    except (ResumeRecordError, script_utils.GitCallError) as error:
        resume_file = resolved.parent / RESUME_FILE
        return UNREADABLE_RESUME_TEXT.format(resume_file=resume_file, error=error)


def review_block_reason(stop_path):
    """The block text for a stop.md Write in a resume run whose source moved with no review loop, else None. The block
    is given once: the record then holds `denied`."""
    run_folder = pathlib.Path(stop_path).parent
    resume_file = run_folder / RESUME_FILE
    if not resume_file.is_file():
        return None

    # A started review loop passes before the record is read, so a corrupt record cannot block a run that reviewed.
    if (run_folder / stop_file_names.LOOP_DIR_FILE).exists():
        return None

    try:
        record = read_resume(resume_file)
    except ResumeRecordError:
        if review_state_since(run_folder, resume_file.stat().st_mtime):
            return None
        raise
    if review_state_since(run_folder, record["at"]):
        return None
    if record["denied"]:
        return None

    fingerprint = reviewed_tree.notes_free_fingerprint(record["repo"], base=record["head"])
    if fingerprint is None:
        raise script_utils.GitCallError(
            f"resume_review_gate: could not fingerprint the tree of {record['repo']} against {record['head']}"
        )
    if fingerprint[1] == record["tree"]:
        return None
    if phase_check_covers_tree(record["repo"], record["at"]):
        return None

    write_resume(run_folder, {**record, "denied": True})
    paths = changed_source_paths(record["repo"], record["head"])
    return BLOCK_TEXT.format(count=len(paths), shown=", ".join(paths[:SHOWN_PATHS]))
