#!/usr/bin/env python3
"""Record the tree a /code run starts from (kept across the run's phases at one HEAD), and print the phase base (HEAD,
or the kept record's head under --resume).

    python3 ~/.claude/scripts/code/phase_start.py [--new-run | --resume] [--phase PLAN N]
        [--note TEXT | --note-stdin | --note-from-launch]

With --phase, bind phase.json to the plan, phase and base for plan_edit.py tick.
Start once after resolving the task, before a phase can stop. The printed base is saved in phase-base.
A fresh run rotates notes before its first Write; a resume keeps them only when they are stamped with the run's id;
foreign notes are moved aside first.
With --note or --note-stdin, write the note verbatim on --new-run or append it verbatim on --resume.
--note-from-launch (for the /code fork, which must never retype a note) writes the notes span of the calling
session's newest /code launch, read from its transcript (lib/code_launch_notes.py), with the same write semantics.
It exits non-zero before anything is written when the session id, transcript or launch is missing or the launch is
not this repo's; a launch with no notes span writes nothing.

Run from the repo root before the phase's coder dispatch. Refuses when another live session holds the checkout
(session_registry.checkout_holder_refusal; linked worktrees are their own checkouts). Writes
<git dir>/code-phase/start.json, once per call:
{"head": <sha>, "dirty": {<path>: <sha-256 of its bytes, or null when gone>}, "run_id": <hex>
[, "plan_done": {<plan path>: [done phase numbers]}]}.
`dirty` lists every file dirty or untracked at the run start; `run_id` names the run; `plan_done` is present only
when docs/plans is git-ignored.
The record is of the run's start, not of each phase: `--new-run` replaces it. Without the flag an existing record
whose head is the current HEAD is kept, so the files an earlier phase of the run left dirty stay the run's own. A
missing record, or one for another HEAD, is replaced either way. Prints the HEAD sha, except under --resume (below).
`--resume` is for a run that went on after a stop, where the user may have committed the phase since: when the
kept record's head is an ancestor of HEAD, the record is kept and its head is printed as the phase base. When a
commit since that head ticked
a phase in the `## Phase Status` of a `.md` file (done at HEAD, not done at the kept head), the phase was finished: a
stderr line names the file and the phase number, a new record is written at HEAD, and HEAD is printed. Only the
branch's own commits count (lib/merge_free_base.py leaves out what a merge brought in; on a notes page on which a
merged-in parent conflicts with the base folded so far, a tick from an earlier parent can
count). A changed file whose Phase Status does not parse is named on stderr with its line and the expected form, and
the record is kept. With no record, or a head that is not an ancestor, it prints HEAD as without the flag and says
so on stderr. `--resume` also writes
<run folder>/resume.json (resume_review_gate.record_resume), which the code-fork's stop.md Write reads; a start
without `--resume` removes it.
`--new-run` and `--resume` first check the lane file of the worktree they run in (lib/lane_entries.py): when the
lane's `reports_to` session is not a live registry name, they exit non-zero before writing anything and list the live
names. No lane file, an empty `reports_to`, a name that fits a live auto-named session (`nameSource` derived,
`<cwd folder>-<2 hex>`; the registry stores another suffix than ListAgents shows) or an unreadable lane file passes
(the last with a stderr note).
Before anything is moved, `--resume` exits non-zero when this repo's run folder holds no stop.md and no stop.prev.md
newer than the session's last relayed stop (lib/code_stop_record.py), and that stop is in another run folder: it
names both and the stop's recorded `To go on:` line (`/code resume <repo top>` for a finished stop).
`--resume` also exits 3 (REPEAT_STOP_EXIT), before anything is moved or written, when stop.md carries a `Repeat stop:`
line and nothing changed since the last resume record (same HEAD, same full work tree, and no feedback added to
run-notes.txt, or the same feedback as that resume got): it prints stop.md, leaves it in place, and the run ends with
that stop. A record that lacks the fields for this check, or a read error, lets the resume go on.
An existing <git dir>/code-phase/stop.md is renamed to stop.prev.md first (review-stop.md stays: review_launch
moves it), and an existing handoff.txt to handoff.prev.txt, so a review start never reads an earlier phase's
hand-off as this phase's; loop-dir goes to loop-dir.prev, so a wait never returns an earlier phase's packet before
this phase's review starts.
Notes are stamped with the run id in run-notes.id. On any start, notes not stamped with this run's id are moved to
run-notes.prev.txt, so a resume with no start record never appends to an earlier run's notes.
"""

