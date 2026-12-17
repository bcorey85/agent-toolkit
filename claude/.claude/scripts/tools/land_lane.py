"""Usage: land_lane.py <lane worktree> [--base master] [--remote origin] [--local-tests]
       land_lane.py --help

Lands a checked lane and confirms its PR, or resumes cleanup after a confirmed merge. <main> is read from the
lane's git common dir. The test workflow is read from the lane (script-tests.yml, else suite.yml). A push that starts
no workflow run (agent-evals runs suite.yml only for bin/**, ruff.toml and the workflow file) gets a workflow_dispatch
run after 120 seconds with none. Landing waits for that run to pass on the exact lane head.
Steps, in order:
  0. A lane with uncommitted changes, tracked or untracked (ignored files excepted), stops the run.
  1. GitHub publication requires an active claim on a regular, open PR in the verified repo for its default branch.
     A confirmed merge at the checked-out head skips publication checks. <main> must be on <base>, except that a
     verified github.com/bcorey85/agent-toolkit PR may land with <main> detached.
  2. `git fetch <remote>` in the lane.
  3. Preflight stops on local edits in <main> that overlap changes from the lane or remote base, except for a
     verified github.com/bcorey85/agent-evals PR on the requested base. Incoming paths are read against <main>'s
     HEAD so commits <main> has not pulled count too.
  4. Stop if a lane review is running. Merge <remote>/<base> into the lane if needed; resolve any reported
     conflict there, commit the merge and rerun. After caller checks, push the lane branch and require green GitHub
     CI on that exact commit. A run already red when the wait starts gets one rerun of failed jobs.
     With --local-tests (fast-track hotfix lanes only), use a green suite receipt for the tree or run the local
     suite under a memory cap when available. A corrupt receipt or failed suite stops publication.
  5. The main-on-<base> check and the preflight run again, since <main> may have changed during the wait for the test
     result. The lane must still be clean, on the same branch and at the same commit as after the merge in step 4;
     else the run stops, since the test result is not for what would be pushed.
  6. Recheck the base and merge the checked PR head through GitHub under the repository's rules. Only the approved
     private bcorey85/agent-evals clone uses a non-force update; local file remotes retain the direct path.
     Restart checks on detected base changes, up to three attempts total. Non-strict CI can still let GitHub merge
     the tested head into a base updated after the final check. If GitHub cannot confirm a PR merge,
     return 1 without cleanup or syncing <main>. Confirmation checks the exact merged PR, not the issue state.
  7. Fetch and fast-forward <main> without autostash or overwriting ignored files. After a confirmed PR merge,
     require <main> to be clean, on <base> and tracking the verified remote base before and after fetching;
     a skipped or failed sync warns and exits 0. On the direct push path, use <main>'s configured upstream and return
     the sync's exit code (or 0 when there is no upstream).
Every stop before step 7 prints the state, then `rerun: <command>` on its own line.
Bad arguments print this text to stderr and exit 2."""

import argparse
import contextlib
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR.parent / "lib"), str(TOOLS_DIR.parent / "code")]
import code_wait
import file_lock
import github_run
import issue_claims
import lane_pr
import memory_cap_scope
import script_utils
import suite_receipt
import suite_receipts
import worktree_snapshot

