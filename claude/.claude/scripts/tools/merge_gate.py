"""Usage: merge_gate.py <lane worktree> [--base master] [--remote origin] [--local-tests]
       merge_gate.py --help

Lands a lane when every check passes. A GitHub issue PR uses the repository's approved path for the tested head
and is confirmed merged before branch cleanup. If confirmation is unavailable after publication,
exit 1 without cleanup or syncing main. Rerun after GitHub confirms the merge; an already-merged PR skips the
lane pull and credit checks.
The gate checkout is the top of the
repo that holds this script; <main> is the main checkout of the lane's repo, read from the lane's git common dir.
Steps, in order:
  1. The script's repo must not be a linked worktree, and no file the gate runs (this file, every module it imports
     from the scripts folder, repo-name, rule-anchors.sh, .githooks/change-file-check) may be untracked at HEAD or have
     local changes in the gate checkout; else the run stops.
  2. The lane must be inside a git work tree other than <main>, clean, and have no running review.
     Main preflight runs before the lane pull or resumed cleanup. Only verified agent-evals PRs may overlap local
     edits in <main> on <base>; only verified agent-toolkit PRs may land with <main> detached.
  3. `git pull --rebase=merges --no-autostash` runs on `<lane>`, so commits pushed to the lane's upstream are read
     by the checks below.
  4. The saved merge-base review credit of the lane (lib/review_credit.py) is read once, before any merge.
  5. land_lane's steps run (see land_lane.py), with these checks between the merge and the test result, on every pass
     (the protected set and the diff are read again after a rejected push). When <remote>/<base> already holds the
     lane HEAD, nothing is landed. Each check reports a result unless a git or tool call cannot run. Only the verified
     github.com/bcorey85/agent-evals remote may omit settings.json at the base and skip bundle validation:
       excluded       no changed path is protected: a landing script (merge_gate.py, push_branch.py ...),
                      settings.json, a PreToolUse hook that settings.json registers, a git hook or CI file
                      (new ones included) or a file one names, all as committed at <remote>/<base>; or a
                      scripts CLAUDE.md edit beyond owner lines
       verify-branch  a review credit is recorded for this tree, measured from a commit
                      <remote>/<base> holds
       change-file    a toolkit change adds or edits a docs/changes/notes file (.githooks/change-file-check)
       kind-fields    `build_changes.py --check` passes on docs/changes (passes without running in agent-evals)
       rule-meter     any rule-prose diff carries rule-meter on/off counts in its change note's Result (or is a
                      kind: fix wiring edit, names a procedure rule's proof run in `proof`, or records a verified
                      move), and the note names each repo path, backticked, in its `## Change` section. A verified
                      move is the only change under claude/.claude: a byte-identical 100644 file renamed within the
                      flat rules folder. Its only frontmatter is `paths:` with a two-space-indented list of
                      double-quoted globs. It has a nonempty body and no `@` anywhere. Neither basename is referenced
                      by committed runtime files or symlink targets. One user-rule note names both paths and records
                      the exact dated `asked` and `unmeasured` reason, with no duplicate frontmatter keys.
       rule-texts     a rule-prose diff strands no rule-meter scenario that <remote>/<base> does not already strand;
                      a crashed or incompatible check fails, a missing agent-evals passes with a note
       rule-anchors   `rule-anchors.sh check` passes in the lane
       collapse       no file the branch grows by net lines is over its line limit or has 5 fix commits in 90 days
                      (file_growth.py, fix_churn.py), unless a queue issue of the lane is a hotfix; a collapse issue
                      for each such file is opened or updated first, and a queue that cannot be reached fails
       settled        no component a change note lists has a newest finding of disposition HOLD or a newest settled
                      finding of kind avoid, unless a note
                      for it records a user ruling dated after that finding in `asked` or cites a newer finding
                      in `proof` (settled_ruling.py; the component pages are rebuilt first; a component with no
                      finding passes, a failed build or read fails)
     When any check fails the test result is not asked for and nothing is pushed to <base>.
  6. The test result comes from land_lane.tests_pass: a green script-tests GitHub run on the exact merged commit (a
     failed run the first read finds already finished gets its failed jobs rerun once; the new attempt must end
     green); with --local-tests (hotfix lanes only) the local suite stands in for that run, as in land_lane.py.
  7. Fetch and fast-forward <main> without autostash or overwriting ignored files. After a confirmed PR merge,
     require <main> to be clean, on <base> and tracking the verified remote base before and after fetching;
     a skipped or failed sync warns and exits 0. The direct push path uses <main>'s configured upstream.
Exit codes: 0 landed (or nothing to land), 1 failed, 2 bad arguments (this text on stderr), 3 only the user can go on
(`excluded` failed: the output names the land_lane.py command the session runs; or the GitHub run cannot be started:
the output has its own `user:` line, which says to start the run by hand on the lane branch), 4 landed but the finish
lock or the main sync after a direct push failed. Every stop except 0, 2 and 4 ends with
`rerun: <command>`. Every line the gate itself prints starts with `merge_gate: `; land_lane's preflight names, a local
suite's log tail and the Git sync output are passed through."""