import argparse
import json
import os
import pathlib
import re
import sys
import uuid

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / folder) for folder in ("lib", "code")]

import code_fork_runs
import code_launch_notes
import code_run_folder
import code_run_names
import code_stop_record
import lane_entries
import merge_free_base
import plan_format
import resume_review_gate
import run_notes_owner
import script_utils
import session_registry
import stop_file_names
import worktree_snapshot

START_FILE = run_notes_owner.START_FILE
COMMAND = "python3 ~/.claude/scripts/code/phase_start.py"
CALLER = "phase_start"
REPEAT_STOP_EXIT = 3


class StartRecordError(ValueError):
    """A start record that is missing a field or names another phase base."""


RECORD_SHAPE = '{"head": <sha>, "dirty": {<path>: <hash>}, "run_id": <hex>}'


def done_phase_numbers(text):
    entries, failures = plan_format.phase_status_entries(text.splitlines(), lambda title: None)
    done = {entry["number"] for entry in entries if entry["done"]}
    return done, [(failure["line"], failure["detail"]) for failure in failures]


def ignored_plan_statuses(repo):
    """Yield path, done phase numbers and parse failures for each readable ignored plan."""
    root = pathlib.Path(repo)
    plans_dir = root / "docs" / "plans"
    for plan_file in sorted(plans_dir.rglob("*.md")):
        if not plan_file.is_file() or not script_utils.is_git_ignored(plan_file):
            continue
        try:
            text = plan_file.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        done, failures = done_phase_numbers(text)
        yield plan_file.relative_to(root).as_posix(), done, failures


def start_record(repo):
    """The start record of the repo now: head, dirty, and (when docs/plans is git-ignored) plan_done."""
    head = script_utils.head_commit(repo)
    if head is None:
        raise StartRecordError(f"{repo} has no HEAD commit, so the phase has no base")

    root = pathlib.Path(repo)
    codes = worktree_snapshot.status_codes(root)
    dirty = {path: worktree_snapshot.file_hash(root, path) for path in sorted(codes)}
    record = {"head": head, "dirty": dirty}
    if script_utils.is_git_ignored(root / "docs" / "plans" / "probe"):
        record["plan_done"] = {
            path: sorted(done) for path, done, failures in ignored_plan_statuses(repo) if not failures
        }
    return record


def _copy_non_empty_str(record, checked, key):
    if key not in record:
        return
    value = record[key]
    if not isinstance(value, str) or not value:
        raise TypeError(f"{key} is not a non-empty string")
    checked[key] = value


def _checked_launch(launch):
    if not isinstance(launch, dict):
        raise TypeError("launch is not an object")
    session_id = launch.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        raise TypeError("launch.session_id is not a non-empty string")
    end = launch.get("end")
    if not script_utils.is_int(end):
        raise TypeError("launch.end is not an int")
    return {"session_id": session_id, "end": end}


def checked_record(record):
    """The head and dirty keys (plus optional plan_done, run_id, plan and launch) of a parsed record. A key of the
    wrong type raises TypeError."""
    if not isinstance(record["dirty"], dict):
        raise TypeError("dirty is not an object")
    checked = {"head": record["head"], "dirty": record["dirty"]}
    if "plan_done" in record:
        if not isinstance(record["plan_done"], dict):
            raise TypeError("plan_done is not an object")
        checked["plan_done"] = record["plan_done"]
    _copy_non_empty_str(record, checked, "run_id")
    _copy_non_empty_str(record, checked, "plan")
    if "launch" in record:
        checked["launch"] = _checked_launch(record["launch"])
    return checked


def current_fresh_launch_stamp(session_id, repo):
    """{"session_id", "end"} for the calling session's newest non-resume /code launch in `repo`, or None."""
    launch = code_launch_notes.newest_fresh_launch(session_id, repo)
    if launch is None:
        return None
    return {"session_id": session_id, "end": launch.end}


def _canonical_plan_path(raw_path):
    path = pathlib.Path(raw_path)
    try:
        candidate = plan_format.plan_file_of(path)
    except plan_format.PlanFormatError:
        candidate = path
    return str(candidate.resolve())