MAX_ATTEMPTS = 3
PR_MERGE_CONFIRM_ATTEMPTS = 10
PR_MERGE_CONFIRM_POLL_SECONDS = 2.0
LAND_LOCK_FILE = "land-lane.lock"
LAND_LOCK_TIMEOUT_SECONDS = github_run.RUN_TIMEOUT_SECONDS
SUITE_COMMAND = "bash tests/run.sh"
REPO_SUITE_CANDIDATES = (
    ("tests/run.sh", "bash tests/run.sh"),
    ("bin/test_all.sh", "sh bin/test_all.sh"),
)
DEFAULT_BASE = "master"
DEFAULT_REMOTE = "origin"
EVALS_REPO = "github.com/bcorey85/agent-evals"
TOOLKIT_REPO = "github.com/bcorey85/agent-toolkit"
TRACKED_PLANS_DIR = "docs/plans"
LOG_TAIL_LINES = 20
# Words git prints when a push is refused because the remote branch moved.
REJECTED_WORDS = ("non-fast-forward", "fetch first", "[rejected]")
GITHUB_RUN = "github-run"
LOCAL_SUITE = "local-suite"
LANE_PULL = ("pull", "--rebase=merges", "--no-autostash")
MAIN_MERGE = ("merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore")
GIT_OBJECT_ID = re.compile(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?")
LOCAL_TESTS_FLAG = "--local-tests"
SUITE_FLAG = "--suite"


class LandError(Exception):
    """A stop: the message names the state; main prints the recovery command after it. `to_user` is True when only
    the user can go on."""

    def __init__(self, message, to_user=False):
        super().__init__(message)
        self.to_user = to_user


class GitStepError(LandError):
    """A command the run needs failed or could not start."""


class FetchedUpstreamError(LandError):
    """Could not determine a single merge candidate from FETCH_HEAD after a successful fetch."""

    def __init__(self, message, exit_code=1):
        super().__init__(message)
        self.exit_code = exit_code


class GithubRunStopError(LandError):
    """The GitHub run for the commit is not green; the message names the state."""


class LaneState(NamedTuple):
    """The commit and branch that the test result (the suite, the receipt or the GitHub run) vouched for."""

    head: str
    branch: str


class PushRejectedError(Exception):
    """The remote branch moved since the fetch; the run starts over."""


def land_git(repo, *arguments, check=True):
    """The finished `git <arguments>` in repo; with check, a failure raises GitStepError naming the command."""
    return script_utils.run_or_raise(["git", *arguments], GitStepError, cwd=repo, check=check)


def land_git_text(repo, *arguments):
    """The stripped standard output of `git <arguments>` in repo."""
    return land_git(repo, *arguments).stdout.strip()


def dirty_files(repo):
    """{path: status code} of every dirty file in repo."""
    try:
        codes, _origins = worktree_snapshot.status_entries(pathlib.Path(repo), strict=True)
    except script_utils.GitCallError as error:
        raise GitStepError(str(error)) from error
    return codes


def dirty_merge_paths(repo, revision):
    """The paths in `repo` that merging `revision` would touch and that hold local changes."""
    dirty = script_utils.diff_paths(repo, "HEAD")
    if dirty is None:
        raise GitStepError(f"git diff HEAD failed in {repo}")
    touched = script_utils.diff_paths(repo, f"HEAD...{revision}")
    if touched is None:
        raise GitStepError(f"git diff HEAD...{revision} failed in {repo}")
    untracked = script_utils.untracked_paths(repo)
    if untracked is None:
        raise GitStepError(f"git ls-files --others failed in {repo}")
    return sorted((dirty | set(untracked)) & touched)


def preflight(main, *incoming):
    """Stop when local changes in <main> overlap paths changed by the supplied lane or selected base revisions.
    Compare each revision against <main>'s HEAD; both names of a rename count. A direct main sync uses its
    configured upstream, which can differ from these revisions."""
    overlapping = set()
    for revision in incoming:
        overlapping.update(dirty_merge_paths(main, revision))
    if not overlapping:
        return
    print("\n".join(f"  {name}" for name in sorted(overlapping)))
    raise LandError(
        f"{main} has local changes to files changed by the lane or selected base; "
        f"commit them or set them aside in {main}"
    )


def merge_base_into_lane(lane, base_ref, remote_base):
    """Merge the full ref `base_ref` of <remote>/<base> into the lane; abort and raise on a conflict, report any other
    failure as itself. `remote_base` is the name the messages print."""
    merged = land_git(lane, "merge", "--no-edit", base_ref, check=False)
    if merged.returncode == 0:
        return
    listed = land_git(lane, "diff", "--name-only", "--diff-filter=U", "-z", check=False)
    conflicted = [name for name in listed.stdout.split("\0") if name]
    if not conflicted:
        raise LandError(
            f"merging {remote_base} into {lane} failed without a conflict: "
            f"{merged.stderr.strip() or merged.stdout.strip()}; nothing was aborted; "
            f"inspect with `git -C {shlex.quote(lane)} status`"
        )
    raise LandError(
        f"merging {remote_base} conflicts in {', '.join(conflicted)}; "
        f"merge left in progress in {lane}; resolve the conflicts there, commit the merge, "
        "then rerun land_lane"
    )


def unmerged_paths(lane):
    """The paths with a merge conflict still open in the lane."""
    listed = land_git(lane, "diff", "--name-only", "--diff-filter=U", "-z", check=False)
    return [name for name in listed.stdout.split("\0") if name]


def stop_on_unfinished_merge(lane):
    """A merge an earlier stopped landing left in the lane: name what remains before anything else reads the lane."""
    if land_git(lane, "rev-parse", "--verify", "--quiet", "MERGE_HEAD", check=False).returncode != 0:
        return
    conflicted = unmerged_paths(lane)
    if conflicted:
        raise LandError(
            f"{lane} has a merge in progress with unresolved conflicts ({', '.join(conflicted)}); "
            "resolve them, commit the merge, then rerun land_lane"
        )
    raise LandError(f"{lane} has a merge in progress; commit the resolved merge, then rerun land_lane")


def remote_base_ref(remote_base):
    """The full ref of <remote>/<base>, so a tag or branch named like it cannot stand in for it."""
    return f"refs/remotes/{remote_base}"


def receipt_covers_tree(lane, remote_base):
    """True when suite_receipt.check says the lane HEAD needs no suite run; an unreadable receipt is a stop."""
    try:
        code, _message = suite_receipt.check(lane, "HEAD", remote_base_ref(remote_base))
    except suite_receipts.ReceiptRowError as error:
        raise LandError(f"{error}; repair or remove that row") from error
    except suite_receipts.ReceiptError as error:
        raise GitStepError(str(error)) from error
    return code == suite_receipt.EXIT_SKIP


def resolve_suite_command(lane, suite_command=None):
    """The local suite command for `lane`: explicit `--suite`, else `bash tests/run.sh` or `sh bin/test_all.sh`."""
    if suite_command:
        return suite_command
    lane_root = pathlib.Path(lane)
    for relative, command in REPO_SUITE_CANDIDATES:
        if (lane_root / relative).is_file():
            return command
    return SUITE_COMMAND


def run_suite(lane, suite_command=None):
    """Run the suite in the lane; a failure raises LandError naming the log tail."""
    log_handle, log_name = tempfile.mkstemp(prefix="land-lane-suite-", suffix=".log")
    command, use_shell = memory_cap_scope.shell_popen_args(resolve_suite_command(lane, suite_command))
    with os.fdopen(log_handle, "w") as log_file:
        finished = subprocess.run(
            command,
            shell=use_shell,
            cwd=lane,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    if finished.returncode == 0:
        pathlib.Path(log_name).unlink()
        return
    log_lines = pathlib.Path(log_name).read_text(errors="replace").splitlines()
    print("\n".join(log_lines[-LOG_TAIL_LINES:]))
    raise LandError(
        f"the suite failed (exit {finished.returncode}); nothing was pushed; fix it in {lane} (log {log_name})"
    )


def test_or_skip(lane, remote_base, suite_command=None):
    """Run the suite unless a green suite receipt covers the tree; the summary phrase."""
    if receipt_covers_tree(lane, remote_base):
        return "suite skipped on receipt"
    run_suite(lane, suite_command)
    return "suite ran"


def tests_pass(lane, remote, remote_base, vouched, test_source=GITHUB_RUN, suite_command=None):
    """The one test result for a lane commit, for land_lane and the merge gate alike: the summary phrase, or a
    LandError. `test_source` picks a green GitHub run on the exact commit (GITHUB_RUN) or the local suite
    (LOCAL_SUITE)."""
    if test_source == LOCAL_SUITE:
        return test_or_skip(lane, remote_base, suite_command)
    base = remote_base.removeprefix(f"{remote}/")
    try:
        return github_run.require_green_run(lane, remote, vouched.branch, vouched.head, base)
    except github_run.GithubRunError as error:
        raise GithubRunStopError(str(error), to_user=error.to_user) from error


def merge_if_behind(lane, base_ref, remote_base):
    """Step 4, the merge half. The summary phrase for it. `base_ref` is the full ref, so a tag or branch named like
    <remote>/<base> cannot stand in for it."""
    if script_utils.is_ancestor(lane, base_ref, "HEAD"):
        return "no merge"
    merge_base_into_lane(lane, base_ref, remote_base)
    return "merged"


def push_lane(lane, remote, base, commit):
    pushed = land_git(lane, "push", remote, f"{commit}:refs/heads/{base}", check=False)
    if pushed.returncode == 0:
        return
    if any(word in pushed.stderr for word in REJECTED_WORDS):
        raise PushRejectedError(pushed.stderr.strip())
    raise LandError(f"the push of {lane} to {remote}/{base} failed: {pushed.stderr.strip()}; fix the cause")


def checked_out_branch(repo):
    """The branch repo has checked out, or "" for a detached HEAD; a git failure raises GitStepError."""
    branch = script_utils.current_branch(repo)
    if branch is None:
        raise GitStepError(f"git branch --show-current failed in {repo}")
    return branch


def stop_on_dirty_lane(lane):
    """Only a commit is tested and pushed, so tracked changes and new files that are not ignored would be left out."""
    codes = dirty_files(lane)
    if codes:
        raise LandError(f"{lane} has uncommitted changes; commit or set them aside in {lane}")


def stop_on_active_review(lane):
    """A review recorded for this worktree must finish before landing changes the worktree."""
    pid = code_wait.running_review_pid(lane)
    if pid is not None:
        raise LandError(f"a review is running in {lane} (PID {pid}); wait for it to finish, then rerun")


def stop_unless_main_has_base(main, base, *, allow_detached=False):
    """The main sync normally requires <base> to be checked out."""
    branch = checked_out_branch(main)
    if branch == base or (not branch and allow_detached):
        return
    held = f"branch {branch}" if branch else "a detached HEAD"
    raise LandError(f"{main} has {held} checked out, not {base}; check out {base} in {main}")


def landing_preflight(main, base, repo, *incoming):
    """Check the shared checkout, using only a verified PR's repository for exceptions."""
    repo_key = (repo or "").casefold()
    stop_unless_main_has_base(main, base, allow_detached=repo_key == TOOLKIT_REPO)
    if incoming and repo_key != EVALS_REPO:
        preflight(main, *incoming)


def read_lane_state(lane):
    return LaneState(head=land_git_text(lane, "rev-parse", "HEAD"), branch=checked_out_branch(lane))


def stop_if_lane_moved(lane, vouched):
    """The commit that the test result vouched for is the one to push; a lane that committed, switched branch or left
    changes behind during the suite or the GitHub run means the push would send untested work."""
    now = read_lane_state(lane)
    if now != vouched:
        raise LandError(
            f"{lane} moved during the suite or the GitHub run (was {vouched.head[:12]} on "
            f"{vouched.branch or 'a detached HEAD'}, now {now.head[:12]} on "
            f"{now.branch or 'a detached HEAD'}); nothing was pushed to the base branch; "
            "commit that work and rerun"
        )
    stop_on_dirty_lane(lane)


class LandedPass(NamedTuple):
    """The landing outcome, base commit and, for a confirmed PR, its URL and repository."""

    outcome: str
    commit: str
    pr: str = ""
    repo: str = ""


def stop_on_tracked_plan_files(lane, base_ref):
    """Stop when the lane adds a tracked file under docs/plans/ and `base_ref` tracks none there, printing the line
    that removes only the added files from the index. A repo whose base already tracks its plans (agent-evals) lands
    its plan files."""
    base_plans = land_git_text(lane, "ls-tree", base_ref, "--", TRACKED_PLANS_DIR)
    if base_plans:
        return
    listed = land_git(lane, "diff", "--name-only", "-z", "--diff-filter=A", base_ref, "HEAD", "--", TRACKED_PLANS_DIR)
    added = [name for name in listed.stdout.split("\0") if name]
    if not added:
        return
    quoted = shlex.quote(str(lane))
    raise LandError(
        f"{lane} tracks files under {TRACKED_PLANS_DIR}/; remove them before landing: "
        f"git -C {quoted} rm -r --cached {shlex.join(added)} && git -C {quoted} commit -m 'untrack {TRACKED_PLANS_DIR}'"
    )


def land_once(
    lane,
    main,
    remote,
    base,
    check_pass=None,
    before_push=None,
    push_guard=None,
    test_source=GITHUB_RUN,
    on_pr_publish=None,
    required_claim=None,
    suite_command=None,
):
    """One pass of steps 0 to 6; the LandedPass. `check_pass(lane, remote_base, vouched, repo)` runs between the merge
    and the test result and stops the run by raising; an exception other than PushRejectedError goes to the caller.
    `push_guard`, when given, returns a context manager held across the post-test checks and push; `before_push` runs
    inside it before the push. `test_source` is GITHUB_RUN or LOCAL_SUITE (see tests_pass)."""
    remote_base = f"{remote}/{base}"
    base_ref = remote_base_ref(remote_base)
    stop_on_unfinished_merge(lane)
    stop_on_dirty_lane(lane)
    state = read_lane_state(lane)
    repo, pr = lookup_landing_pr(lane, remote, base, state)
    if required_claim and (
        not pr or pr["state"] != "OPEN" or pr["claim"][0] != required_claim or pr["target"][1] != "native"
    ):
        raise LandError(f"expected a protected open PR claimed by {required_claim}; nothing published")
    landing_preflight(main, base, repo)
    resumed = complete_pr_landing(lane, remote, state, pr, "already merged", repo=repo)
    if resumed is not None:
        return resumed
    land_git(lane, "fetch", remote)
    checked_base = land_git_text(lane, "rev-parse", base_ref) if pr else None
    if pr and pr["headRefOid"] == state.head and script_utils.is_ancestor(lane, state.head, base_ref):
        raise LandError(f"{pr['url']} is still open although its head is on {remote}/{base}; no base update attempted")

    pre_merge_head = land_git_text(lane, "rev-parse", "HEAD")
    landing_preflight(main, base, repo, pre_merge_head, base_ref)
    stop_on_active_review(lane)
    merge_phrase = merge_if_behind(lane, base_ref, remote_base)
    vouched = read_lane_state(lane)
    try:
        stop_on_tracked_plan_files(lane, base_ref)
        if check_pass is not None:
            check_pass(lane, remote_base, vouched, repo)
    except Exception:
        if merge_phrase == "merged":
            land_git(lane, "reset", "--hard", pre_merge_head)
        raise
    if pr and test_source == LOCAL_SUITE and not pr["claim"][1]:
        raise LandError(f"{pr['url']} needs exact-commit GitHub CI; local tests are only for claimed hotfixes")
    test_phrase = tests_pass(lane, remote, remote_base, vouched, test_source, suite_command=suite_command)
    outcome = f"{merge_phrase}, {test_phrase}"
    guard = push_guard() if push_guard is not None else contextlib.nullcontext()
    with guard:
        if before_push is not None:
            before_push()
        landing_preflight(main, base, repo, vouched.head)
        stop_if_lane_moved(lane, vouched)
        if pr:
            pr = prepare_pr_to_publish(lane, remote, base, vouched, pr, test_source)
            landing_preflight(main, base, repo, vouched.head)
            stop_if_lane_moved(lane, vouched)
            return publish_pr(lane, remote, base, checked_base, vouched, pr, outcome, on_pr_publish)
        push_lane(lane, remote, base, vouched.head)
    return LandedPass(outcome=outcome, commit=vouched.head)


def read_pr_identity(lane, remote, base, state):
    """Read the remote-bound PR without authorizing publication."""
    repo, pr = lane_pr.landing_pr(lane, remote, base, state.branch, state.head)
    if pr:
        url = pr["url"]
        if not issue_claims.PULL_REQUEST_LINE.fullmatch(f"{issue_claims.PULL_REQUEST_LABEL} {url}"):
            raise lane_pr.LanePRError(f"GitHub returned {url!r}, which is not a pull request URL")
        lane_pr.require_pr_in_repo(url, repo)
    return repo, pr


def lookup_landing_pr(lane, remote, base, state):
    try:
        repo, pr = read_pr_identity(lane, remote, base, state)
        check_pr_target(lane, repo, base, pr)
    except lane_pr.RemoteLookupError as error:
        raise GitStepError(str(error)) from error
    except (lane_pr.LanePRError, github_run.GithubRunError) as error:
        raise LandError(str(error)) from error
    return repo, pr


def check_pr_target(lane, repo, base, pr):
    if not repo:
        return
    if not pr:
        raise LandError("GitHub landing requires its regular issue PR; no base update attempted")
    if pr["state"] == "MERGED":
        return
    if lane_pr.github_default_branch(lane, repo) != base:
        raise LandError(f"{pr['url']} must target the GitHub default branch")
    pr["claim"] = lane_pr.active_pr_claim(lane, pr)
    if not pr["claim"]:
        raise LandError(f"{pr['url']} must be recorded by an open issue's claim before landing")
    pr["target"] = (repo, lane_pr.landing_policy(lane, repo, base))


def resume_pr_landing(lane, main, remote, base, state):
    repo, pr = lookup_landing_pr(lane, remote, base, state)
    landing_preflight(main, base, repo)
    return complete_pr_landing(lane, remote, state, pr, "already merged", repo=repo)


def complete_pr_landing(lane, remote, state, pr, outcome, *, repo):
    if not pr or pr["state"] != "MERGED":
        return None
    if pr["headRefOid"] != state.head:
        raise LandError(f"{pr['url']} is merged but does not match the checked-out lane head")
    cleanup = lane_pr.cleanup_branch(lane, remote, state.branch, state.head)
    commit = (pr.get("mergeCommit") or {}).get("oid", state.head)
    return LandedPass(f"{outcome}; {cleanup}", commit, pr["url"], repo)


def merge_confirm_poll_seconds():
    raw = os.environ.get("LAND_LANE_MERGE_POLL_SECONDS")
    if raw is None:
        return PR_MERGE_CONFIRM_POLL_SECONDS
    try:
        return max(0.0, float(raw))
    except ValueError:
        return PR_MERGE_CONFIRM_POLL_SECONDS


def confirm_pr_merged(lane, remote, base, state, published_pr, outcome):
    url = published_pr["url"]
    expected_repo, _policy = published_pr["target"]
    poll_seconds = merge_confirm_poll_seconds()
    for attempt in range(PR_MERGE_CONFIRM_ATTEMPTS):
        try:
            repo, pr = read_pr_identity(lane, remote, base, state)
        except (lane_pr.LanePRError, github_run.GithubRunError) as error:
            raise LandError(
                f"published tested {state.head[:12]} to {remote}/{base}; cannot confirm {url}: {error}"
            ) from error
        same_pr = repo and repo.casefold() == expected_repo.casefold() and pr and pr["url"] == url
        if same_pr and pr["state"] == "MERGED" and pr["headRefOid"] == state.head:
            return complete_pr_landing(lane, remote, state, pr, outcome, repo=repo)
        if attempt + 1 < PR_MERGE_CONFIRM_ATTEMPTS and poll_seconds > 0:
            time.sleep(poll_seconds)
    raise LandError(f"published tested {state.head[:12]} to {remote}/{base}; {url} not yet confirmed merged")


def wait_for_pr_head(lane, remote, base, state, expected):
    """Confirm the PR still matches `expected` and reflects `state.head`, polling briefly while GitHub still reports
    the pre-push head from `expected` after land_lane's own merge and push."""
    url = expected["url"]
    poll_seconds = merge_confirm_poll_seconds()
    for attempt in range(PR_MERGE_CONFIRM_ATTEMPTS):
        _, pr = lookup_landing_pr(lane, remote, base, state)
        same_open_pr = (
            pr
            and pr["url"] == url
            and pr["state"] == "OPEN"
            and pr["claim"] == expected["claim"]
            and pr["target"] == expected["target"]
        )
        if same_open_pr and pr["headRefOid"] == state.head:
            return pr
        stale_pre_push_head = same_open_pr and pr["headRefOid"] == expected["headRefOid"]
        if not stale_pre_push_head or attempt + 1 >= PR_MERGE_CONFIRM_ATTEMPTS:
            raise LandError(f"{url} changed since testing started; no base update attempted")
        if poll_seconds > 0:
            time.sleep(poll_seconds)
    raise LandError(f"{url} changed since testing started; no base update attempted")


def prepare_pr_to_publish(lane, remote, base, state, expected, test_source):
    if test_source == LOCAL_SUITE:
        try:
            github_run.push_lane_branch(lane, remote, state.branch, state.head)
        except github_run.GithubRunError as error:
            raise LandError(str(error)) from error
    return wait_for_pr_head(lane, remote, base, state, expected)


def publish_pr(lane, remote, base, checked_base, state, pr, outcome, on_pr_publish):
    commit = publish_checked_pr(lane, remote, base, checked_base, state, pr)
    if on_pr_publish is not None:
        on_pr_publish(commit)
    landed = confirm_pr_merged(lane, remote, base, state, pr, outcome)
    return landed._replace(commit=commit)


def stop_on_remote_base_change(lane, remote, base, checked_base):
    ref = f"refs/heads/{base}"
    current = land_git_text(lane, "ls-remote", "--heads", remote, ref)
    if current != f"{checked_base}\t{ref}":
        raise PushRejectedError(f"{remote}/{base} moved during checks")


def publish_checked_pr(lane, remote, base, checked_base, state, pr):
    stop_on_remote_base_change(lane, remote, base, checked_base)
    repo, policy = pr["target"]
    if policy == "indirect":
        push_lane(lane, remote, base, state.head)
        return state.head
    try:
        return lane_pr.merge_tested_pr(lane, repo, pr["url"], state.head, base)
    except (lane_pr.LanePRError, github_run.GithubRunError) as error:
        stop_on_remote_base_change(lane, remote, base, checked_base)
        raise LandError(f"{pr['url']} could not merge through GitHub: {error}") from error


def landing_summary(landed, remote, base):
    if landed.pr:
        return f"{landed.outcome}; merged {landed.pr} ({landed.commit[:7]})"
    return f"{landed.outcome}; pushed {landed.commit[:7]} to {remote}/{base}"


def land_lock_path(main):
    """Path of the repo-scoped lock file serializing land() runs on <main>'s git common dir."""
    common_dir = land_git_text(main, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return pathlib.Path(common_dir) / LAND_LOCK_FILE


@contextlib.contextmanager
def hold_land_lock(main):
    """Hold the per-repo land lock across the land loop, turning a timeout into a LandError."""
    lock_path = land_lock_path(main)
    try:
        with file_lock.hold_exclusive(lock_path, LAND_LOCK_TIMEOUT_SECONDS):
            yield
    except file_lock.LockTimeoutError as error:
        raise LandError(str(error)) from error


def watch_after_landing(main, remote, base, landed):
    """The post-merge master-CI watch for a pass that pushed: (phrase, action) from merge_gate_revert."""
    if landed.outcome.startswith("already merged"):
        return "", "skipped"
    try:
        import merge_gate_revert
    except Exception as error:
        return f"master CI watch skipped ({error})", "skipped"
    watch = getattr(merge_gate_revert, "watch_merged_head", None)
    if watch is None:
        return "master CI watch skipped (watcher not in this merge_gate_revert)", "skipped"
    return watch(main, remote, base, landed.commit, landed.pr)


def land(
    lane,
    main,
    remote,
    base,
    check_pass=None,
    before_push=None,
    push_guard=None,
    test_source=GITHUB_RUN,
    on_pr_publish=None,
    suite_command=None,
):
    """Steps 0 to 6 plus the post-merge master-CI watch, up to MAX_ATTEMPTS passes; the LandedPass of
    the pass that pushed. A red master run reverts the merge, pauses the gate and stops here."""
    with hold_land_lock(main):
        for _attempt in range(MAX_ATTEMPTS):
            try:
                landed = land_once(
                    lane,
                    main,
                    remote,
                    base,
                    check_pass,
                    before_push=before_push,
                    push_guard=push_guard,
                    test_source=test_source,
                    on_pr_publish=on_pr_publish,
                    suite_command=suite_command,
                )
            except PushRejectedError as rejected:
                last_cause = str(rejected)
                continue
            phrase, action = watch_after_landing(main, remote, base, landed)
            if action in ("reverted", "revert-failed"):
                raise LandError(phrase)
            if phrase and action != "skipped":
                landed = landed._replace(outcome=f"{landed.outcome}; {phrase}")
            return landed
    raise LandError(f"{remote}/{base} moved during all {MAX_ATTEMPTS} attempts ({last_cause})")


def checkout_has_upstream(checkout):
    has_upstream = subprocess.run(
        ["git", "-C", str(checkout), "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return has_upstream.returncode == 0


def pull_checkout(checkout):
    """Return the lane pull's exit code, or zero if the checkout has no upstream."""
    sys.stdout.flush()
    if not checkout_has_upstream(checkout):
        return 0
    pulled = subprocess.run(["git", "-C", str(checkout), *LANE_PULL], check=False)
    return pulled.returncode


def fetched_upstream(checkout):
    """Read the one merge candidate written by a successful fetch, as required by fast-forward-only pull."""
    fetch_head = script_utils.git_path(checkout, "FETCH_HEAD")
    if fetch_head is None:
        raise FetchedUpstreamError(f"cannot locate FETCH_HEAD in {checkout}")
    try:
        lines = fetch_head.read_bytes().splitlines()
    except OSError as error:
        raise FetchedUpstreamError(f"cannot read {fetch_head}: {error}") from error
    candidates = []
    for line_number, line in enumerate(lines, start=1):
        fields = line.split(b"\t", 2)
        if len(fields) != 3 or not GIT_OBJECT_ID.fullmatch(fields[0]) or fields[1] not in (b"", b"not-for-merge"):
            raise FetchedUpstreamError(
                f"{fetch_head}:{line_number}: expected tab-separated commit SHA, "
                "merge marker (empty or not-for-merge), and description"
            )
        if not fields[1]:
            candidates.append(fields[0])
    if not candidates:
        raise FetchedUpstreamError("no configured upstream commit was fetched")
    if len(candidates) > 1:
        raise FetchedUpstreamError("cannot fast-forward to multiple fetched branches", exit_code=128)
    return candidates[0].decode("ascii")


def pull_main(main_checkout):
    """Sync main with its upstream; return the Git or fetch validation exit code, or 0 without an upstream."""
    sys.stdout.flush()
    if not checkout_has_upstream(main_checkout):
        return 0
    git = ["git", "-C", str(main_checkout)]
    fetched = subprocess.run([*git, "fetch"], check=False)
    if fetched.returncode != 0:
        return fetched.returncode
    try:
        commit = fetched_upstream(main_checkout)
    except FetchedUpstreamError as error:
        print(f"{main_checkout}: {error}", file=sys.stderr)
        return error.exit_code
    return subprocess.run([*git, *MAIN_MERGE, commit], check=False).returncode


def check_confirmed_pr_sync(main, remote, base, repo):
    branch = checked_out_branch(main)
    if branch != base:
        held = f"branch {branch}" if branch else "a detached HEAD"
        raise LandError(f"checkout has {held}, not {base}")
    url = lane_pr.verified_remote_url(main, remote)
    if (lane_pr.github_repo(url) or "").casefold() != repo.casefold():
        raise LandError(f"upstream {remote}/{base} does not point to {repo}")
    upstream = land_git_text(
        main, "for-each-ref", "--format=%(upstream:remotename) %(upstream:remoteref)", f"refs/heads/{base}"
    )
    if upstream != f"{remote} refs/heads/{base}":
        raise LandError(f"checkout has no upstream tracking {remote}/{base}")
    land_git_text(main, "rev-parse", "--verify", "@{upstream}")
    if land_git_text(main, "--no-optional-locks", "status", "--porcelain", "-uall", "--ignore-submodules=none"):
        raise LandError("checkout has uncommitted changes")


def sync_main_after_landing(main, remote, base, landed, say):
    if not landed.pr:
        return pull_main(main)
    try:
        check_confirmed_pr_sync(main, remote, base, landed.repo)
        fetched = land_git(main, "fetch", remote, f"refs/heads/{base}")
        sys.stdout.write(fetched.stdout)
        sys.stderr.write(fetched.stderr)
        commit = fetched_upstream(main)
        check_confirmed_pr_sync(main, remote, base, landed.repo)
        merged = land_git(main, *MAIN_MERGE, commit)
    except (LandError, lane_pr.LanePRError) as error:
        say(f"warning: main checkout {main} not synced: {error}")
    else:
        sys.stdout.write(merged.stdout)
        sys.stderr.write(merged.stderr)
    return 0


def stop_message(stop, lane, main_checkout):
    """The line a stop prints: a git step failure adds the commands that inspect the two folders."""
    if isinstance(stop, GitStepError):
        quoted_lane = shlex.quote(str(lane))
        quoted_main = shlex.quote(str(main_checkout))
        return f"{stop}; inspect with `git -C {quoted_lane} status` and `git -C {quoted_main} status`"
    return str(stop)


def lane_main_checkout(lane, base=DEFAULT_BASE):
    """The main checkout of the repo that holds the lane, read from its git common dir.
    For a bare repo, returns the worktree checked out to `base`."""
    checkout = script_utils.main_checkout_dir(lane)
    if checkout is None:
        raise LandError(f"{lane} is not a worktree of a repo with a main checkout")
    if not checkout.is_bare:
        return str(checkout.folder.resolve())
    base_worktree = script_utils.branch_worktree(lane, base)
    if base_worktree is None:
        raise LandError(f"{lane} is in a bare repo with no worktree checked out on {base}")
    return str(base_worktree.resolve())


def read_land_lane_arguments(argv):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("lane")
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--remote", default=DEFAULT_REMOTE)
    parser.add_argument(LOCAL_TESTS_FLAG, action="store_true")
    parser.add_argument(SUITE_FLAG, default=None)
    return parser.parse_args(argv)


def test_source_for(local_tests):
    """LOCAL_SUITE when the run was asked to use the local suite, else GITHUB_RUN."""
    return LOCAL_SUITE if local_tests else GITHUB_RUN


def main(argv):
    if script_utils.help_requested(argv):
        print(__doc__)
        return 0
    try:
        args = read_land_lane_arguments(argv)
    except SystemExit:
        print(__doc__, file=sys.stderr)
        return 2
    lane = str(pathlib.Path(args.lane).expanduser().resolve())
    script_path = str(pathlib.Path(__file__).resolve())
    rerun_words = ["python3", script_path, lane, "--base", args.base, "--remote", args.remote]
    if args.local_tests:
        rerun_words.append(LOCAL_TESTS_FLAG)
    if args.suite:
        rerun_words.extend([SUITE_FLAG, args.suite])
    rerun_command = shlex.join(rerun_words)
    main_checkout = None
    try:
        main_checkout = lane_main_checkout(lane, args.base)
        landed = land(
            lane,
            main_checkout,
            args.remote,
            args.base,
            test_source=test_source_for(args.local_tests),
            suite_command=args.suite,
        )
    except LandError as stop:
        print(f"land_lane: {stop_message(stop, lane, main_checkout)}")
        print(f"rerun: {rerun_command}")
        return 1

    def say(text):
        print(f"land_lane: {text}")

    say(landing_summary(landed, args.remote, args.base))
    return sync_main_after_landing(main_checkout, args.remote, args.base, landed, say)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