import argparse
import contextlib
import os
import pathlib
import re
import shlex
import sys
from functools import partial
from typing import NamedTuple

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR.parent / "lib"), str(TOOLS_DIR), str(TOOLS_DIR.parent / "code")]
import collapse_queue
import file_growth
import file_lock
import fix_churn
import git_calls
import git_raw_diff
import iso_time
import land_lane
import merge_gate_paths
import merge_gate_state
import review_credit
import reviewed_tree
import rule_text_check
import script_utils
import settled_ruling
from change_note import DuplicateChangeNoteFieldError, parse_change_note

EXIT_LANDED = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_USER = 3
EXIT_PULL_FAILED = 4

EXCLUDED = "excluded"
VERIFY_BRANCH = "verify-branch"
CHANGE_FILE = "change-file"
KIND_FIELDS = "kind-fields"
RULE_METER = "rule-meter"
RULE_TEXTS = "rule-texts"
RULE_ANCHORS = "rule-anchors"
COLLAPSE = "collapse"
SETTLED = "settled"
USER_CHECKS = (EXCLUDED,)

PREFIX = "merge_gate: "
CHANGE_FILE_CHECK = ".githooks/change-file-check"
RULE_ANCHORS_RELATIVE = f"{merge_gate_paths.SCRIPTS_RELATIVE}/tools/rule-anchors.sh"
COLLAPSE_NOT_HOTFIX_DETAIL = (
    "land it as a hotfix (a queue issue of the lane needs the hotfix label) or delete more than the branch adds in "
    "that file"
)
SETTLED_RULING_DETAIL = (
    "the change note's `asked` needs a user ruling dated after that finding, or its `proof` a newer finding"
)
RUN_CLOSE_BRANCH = "run /close-branch or review_driver.py --base <base>"
NO_CREDIT_DETAIL = f"no branch review is logged for this tree; {RUN_CLOSE_BRANCH}"
RULE_METER_DETAIL = (
    "a rule edit needs meter evidence in its change note's Result section (on/off counts), "
    "or a procedure rule's proof run in `proof`, or a verified user-approved scoped rule move. The note must name "
    "each edited rule file by its exact repo path, in backticks, in its `## Change` section"
)
CHANGE_NOTE_PATTERN = re.compile(r"^docs/changes/notes/20[^/]*\.md$")
RATIO_PATTERN = re.compile(r"\b(\d+)\s*(?:of|/)\s*(\d+)\b", re.IGNORECASE)
VERDICT_PATTERN = re.compile(r"\b(COMPLIED|VIOLATED)\b")
ARM_ON_PATTERN = re.compile(r"\b(on|with the rule|new text|rule[- ]on)\b", re.IGNORECASE)
ARM_OFF_PATTERN = re.compile(r"\b(off|without(?: it| the rule)?|master'?s|rule[- ]off)\b", re.IGNORECASE)
METER_WORD_PATTERN = re.compile(r"\brule[- ]meter\b", re.IGNORECASE)
BACKTICKED_PATTERN = re.compile(r"`([^`\n]+)`")
SCOPED_RULE_PATH = re.compile(rf"{re.escape(merge_gate_paths.CLAUDE_RUNTIME)}/rules/[a-z][a-z0-9]*(?:-[a-z0-9]+)*\.md")
SCOPED_RULE_FRONTMATTER = re.compile(r'paths:(?:\n  - "[^"\s\\]+")+')
RULE_MOVE_UNMEASURED = "The rule meter cannot distinguish identical rule text loaded in the same scope."
RULE_MOVE_APPROVAL = " User approved moving {old_path} to {new_path}"


class NothingToLandError(Exception):
    """<remote>/<base> already holds the lane HEAD; the message is the line to print."""


class GateFailed(land_lane.LandError):
    """One or more static checks failed and were printed already. `user_checks` names the failed checks that are a
    stop the gate does not clear; `to_user` is True when there are any."""

    def __init__(self, message, user_checks=()):
        super().__init__(message, to_user=bool(user_checks))
        self.user_checks = list(user_checks)


class CheckResult(NamedTuple):
    name: str
    details: list

    @property
    def passed(self):
        return not self.details