def stale_run_reason(kept, fresh_stamp, plan_path):
    """Why `kept` belongs to an older run and must be set aside on `--resume`, or None when `kept` still applies."""
    if kept is None:
        return None
    kept_plan = kept.get("plan")
    if plan_path is not None and kept_plan is not None:
        canonical_kept = _canonical_plan_path(kept_plan)
        if canonical_kept != plan_path:
            return f"the start record is for {kept_plan}, not {plan_path}"
    if fresh_stamp is None:
        return None
    saved_launch = kept.get("launch")
    if saved_launch is None:
        return "a fresh /code launch happened after the saved start record (which carries no launch stamp)"
    if saved_launch["session_id"] != fresh_stamp["session_id"]:
        return "a fresh /code launch happened in a different session than the saved start record"
    if saved_launch["end"] < fresh_stamp["end"]:
        return "a fresh /code launch happened after the saved start record"
    return None


def read_start_record(repo):
    """The start record on disk; None when there is no file. A record that does not parse, or holds a key of the wrong
    type, raises StartRecordError."""
    record_file = code_run_folder.phase_dir(repo, CALLER) / START_FILE
    if not record_file.is_file():
        return None

    try:
        return checked_record(json.loads(record_file.read_text()))
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as error:
        raise StartRecordError(
            f"{record_file}: {error!r}; expected {RECORD_SHAPE}. Re-run phase_start.py before the next coder dispatch."
        ) from error


def changed_dirty_files(repo, record):
    """The paths of `record["dirty"]` whose bytes now differ from the recorded hash. A deleted file counts as changed
    unless it was recorded as gone."""
    root = pathlib.Path(repo)
    return sorted(path for path, saved in record["dirty"].items() if worktree_snapshot.file_hash(root, path) != saved)


def own_tick_base(repo, kept_head):
    """The commit to compare against: `kept_head` with the branches merged in since folded in, so only this branch's
    own commits can tick a phase (a tick from an earlier merged-in parent can count on a notes page on which a merged-in
    parent conflicts with the base folded so far). A merge that cannot be folded in is reported on stderr and
    `kept_head` is used."""
    try:
        return merge_free_base.merge_free_base(repo, kept_head)
    except (merge_free_base.MergeConflictError, merge_free_base.MergeBaseGitError) as error:
        print(f"phase_start: merged-in commits were not left out of the tick check: {error}", file=sys.stderr)
        return kept_head


def changed_status_files(repo, base):
    """The `.md` files that gained or lost a `- [x]` line between `base` and HEAD; [] when none or git fails."""
    changed = script_utils.git_output(
        repo, "diff", "--name-only", "-G^[-*][[:space:]]+\\[[xX]\\]", base, "HEAD", "--", "*.md"
    )
    if not changed:
        return []
    return changed.splitlines()


def status_at(repo, commit, path):
    text = script_utils.git_output(repo, "show", f"{commit}:{path}")
    return done_phase_numbers(text) if text is not None else (set(), [])


def committed_ticks(repo, kept_head):
    """Exclude phases done at either base: a merge fold can replace a plan already ticked at kept_head."""
    base = own_tick_base(repo, kept_head)
    for path in changed_status_files(repo, base):
        newly_done, errors = status_at(repo, "HEAD", path)
        for commit in dict.fromkeys((base, kept_head)):
            prior, failures = status_at(repo, commit, path)
            newly_done.difference_update(prior)
            errors.extend(failures)
        yield path, newly_done, sorted(set(errors))


def ignored_ticks(repo, saved):
    if saved is not None:
        for path, done, failures in ignored_plan_statuses(repo):
            yield path, done.difference(saved.get(path, ())) if not failures else set(), failures


def first_tick_since(changes):
    """Read the whole source even after a tick: a partial parse cannot establish a new base."""
    first_tick = None
    parse_failed = False
    for path, newly_done, errors in changes:
        for line, detail in errors:
            print(f"phase_start: {path}:{line}: {detail}", file=sys.stderr)
            parse_failed = True
        if newly_done and first_tick is None:
            first_tick = path, min(newly_done)
    return None if parse_failed else first_tick


