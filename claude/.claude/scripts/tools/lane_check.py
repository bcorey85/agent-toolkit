"""Usage: lane_check.py <lane worktree> [--base master] [--remote origin]
       lane_check.py --help

Prints what merge_gate.py's static checks say about a lane, so a refusal is fixed before the lane reports done. It
fetches <remote> and judges the lane HEAD against merge-base(<remote>/<base>, HEAD). verify-branch is left out: no
review credit exists yet when a lane runs this. A failed `excluded` check that read the protected paths names the files
the orchestrating session must read, and is not a lane failure. An `excluded` check that could not read them is a
failure (exit 1). It reads the collapse queue and writes nothing to it, and it pulls, merges and pushes nothing.

Exit codes: 0 no check failed (an `excluded` failure that read the protected paths aside), 1 a check failed or could
not run, 2 bad arguments (this text on stderr). Uncommitted changes are named last and do not change the exit code."""

import argparse
import pathlib
import sys

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(TOOLS_DIR.parent / "lib"), str(TOOLS_DIR)]
import git_calls
import land_lane
import lane_pr
import merge_gate
import script_utils

EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_USAGE = 2

PREFIX = "lane_check: "


def existing_collapse_issue(_lane, issues, _branch, finding):
    """The preview's stand-in for collapse_queue.record_collapse: it names the file's issue and writes nothing."""
    for issue in issues:
        if issue.covers(finding.path):
            return f"#{issue.number}"
    return "none open yet"


def run_checks(lane, args):
    land_lane.land_git(lane, "fetch", args.remote)
    remote_base = f"{args.remote}/{args.base}"
    base_ref = git_calls.remote_base_ref(remote_base)
    if not script_utils.is_ancestor(lane, base_ref, "HEAD"):
        merge_gate.say(f"HEAD is behind {remote_base}; the landing merges it first")
    head = land_lane.land_git_text(lane, "rev-parse", "HEAD")
    merge_base = land_lane.land_git_text(lane, "merge-base", base_ref, head)
    url = lane_pr.verified_remote_url(lane, args.remote)
    repo = lane_pr.github_repo(url)
    return merge_gate.checks_without_verify_branch(lane, merge_base, head, repo, existing_collapse_issue)


def report_results(results):
    """Print every result and return the exit code."""
    merge_gate.say(f"check {merge_gate.VERIFY_BRANCH}: not run (no review credit exists yet)")
    code = EXIT_PASSED
    for result in results:
        merge_gate.print_check(result)
        if result.passed:
            continue
        if result.name == merge_gate.EXCLUDED and not result.could_not_run:
            merge_gate.say("  not a lane failure: the orchestrating session must read these files")
            continue
        code = EXIT_FAILED
    return code


def report_uncommitted(lane):
    dirty = land_lane.dirty_files(lane)
    if not dirty:
        return
    names = ", ".join(sorted(dirty))
    merge_gate.say(
        "the tree has uncommitted changes that these results do not fully cover; commit and rerun for a full "
        f"result: {names}"
    )


def main(argv):
    if script_utils.help_requested(argv):
        print(__doc__)
        return EXIT_PASSED
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("lane")
    parser.add_argument("--base", default=land_lane.DEFAULT_BASE)
    parser.add_argument("--remote", default=land_lane.DEFAULT_REMOTE)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        print(__doc__, file=sys.stderr)
        return EXIT_USAGE
    merge_gate.PREFIX = PREFIX
    lane = str(pathlib.Path(args.lane).expanduser().resolve())
    try:
        lane, _main = merge_gate.lane_top_and_main(lane)
        results = run_checks(lane, args)
        code = report_results(results)
        report_uncommitted(lane)
    except (land_lane.LandError, lane_pr.LanePRError) as error:
        merge_gate.say(f"could not check {lane}: {error}")
        return EXIT_FAILED
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