def say(text):
    for line in text.splitlines():
        print(f"{PREFIX}{line}")


def print_check(result):
    if result.passed:
        say(f"check {result.name}: pass")
        return
    say(f"check {result.name}: FAIL")
    for detail in result.details:
        say(f"  {detail}")


def run_tool(argv, cwd, stdin=None, env=None):
    """The finished command; one that cannot start stops the run as a git-step failure."""
    return script_utils.run_or_raise(argv, land_lane.GitStepError, cwd=cwd, stdin=stdin, env=env)


def read_diff(lane, base_ref, head):
    """Return the raw diff entries between `base_ref` and `head`."""
    raw = land_lane.land_git(lane, "diff", "--raw", "-z", "--no-abbrev", "--no-renames", base_ref, head).stdout
    try:
        return git_raw_diff.raw_entries(raw)
    except git_raw_diff.RawDiffError as error:
        raise land_lane.GitStepError(str(error)) from error


def diff_entry_paths(entries):
    """The sorted old and new paths of the diff entries."""
    return sorted({path for entry in entries for path in entry.paths})


def commits_after_credit(lane, base_ref, credited_head, head):
    """True when the commit to push holds a commit of its own that the credited lane HEAD does not: the credit is for
    the credited head, not for work made after it."""
    if not script_utils.is_ancestor(lane, credited_head, head):
        return True
    later = land_lane.land_git_text(lane, "rev-list", "--no-merges", f"{credited_head}..{head}", f"^{base_ref}")
    return bool(later)


def read_branch_credit(lane):
    """The saved merge-base review credit of the lane."""
    return review_credit.check_credit(lane)


def check_excluded(lane, base_ref, entries, *, require_settings):
    def blob_text(sha):
        return land_lane.land_git(lane, "cat-file", "blob", sha).stdout

    try:
        protected = merge_gate_paths.protected_paths(lane, base_ref, require_settings=require_settings)
    except merge_gate_paths.MergeGatePathsError as error:
        return CheckResult(EXCLUDED, str(error).splitlines())
    found = merge_gate_paths.excluded_entries(entries, protected, blob_text)
    return CheckResult(EXCLUDED, [f"{path}: {reason}" for path, reason in found])


def check_verify_branch(credit, credited_head, lane, base_ref, head):
    if credit.status != review_credit.CREDIT_MATCHED:
        return CheckResult(VERIFY_BRANCH, [NO_CREDIT_DETAIL])
    merge_base = credit.record.get("merge_base")
    if not merge_base:
        return CheckResult(VERIFY_BRANCH, ["the saved review names no base it was measured from; " + RUN_CLOSE_BRANCH])
    if not script_utils.is_ancestor(lane, merge_base, base_ref):
        return CheckResult(
            VERIFY_BRANCH,
            [f"the review was measured from {merge_base}, which {base_ref} does not contain; {RUN_CLOSE_BRANCH}"],
        )
    if commits_after_credit(lane, base_ref, credited_head, head):
        return CheckResult(VERIFY_BRANCH, [NO_CREDIT_DETAIL])
    return CheckResult(VERIFY_BRANCH, [])


def check_change_file(lane, gate_checkout, base_ref, head):
    stream = land_lane.land_git(lane, "diff", "--name-status", "-z", "--no-renames", base_ref, head).stdout
    finished = run_tool(["bash", str(gate_checkout / CHANGE_FILE_CHECK)], lane, stdin=stream)
    if finished.returncode == 0:
        return CheckResult(CHANGE_FILE, [])
    stderr = finished.stderr.strip()
    if finished.returncode == 1:
        return CheckResult(CHANGE_FILE, stderr.splitlines() or ["change-file-check exited 1"])
    return CheckResult(CHANGE_FILE, [f"malformed diff stream: {stderr}"])


def check_kind_fields(lane):
    root = pathlib.Path(lane) / "docs" / "changes"
    try:
        finished = script_utils.run_agent_evals(
            "build_changes.py", ["--check", "--root", str(root)], land_lane.GitStepError, lane
        )
    except FileNotFoundError as error:
        return CheckResult(KIND_FIELDS, [f"not checked: {error}"])
    if finished.returncode == 0:
        return CheckResult(KIND_FIELDS, [])
    tail = script_utils.output_lines(finished)[-script_utils.OUTPUT_TAIL_LINES :]
    return CheckResult(KIND_FIELDS, tail or [f"build_changes.py exited {finished.returncode}"])


def paths_named_in_change(note):
    """The backticked words of a note's Change section, which is where a note names the files it changes."""
    return set(BACKTICKED_PATTERN.findall(note.change))