def resume_base(repo, kept):
    """The phase base of a resume: the kept record's head when it is an ancestor of HEAD and no phase was ticked since;
    else None."""
    if kept is None:
        print("phase_start: no start record to resume from; the phase base is HEAD.", file=sys.stderr)
        return None
    if not script_utils.is_ancestor(repo, kept["head"], "HEAD"):
        print(
            f"phase_start: the start record's head {kept['head']} is not an ancestor of HEAD; the phase base is HEAD.",
            file=sys.stderr,
        )
        return None

    ticked = first_tick_since(committed_ticks(repo, kept["head"])) or first_tick_since(
        ignored_ticks(repo, kept.get("plan_done"))
    )
    if ticked is not None:
        markdown_path, number = ticked
        print(
            f"phase_start: phase {number} of {markdown_path} was ticked since the start record; starting a new "
            "record at HEAD",
            file=sys.stderr,
        )
        return None
    return kept["head"]


def other_run_refusal(run_folder):
    """The refusal text when this repo's run folder holds no stop of its own (no stop.md, and no stop.prev.md newer
    than the session's recorded stop) and that recorded stop is in another run folder; None otherwise. Fail-open: no
    session id or no record resumes as before."""
    if (run_folder / stop_file_names.STOP_FILE).is_file():
        return None

    recorded = code_stop_record.last_stop(os.environ.get("CLAUDE_CODE_SESSION_ID"))
    if recorded is None:
        return None
    previous_stop = run_folder / stop_file_names.PREVIOUS_STOP_FILE
    if previous_stop.is_file() and previous_stop.stat().st_mtime > recorded["time"]:
        return None
    if pathlib.Path(recorded["runFolder"]).resolve() == run_folder.resolve():
        return None
    resume_line = recorded["goOn"] or f"/code resume {recorded['repoTop']}"
    return (
        f"phase_start: --resume found no stop in {run_folder}, and this session's last stop is in "
        f"{recorded['runFolder']}. Resume that run from its repo: {resume_line}"
    )


def write_record(repo, record):
    folder = code_run_folder.phase_dir(repo, CALLER)
    folder.mkdir(exist_ok=True)
    script_utils.write_text_atomically(folder / START_FILE, json.dumps(record, indent=2) + "\n")


def record_resume_or_exit(run_folder, repo):
    """Writes resume.json after the start record. A git fault there removes any stale resume.json (it would hold an
    older head and tree) and exits non-zero naming what was written, with no base printed."""
    try:
        resume_review_gate.record_resume(run_folder, repo)
    except script_utils.GitCallError as error:
        resume_review_gate.clear_resume(run_folder)
        sys.exit(
            f"phase_start: the start record was written, but {run_folder / resume_review_gate.RESUME_FILE} was "
            f"not written, and any older one was removed ({error}). Fix the git fault and re-run "
            f"`phase_start.py --resume`; the resume has no review check until then."
        )


def derived_name_match(reports_to):
    """The live registry row whose derived name may be the ListAgents name `reports_to`: a row with nameSource
    `derived` whose cwd folder name plus a dash and two hex characters is `reports_to` (the registry stores another
    suffix than ListAgents shows). None when no row fits."""
    for row in session_registry.live_session_rows():
        cwd = row.get("cwd")
        if row.get("nameSource") != "derived" or not isinstance(cwd, str) or not cwd:
            continue
        if re.fullmatch(re.escape(pathlib.Path(cwd).name) + "-[0-9a-f]{2}", reports_to):
            return row
    return None


def report_to_refusal(repo):
    """The stop text when this repo is a lane worktree whose lane file names a report-to session that no live
    registry row carries, listing the live names; None when it is live, the lane names none, the repo is no lane, or
    the lane file cannot be read (a note goes to stderr: the check never blocks on what it cannot read)."""
    try:
        lane = lane_entries.entry_containing(repo)
    except (lane_entries.LaneFileError, OSError) as error:
        print(f"phase_start: report-to session not checked: {error}", file=sys.stderr)
        return None
    if lane is None or not lane["reports_to"]:
        return None
    rows = session_registry.live_session_rows()
    if lane["reports_to"] in session_registry.live_names(rows):
        return None
    if derived_name_match(lane["reports_to"]) is not None:
        print(
            f"phase_start: report-to session {lane['reports_to']} matches a live auto-named session, so it is "
            "taken as live",
            file=sys.stderr,
        )
        return None
    reports_to = lane["reports_to"]
    own_session_id = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    orchestrator_id = lane.get("orchestrator")
    renamed_to = session_registry.live_owner_label(orchestrator_id) if orchestrator_id else None
    if renamed_to is None:
        what_happened = f"has ended (it was named {reports_to})"
        target = "<session name or id>"
    else:
        what_happened = f"was renamed {reports_to} -> {renamed_to}"
        target = orchestrator_id

    live_labels = {}
    other_labels = []
    for row in session_registry.identified_session_rows():
        label = session_registry.holder_label(row)
        if row["sessionId"] == own_session_id:
            live_labels[row["sessionId"]] = f"{label} (this lane's own session)"
            continue
        live_labels[row["sessionId"]] = label
        other_labels.append(label)
    listed = ", ".join(sorted(live_labels.values())) or "none"

    if not other_labels:
        next_step = "No live session other than this lane exists: start or resume the orchestrating session first."
    else:
        next_step = (
            "Ask the user in this pane to pick a live session other than this lane, then run "
            f"`python3 ~/.claude/scripts/tools/lanes.py set-orchestrator {lane['name']} {target}` "
            "and send every ask and the result to that session."
        )
    return f"phase_start: the lane's orchestrating session {what_happened}. Live sessions: {listed}. {next_step}"


def parse_phase_start_args(argv):
    parser = argparse.ArgumentParser(
        allow_abbrev=False,
        usage="%(prog)s [--new-run | --resume] [--phase PLAN N] [--note TEXT | --note-stdin | --note-from-launch]",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--new-run", action="store_true")
    mode.add_argument("--resume", action="store_true")
    parser.add_argument("--phase", nargs=2, metavar=("PLAN", "N"))
    note_group = parser.add_mutually_exclusive_group()
    note_group.add_argument("--note")
    note_group.add_argument("--note-stdin", action="store_true")
    note_group.add_argument("--note-from-launch", action="store_true")
    return parser.parse_args(argv)


def save_run_note(run_folder, raw_note, is_new_run, run_id):
    if raw_note is None:
        return
    cleaned = raw_note.rstrip("\r\n")
    if not cleaned:
        return
    notes_path = run_folder / stop_file_names.RUN_NOTES_FILE
    if is_new_run or not notes_path.is_file():
        script_utils.write_text_atomically(notes_path, cleaned + "\n")
        run_notes_owner.stamp_notes(run_folder, run_id)
        return
    existing = notes_path.read_text(encoding="utf-8").rstrip("\r\n")
    merged = f"{existing}\n{cleaned}\n" if existing else f"{cleaned}\n"
    script_utils.write_text_atomically(notes_path, merged)
    run_notes_owner.stamp_notes(run_folder, run_id)


def set_aside_foreign_notes(run_folder, run_id, had_stop):
    """Move run-notes.txt aside unless it is stamped with this run's id, so it is never appended to or read as this
    run's. Drops the stamp when no notes are left. When the move fails and the start moved a stop.md aside
    (`had_stop`), the stop is put back before the exit."""
    notes_name = stop_file_names.RUN_NOTES_FILE
    notes_path = run_folder / notes_name
    stamped_id = run_notes_owner.notes_run_id(run_folder)
    if notes_path.is_file() and stamped_id != run_id:
        script_utils.move_aside(run_folder, notes_name, stop_file_names.PREVIOUS_RUN_NOTES_FILE, CALLER)
        if notes_path.exists():
            if had_stop:
                script_utils.move_aside(
                    run_folder, stop_file_names.PREVIOUS_STOP_FILE, stop_file_names.STOP_FILE, CALLER
                )
            sys.exit(f"phase_start: an earlier run's notes are still in {run_folder}. Resolve the move failure.")
    if not notes_path.exists():
        (run_folder / run_notes_owner.NOTES_ID_FILE).unlink(missing_ok=True)


def launch_note_or_exit(args, session_id, repo):
    """Under --note-from-launch, the notes of the calling session's launch; exits non-zero before any write when
    they cannot be read. None without the flag."""
    if not args.note_from_launch:
        return None
    try:
        return code_launch_notes.notes_from_launch(session_id, repo)
    except code_launch_notes.LaunchNotesError as error:
        sys.exit(f"phase_start: --note-from-launch: {error}. Nothing was written.")


def retire_previous_run(folder, new_run, resume):
    """Move a stop.md aside; True when there was one."""
    stop, previous = stop_file_names.STOP_FILE, stop_file_names.PREVIOUS_STOP_FILE
    had_stop = (folder / stop).is_file()
    script_utils.move_aside(folder, stop, previous, CALLER)
    if (new_run or resume) and (folder / stop).exists():
        sys.exit(f"phase_start: earlier stop still in {folder}. Resolve the move failure before starting.")
    return had_stop


def prepare_run_folder(repo, is_new_run, is_resume, fresh_stamp, plan_path):
    if is_new_run or is_resume:
        refusal = report_to_refusal(repo)
        if refusal is not None:
            sys.exit(refusal)

    run_folder = code_run_folder.phase_dir(repo, CALLER)
    kept = None
    stale_reason = None
    if is_resume:
        refusal = other_run_refusal(run_folder)
        if refusal is not None:
            sys.exit(refusal)
        kept = read_kept_record(repo)
        stale_reason = stale_run_reason(kept, fresh_stamp, plan_path)
        if stale_reason is None and resume_review_gate.repeat_stop_unchanged(run_folder, repo):
            stop_text = (run_folder / stop_file_names.STOP_FILE).read_text()
            print(stop_text)
            sys.exit(REPEAT_STOP_EXIT)

    try:
        record = start_record(repo)
    except StartRecordError as error:
        sys.exit(f"phase_start: {error}")

    had_stop = retire_previous_run(run_folder, is_new_run, is_resume)
    script_utils.move_aside(run_folder, code_run_names.HANDOFF_FILE, code_run_names.PREVIOUS_HANDOFF_FILE, CALLER)
    script_utils.move_aside(run_folder, stop_file_names.LOOP_DIR_FILE, stop_file_names.PREVIOUS_LOOP_DIR_FILE, CALLER)
    script_utils.move_aside(run_folder, code_run_names.SCOPE_FILE, code_run_names.PREVIOUS_SCOPE_FILE, CALLER)
    script_utils.move_aside(
        run_folder, code_run_names.CLOSE_RECAP_FILE, code_run_names.PREVIOUS_CLOSE_RECAP_FILE, CALLER
    )
    if not is_resume:
        resume_review_gate.clear_resume(run_folder)
        kept = read_kept_record(repo)
    return run_folder, record, had_stop, kept, stale_reason


def read_kept_record(repo):
    try:
        return read_start_record(repo)
    except StartRecordError as error:
        print(f"phase_start: replacing the bad start record: {error}", file=sys.stderr)
        return None


def _plan_arg_path(phase_args):
    if not phase_args:
        return None
    return _canonical_plan_path(phase_args[0])


def _invalidate_stale_kept(kept, is_resume, stale_reason):
    if not is_resume or stale_reason is None:
        return kept
    print(
        f"phase_start: {stale_reason}; setting aside the older start record and notes; the phase base is HEAD.",
        file=sys.stderr,
    )
    return None


def _inherited_record(kept, is_new_run):
    if is_new_run:
        return None
    return kept


def _record_metadata(inherited_kept, fresh_stamp, plan_path):
    kept_launch = inherited_kept.get("launch") if inherited_kept is not None else None
    kept_plan = inherited_kept.get("plan") if inherited_kept is not None else None
    launch_stamp = fresh_stamp if fresh_stamp is not None else kept_launch
    record_plan = plan_path if plan_path is not None else kept_plan
    return launch_stamp, record_plan


def _record_with_meta(base_record, run_id, launch_stamp, plan_path):
    built = {**base_record, "run_id": run_id}
    if launch_stamp is not None:
        built["launch"] = launch_stamp
    if plan_path is not None:
        built["plan"] = plan_path
    return built


def _needs_kept_backfill(kept, kept_id, record_plan):
    if kept is None:
        return False
    return kept_id is None or (kept.get("plan") is None and record_plan is not None)


def _resume_base_if_current(repo, kept, is_resume, stale_reason):
    if not is_resume or stale_reason is not None:
        return None
    return resume_base(repo, kept)


def _write_phase_binding(run_folder, phase_args, base):
    phase_file = run_folder / "phase.json"
    phase_file.unlink(missing_ok=True)
    (run_folder / "after-coder.json").unlink(missing_ok=True)
    if not phase_args:
        return
    plan, phase = phase_args
    resolved_plan = str(pathlib.Path(plan).resolve())
    script_utils.write_json_atomically(phase_file, {"plan": resolved_plan, "phase": phase, "base": base})


def _resolve_note(args, launch_note):
    if args.note_from_launch:
        return launch_note
    if args.note_stdin:
        return sys.stdin.read()
    return args.note


def _fork_checkout(plan_path):
    plan_file = pathlib.Path(plan_path)
    owner = plan_format.repo_root_for_plan(plan_file)
    if owner is None:
        existing_parent = pathlib.Path(script_utils.nearest_existing_folder(plan_file.parent))
        owner = plan_format.repo_root_for_plan(existing_parent / plan_file.name)
    return owner.resolve() if owner is not None else None


def _live_same_session_forks(transcript, checkout, process_start):
    live_ids = []
    for agent_id, fork_plan in code_fork_runs.code_forks(transcript):
        fork_transcript = script_utils.subagent_transcript_path(transcript, agent_id)
        if not code_fork_runs.fork_is_running(fork_transcript, process_start):
            continue
        if code_fork_runs.fork_running_phase_start(fork_transcript):
            continue
        if _fork_checkout(fork_plan) == checkout:
            live_ids.append(agent_id)
    return live_ids


def same_session_fork_refusal(repo, session_id):
    """Refusal text when the newest /code launch for `repo` is typed and an earlier Skill(/code) fork of this session
    still runs on `repo`, else None. Fail-open on missing session, transcript, process start, or OSError."""
    if not session_id:
        return None
    transcript = session_registry.session_transcript(session_id)
    process_start = session_registry.process_start_epoch(session_id)
    if transcript is None or process_start is None:
        return None
    try:
        if not code_launch_notes.newest_launch_is_typed(transcript, repo):
            return None
        live_ids = _live_same_session_forks(transcript, repo.resolve(), process_start)
    except OSError as error:
        print(f"phase_start: same-session fork check skipped: {error}", file=sys.stderr)
        return None
    if not live_ids:
        return None
    joined = ", ".join(dict.fromkeys(live_ids))
    return (
        f"{CALLER}: another /code fork of this session ({joined}) is already live on checkout {repo}. "
        "Send it feedback with SendMessage to that agent id, or stop it before starting a second run."
    )


def main():
    args = parse_phase_start_args(sys.argv[1:])
    is_new_run, is_resume = args.new_run, args.resume

    repo = script_utils.repo_root(pathlib.Path.cwd())
    if repo is None:
        sys.exit(f"phase_start: {pathlib.Path.cwd()} is not inside a git work tree")

    own_session_id = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    launch_note = launch_note_or_exit(args, own_session_id, repo)
    holder_refusal = session_registry.checkout_holder_refusal(repo, own_session_id, CALLER)
    if holder_refusal is not None:
        sys.exit(holder_refusal)
    fork_refusal = same_session_fork_refusal(repo, own_session_id)
    if fork_refusal is not None:
        sys.exit(fork_refusal)

    plan_path = _plan_arg_path(args.phase)
    fresh_stamp = current_fresh_launch_stamp(own_session_id, repo)
    run_folder, record, had_stop, kept, stale_reason = prepare_run_folder(
        repo, is_new_run, is_resume, fresh_stamp, plan_path
    )

    kept = _invalidate_stale_kept(kept, is_resume, stale_reason)
    inherited = _inherited_record(kept, is_new_run)
    kept_id = inherited.get("run_id") if inherited is not None else None
    run_id = kept_id or uuid.uuid4().hex
    launch_stamp, record_plan = _record_metadata(inherited, fresh_stamp, plan_path)

    resumed_base = _resume_base_if_current(repo, kept, is_resume, stale_reason)
    same_run = inherited is not None and inherited["head"] == record["head"]
    keeps_record = same_run or resumed_base is not None
    base = resumed_base
    if base is None:
        base = record["head"]
        if not same_run:
            next_record = _record_with_meta(record, run_id, launch_stamp, record_plan)
            write_record(repo, next_record)
    if keeps_record and _needs_kept_backfill(kept, kept_id, record_plan):
        preserved_launch = kept.get("launch") or launch_stamp
        stamped_kept = _record_with_meta(kept, run_id, preserved_launch, record_plan)
        write_record(repo, stamped_kept)
    set_aside_foreign_notes(run_folder, run_id, had_stop)
    if kept_id is None:
        script_utils.move_aside(run_folder, code_run_names.RULINGS_FILE, code_run_names.PREVIOUS_RULINGS_FILE, CALLER)
    if is_resume:
        record_resume_or_exit(run_folder, repo)
    _write_phase_binding(run_folder, args.phase, base)
    script_utils.write_text_atomically(run_folder / code_run_names.PHASE_BASE_FILE, base + "\n")
    raw_note = _resolve_note(args, launch_note)
    save_run_note(run_folder, raw_note, is_new_run, run_id)
    print(base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