def names_procedure_proof_run(meta):
    """True when a note's `proof` names a real run, which is how a procedure rule is proved. A structured or open
    note's `proof` holds meter finding stems, so it never stands in for the run."""
    if meta.get("kind") in ("structured", "open"):
        return False
    proof = meta.get("proof")
    return isinstance(proof, list) and bool(proof) and all(isinstance(item, str) and item.strip() for item in proof)


def note_has_rule_meter_evidence(note):
    """True when a change note is a non-rule `fix` wiring edit, names a procedure proof run, or carries valid
    rule-meter counts in Result."""
    meta, result = note.meta, note.result
    if meta.get("kind") == "fix":
        return True
    if names_procedure_proof_run(meta):
        return True
    if not result:
        return False
    ratios = [
        (int(num), int(den)) for num, den in RATIO_PATTERN.findall(result) if int(den) >= 1 and int(num) <= int(den)
    ]
    verdicts = VERDICT_PATTERN.findall(result)
    if len(ratios) < 2 and len(verdicts) < 2:
        return False
    evidence = meta.get("evidence", [])
    if not isinstance(evidence, list):
        return False
    evidence_names_meter = any(isinstance(item, str) and METER_WORD_PATTERN.search(item) for item in evidence)
    names_both_arms = bool(ARM_ON_PATTERN.search(result) and ARM_OFF_PATTERN.search(result))
    return evidence_names_meter or names_both_arms


def changed_note_entries(entries):
    """Raw diff entries that add or modify a change note under docs/changes/notes/20*.md."""
    return [
        entry
        for entry in entries
        if entry.status in ("A", "M") and any(CHANGE_NOTE_PATTERN.match(path) for path in entry.paths)
    ]


def scoped_rule_move_pair(entries, prose):
    """The deleted and added entries of an isolated, same-blob rule move, or None."""
    paths = diff_entry_paths(entries)
    runtime = merge_gate_paths.CLAUDE_RUNTIME
    runtime_paths = {path for path in paths if path == runtime or path.startswith(f"{runtime}/")}
    if len(prose) != 2 or set(prose) != runtime_paths or not all(SCOPED_RULE_PATH.fullmatch(path) for path in prose):
        return None
    by_status = {entry.status: entry for entry in entries if entry.path in prose}
    if by_status.keys() != {"D", "A"}:
        return None
    removed, added = by_status["D"], by_status["A"]
    if removed.old_mode != "100644" or added.new_mode != "100644" or removed.old_sha != added.new_sha:
        return None
    return removed, added


def note_approves_rule_move(note, old_path, new_path):
    """True when one user-rule note names and explicitly approves this move; invalid dates raise."""
    meta = note.meta
    if meta.get("kind") != "user-rule" or meta.get("unmeasured") != RULE_MOVE_UNMEASURED:
        return False
    if not {old_path, new_path} <= paths_named_in_change(note):
        return False
    asked = meta.get("asked")
    match = settled_ruling.ASKED_DATE_PATTERN.match(asked) if isinstance(asked, str) else None
    approval = RULE_MOVE_APPROVAL.format(old_path=old_path, new_path=new_path)
    if match is None or match.group(2) is not None or asked[match.end() :] != approval:
        return False
    iso_time.parse_iso_timestamp(match.group(1))
    return True


def is_import_free_scoped_rule(lane, blob_sha):
    """Recognize only the shipped path-list layout and nonempty text without possible @ imports."""
    text = land_lane.land_git(lane, "cat-file", "blob", blob_sha).stdout.replace("\r\n", "\n")
    if any(marker in text for marker in ("@", "\0", "\ufffd")):
        return False
    frontmatter = script_utils.FRONTMATTER.match(text)
    if frontmatter is None or not SCOPED_RULE_FRONTMATTER.fullmatch(frontmatter.group(1)):
        return False
    return bool(text[frontmatter.end() :].strip())


def runtime_symlink_references_rule_move(lane, head, pattern):
    """Search committed symlink targets, which git grep does not read."""
    tree = land_lane.land_git(lane, "ls-tree", "-rz", head, "--", merge_gate_paths.CLAUDE_RUNTIME)
    if tree.stderr or (tree.stdout and not tree.stdout.endswith("\0")):
        raise land_lane.GitStepError(f"invalid runtime tree at {head}: {tree.stderr.strip() or 'incomplete listing'}")
    for record in tree.stdout.split("\0")[:-1]:
        header, separator, path = record.partition("\t")
        fields = header.split()
        if not separator or not path or len(fields) != 3:
            raise land_lane.GitStepError(f"malformed runtime tree entry at {head}: {record!r}")
        mode, _kind, blob = fields
        if mode == reviewed_tree.SYMLINK_MODE:
            target = land_lane.land_git(lane, "cat-file", "blob", blob).stdout
            if re.search(pattern, target, re.IGNORECASE | re.ASCII):
                return True
    return False


def runtime_references_rule_move(lane, head, old_path, new_path):
    """Check for either basename in committed runtime files and symlink targets."""
    old_stem = pathlib.PurePosixPath(old_path).stem
    new_stem = pathlib.PurePosixPath(new_path).stem
    pattern = rf"(^|[^a-z0-9_.-])({old_stem}|{new_stem})[.]md($|[^a-z0-9_-])"
    runtime = merge_gate_paths.CLAUDE_RUNTIME
    result = land_lane.land_git(lane, "grep", "-qEi", pattern, head, "--", runtime, check=False)
    if result.returncode not in (0, 1) or result.stderr:
        summary = f"git grep exited {result.returncode} at {head}"
        raise land_lane.GitStepError(f"cannot check runtime rule references ({summary}): {result.stderr.strip()}")
    return result.returncode == 0 or runtime_symlink_references_rule_move(lane, head, pattern)


def check_rule_meter(lane, entries, paths, *, head="HEAD"):
    prose = merge_gate_paths.rule_prose_paths(paths)
    if not prose:
        return CheckResult(RULE_METER, [])
    pair = scoped_rule_move_pair(entries, prose)
    move_approved = False
    approval_problems = []
    covered = set()
    for entry in changed_note_entries(entries):
        text = land_lane.land_git(lane, "cat-file", "blob", entry.new_sha).stdout
        note = parse_change_note(text)
        if note_has_rule_meter_evidence(note):
            covered |= paths_named_in_change(note)
        elif pair is not None and not move_approved:
            removed, added = pair
            try:
                if note_approves_rule_move(note, removed.path, added.path):
                    parse_change_note(text, reject_duplicate_fields=True)
                    move_approved = True
            except (DuplicateChangeNoteFieldError, iso_time.IsoTimestampError) as error:
                approval_problems.append(f"{entry.path}: invalid move approval ({error})")
    uncovered = [path for path in prose if path not in covered]
    if not uncovered:
        return CheckResult(RULE_METER, [])
    if pair is not None and move_approved:
        removed, added = pair
        if is_import_free_scoped_rule(lane, added.new_sha) and not runtime_references_rule_move(
            lane, head, removed.path, added.path
        ):
            return CheckResult(RULE_METER, [])
    return CheckResult(RULE_METER, [*uncovered, *approval_problems, RULE_METER_DETAIL])


def check_rule_anchors(lane, gate_checkout):
    environment = {name: value for name, value in os.environ.items() if name != "RULE_ANCHORS"}
    finished = run_tool([str(gate_checkout / RULE_ANCHORS_RELATIVE), "check"], lane, env=environment)
    if finished.returncode == 0:
        return CheckResult(RULE_ANCHORS, [])
    lines = script_utils.output_lines(finished)
    return CheckResult(RULE_ANCHORS, lines or [f"rule-anchors.sh exited {finished.returncode}"])


def collapse_detail(finding, issue_ref):
    reasons = []
    if finding.oversized:
        reasons.append(f"{finding.line_count} lines, limit {finding.limit}")
    if finding.churned:
        reasons.append(f"{finding.fix_commits} fix commits in {fix_churn.CHURN_WINDOW_DAYS} days")
    grown = f"{finding.path}: +{finding.net_growth} net lines on a file with {', '.join(reasons)}"
    return f"{grown}; collapse issue {issue_ref}"


def check_collapse(lane, base_ref):
    findings = file_growth.collapse_findings(pathlib.Path(lane), base_ref)
    if findings is None:
        return CheckResult(COLLAPSE, ["not checked: git could not read the diff or the fix-commit log"])
    if not findings:
        return CheckResult(COLLAPSE, [])
    try:
        branch = land_lane.land_git_text(lane, "rev-parse", "--abbrev-ref", "HEAD")
        issues = collapse_queue.read_open_issues(lane)
        details = []
        for finding in findings:
            issue_ref = collapse_queue.record_collapse(lane, issues, branch, finding)
            details.append(collapse_detail(finding, issue_ref))
    except collapse_queue.QueueError as error:
        return CheckResult(COLLAPSE, [f"not checked: {error}"])
    if any(issue.hotfix and issue.claimed_on(branch) for issue in issues):
        return CheckResult(COLLAPSE, [])
    return CheckResult(COLLAPSE, [*details, COLLAPSE_NOT_HOTFIX_DETAIL])


def note_components(meta):
    listed = meta.get("components")
    return [item for item in listed if isinstance(item, str)] if isinstance(listed, list) else []


def check_settled(lane, entries):
    notes_by_component = {}
    for entry in changed_note_entries(entries):
        text = land_lane.land_git(lane, "cat-file", "blob", entry.new_sha).stdout
        meta = parse_change_note(text).meta
        for component in dict.fromkeys(note_components(meta)):
            notes_by_component.setdefault(component, []).append(meta)
    if not notes_by_component:
        return CheckResult(SETTLED, [])
    try:
        settled_ruling.build_component_pages(lane)
        blocking = {name: settled_ruling.read_blocking_finding(lane, name) for name in notes_by_component}
    except settled_ruling.SettledError as error:
        return CheckResult(SETTLED, [f"not checked: {error}"])
    details = []
    for component, finding in blocking.items():
        if finding is None:
            continue
        reason, finding_day = finding
        ruled = [
            meta
            for meta in notes_by_component[component]
            if settled_ruling.records_ruling_after(meta, finding_day, component=component, reason=reason)
        ]
        if not ruled:
            details.append(f"{component}: {reason} on {finding_day}; {SETTLED_RULING_DETAIL}")
    return CheckResult(SETTLED, details)


def static_checks(credit, credited_head, gate_checkout):
    """The check_pass closure for land_lane.land: it reports each check against the diff of this pass and
    raises GateFailed when any fails, NothingToLandError when there is nothing to push. Fail-closed: a check whose
    tool exits non-zero or is missing from agent-evals counts as failed, except that `rule-texts` passes with a note
    when agent-evals is missing; a git or tool call that cannot run stops the run as a git-step
    failure, and nothing is pushed to <base>."""

    def run_checks(lane, remote_base, vouched, repo):
        base_ref = git_calls.remote_base_ref(remote_base)
        if vouched.head == land_lane.land_git_text(lane, "rev-parse", base_ref):
            raise NothingToLandError(f"nothing to land; {lane} holds nothing {remote_base} lacks; nothing pushed")
        entries = read_diff(lane, base_ref, vouched.head)
        paths = diff_entry_paths(entries)
        non_toolkit_repo = repo in ("github.com/bcorey85/agent-evals", "github.com/bcorey85/dotfiles")
        has_changes_dir = (pathlib.Path(lane) / "docs" / "changes").is_dir()
        rule_texts = rule_text_check.check_lane(lane, base_ref, paths)
        for note in rule_texts.notes:
            say(note)
        results = [
            check_excluded(lane, base_ref, entries, require_settings=not non_toolkit_repo),
            check_verify_branch(credit, credited_head, lane, base_ref, vouched.head),
            check_change_file(lane, gate_checkout, base_ref, vouched.head),
            CheckResult(KIND_FIELDS, []) if non_toolkit_repo and not has_changes_dir else check_kind_fields(lane),
            check_rule_meter(lane, entries, paths, head=vouched.head),
            CheckResult(RULE_TEXTS, rule_texts.refusals),
            check_rule_anchors(lane, gate_checkout),
            check_collapse(lane, base_ref),
            check_settled(lane, entries),
        ]
        for result in results:
            print_check(result)
        failed = [result for result in results if not result.passed]
        if not failed:
            return
        say(f"suite: not run ({len(failed)} checks failed)")
        user_checks = [result.name for result in failed if result.name in USER_CHECKS]
        names = ", ".join(result.name for result in failed)
        raise GateFailed(f"{len(failed)} checks failed: {names}", user_checks)

    return run_checks


def script_repo_top():
    top = script_utils.repo_root(TOOLS_DIR)
    if top is None:
        raise land_lane.LandError(f"{TOOLS_DIR} is not inside a git repository")
    return top


def trusted_files(main):
    """The repo-relative paths of every file the gate runs, imports or launches."""
    main_top = main.resolve()
    scripts = (main / merge_gate_paths.SCRIPTS_RELATIVE).resolve()
    found = {pathlib.Path(__file__).resolve()}
    for module in list(sys.modules.values()):
        module_file = getattr(module, "__file__", None)
        if module_file is None:
            continue
        module_path = pathlib.Path(module_file).resolve()
        if scripts in module_path.parents:
            found.add(module_path)
    found.add(scripts / "tools" / "repo-name")
    found.add(main_top / RULE_ANCHORS_RELATIVE)
    found.add(main_top / CHANGE_FILE_CHECK)
    relative_names = [str(path.relative_to(main_top)) for path in found]
    return sorted(relative_names)


def trusted_gate_checkout():
    """The checkout this script runs from, after the checks that it is a main checkout whose gate files are the
    committed ones."""
    gate_top = script_repo_top()
    checkout = script_utils.main_checkout_dir(gate_top)
    if checkout is None:
        raise land_lane.GitStepError(f"git rev-parse --git-common-dir failed in {gate_top}")
    if checkout.folder.resolve() != gate_top.resolve():
        raise land_lane.LandError(
            f"{gate_top} is a linked worktree; the gate runs only from the main checkout "
            f"(the lane's own copy is not trusted)"
        )
    listed = land_lane.land_git(gate_top, "ls-tree", "-r", "--name-only", "-z", "HEAD").stdout
    tracked = set(listed.split("\0"))
    dirty = land_lane.dirty_files(gate_top)
    untrusted = [name for name in trusted_files(gate_top) if name not in tracked or name in dirty]
    if untrusted:
        raise land_lane.LandError(
            "files the gate trusts are untracked at HEAD or changed in "
            f"{gate_top}: {', '.join(untrusted)}; commit or restore them there"
        )
    return gate_top


def lane_top_and_main(lane):
    """The lane's top level and the main checkout of its repo; stops when the lane is that main checkout."""
    top = script_utils.repo_root(lane)
    if top is None:
        raise land_lane.LandError(f"{lane} is not inside a git repository")
    main = pathlib.Path(land_lane.lane_main_checkout(str(top)))
    if top.resolve() == main:
        raise land_lane.LandError(f"{lane} is the main checkout; the gate lands a lane worktree")
    return str(top), main


def pull_lane(lane):
    land_lane.stop_on_active_review(lane)
    pulled_code = land_lane.pull_checkout(lane)
    if pulled_code != 0:
        raise land_lane.LandError(
            f"the pull of {lane} failed (exit {pulled_code}); its output above names the recovery"
        )


def read_gate_arguments(argv):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("lane")
    parser.add_argument("--base", default=land_lane.DEFAULT_BASE)
    parser.add_argument("--remote", default=land_lane.DEFAULT_REMOTE)
    parser.add_argument(land_lane.LOCAL_TESTS_FLAG, action="store_true")
    parser.add_argument(land_lane.SUITE_FLAG, default=None)
    return parser.parse_args(argv)


def user_line(lane, args, user_checks):
    """The land_lane.py line that lands the lane the way this run was asked to, for a stop the gate does not clear.
    `user_checks` names the failed checks behind the stop."""
    command = f"python3 ~/.claude/scripts/tools/land_lane.py {shlex.quote(lane)}"
    if args.base != land_lane.DEFAULT_BASE:
        command += f" --base {shlex.quote(args.base)}"
    if args.remote != land_lane.DEFAULT_REMOTE:
        command += f" --remote {shlex.quote(args.remote)}"
    if args.local_tests:
        command += f" {land_lane.LOCAL_TESTS_FLAG}"
    if args.suite:
        command += f" {land_lane.SUITE_FLAG} {shlex.quote(args.suite)}"
    checks = " and ".join(user_checks)
    noun = "checks" if len(user_checks) > 1 else "check"
    return f"user: {lane} stopped at the {checks} {noun}, which the gate does not clear; run: {command}"


def refused_dispatch_line(lane):
    return (
        f"user: {lane} has no script-tests run and the gate cannot start one; start it by hand on "
        "the lane branch, then rerun"
    )


def main_gate_path():
    """The gate script path in the main checkout, even when invoked from a linked worktree's copy."""
    script = pathlib.Path(__file__).resolve()
    top = script_utils.repo_root(TOOLS_DIR)
    if top is None:
        return str(script)
    checkout = script_utils.main_checkout_dir(top)
    if checkout is None:
        return str(script)
    try:
        relative = script.relative_to(top.resolve())
    except ValueError:
        return str(script)
    return str(checkout.folder.resolve() / relative)


def rerun_line(lane, args):
    """The line that reruns the gate on the lane, the way this run was asked to."""
    script_path = main_gate_path()
    words = ["python3", script_path, lane, "--base", args.base, "--remote", args.remote]
    if args.local_tests:
        words.append(land_lane.LOCAL_TESTS_FLAG)
    if args.suite:
        words.extend([land_lane.SUITE_FLAG, args.suite])
    command = shlex.join(words)
    return f"rerun: {command}"


def stop_reason_text(stop, lane, main):
    """The line that says why a LandError stopped the run; None for a failed check, which printed its own lines."""
    if isinstance(stop, land_lane.GithubRunStopError):
        return f"suite: {stop}"
    if isinstance(stop, GateFailed):
        return None
    if main is None:
        return str(stop)
    return land_lane.stop_message(stop, lane, main)


def print_stop(stop, lane, main, args):
    """Print a LandError the way its kind asks; the exit code. `main` is None when the main checkout is unknown."""
    reason = stop_reason_text(stop, lane, main)
    if reason is not None:
        say(reason)
    if isinstance(stop, land_lane.GithubRunStopError) and stop.to_user:
        say(refused_dispatch_line(lane))
    elif stop.to_user:
        say(user_line(lane, args, stop.user_checks))
    say(rerun_line(lane, args))
    return EXIT_USER if stop.to_user else EXIT_FAILED


@contextlib.contextmanager
def hold_gate_lock():
    """Check for a pause under lock on every publication attempt, including retries."""
    try:
        with merge_gate_state.hold_lock():
            stop_if_paused()
            yield
    except file_lock.LockTimeoutError as error:
        raise land_lane.LandError(str(error)) from error


def finish_landing(landed, main, args, record_merge):
    """Direct pushes become revertible only after the CI watch, even when the finish lock times out."""
    landing = land_lane.landing_summary(landed, args.remote, args.base)
    with contextlib.ExitStack() as stack:
        lock_error = None
        try:
            stack.enter_context(merge_gate_state.hold_lock())
        except file_lock.LockTimeoutError as error:
            lock_error = error
        if not landed.pr:
            record_merge(landed.commit)
        say(landing)
        if lock_error:
            say(str(lock_error))
            sync_status = "main checkout sync did not run"
        elif land_lane.sync_main_after_landing(str(main), args.remote, args.base, landed, say) == 0:
            return EXIT_LANDED
        else:
            sync_status = "main checkout sync failed"
    git = ["git", "-C", str(main)]
    fetch = shlex.join([*git, "fetch"])
    merge = shlex.join([*git, *land_lane.MAIN_MERGE])
    label = f"{args.base} landed" if landed.pr else f"{args.base} pushed"
    say(
        f"{label} {landed.commit[:7]}; {sync_status}. Verify {args.base} is checked out and tracks "
        f"the intended upstream, and resolve the sync problem. After a successful `{fetch}`, verify that exactly "
        "one FETCH_HEAD entry has an empty second tab-separated field. Set upstream_sha to its SHA before running: "
        f'{merge} "$upstream_sha"'
    )
    return EXIT_PULL_FAILED


def stop_if_paused():
    """Raise LandError when the pause file exists or the 30-day revert rate triggers a self-pause."""
    pause_path = merge_gate_state.pause_file_path()
    reason = merge_gate_state.pause_reason()
    if reason is None:
        _reading, reason = merge_gate_state.check_and_self_pause()
    if reason is None:
        return
    raise land_lane.LandError(
        f"merge gate is paused ({reason}); pause file: {pause_path} "
        "(run `merge_gate_revert.py resume` or remove the file to resume)"
    )


def land_with_checks(lane, args):
    """Run checks, land the lane and sync the main checkout; return the exit code."""
    main = None
    try:
        stop_if_paused()
        gate_checkout = trusted_gate_checkout()
        lane, main = lane_top_and_main(lane)
        land_lane.stop_on_dirty_lane(lane)
        record_merge = partial(merge_gate_state.record_merge, base=args.base, main=main)
        state = land_lane.read_lane_state(lane)
        attempt = land_lane.LandingAttempt(lane, str(main), args.remote, args.base)
        target = attempt.start(state)
        if isinstance(target, land_lane.LandedPass):
            return finish_landing(target, main, args, record_merge)
        pull_lane(lane)
        credited_head = land_lane.land_git_text(lane, "rev-parse", "HEAD")
        credit = read_branch_credit(lane)
        checks = static_checks(credit, credited_head, gate_checkout)
        test_source = land_lane.test_source_for(args.local_tests)
        landed = land_lane.land(
            *attempt,
            check_pass=checks,
            push_guard=hold_gate_lock,
            test_source=test_source,
            on_pr_publish=record_merge,
            suite_command=args.suite,
        )
    except NothingToLandError as nothing:
        say(str(nothing))
        return EXIT_LANDED
    except land_lane.LandError as stop:
        return print_stop(stop, lane, main, args)
    return finish_landing(landed, main, args, record_merge)


def main(argv):
    if script_utils.help_requested(argv):
        print(__doc__)
        return EXIT_LANDED
    try:
        args = read_gate_arguments(argv)
    except SystemExit:
        print(__doc__, file=sys.stderr)
        return EXIT_USAGE
    lane = str(pathlib.Path(args.lane).expanduser().resolve())
    return land_with_checks(lane, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
