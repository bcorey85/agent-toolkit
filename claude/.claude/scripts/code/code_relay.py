#!/usr/bin/env python3
"""Print the last stop of a /review (review-run) or /review findings= code-fork for the main session to say word for
word.

    python3 ~/.claude/scripts/code/code_relay.py [--repo <path>]

Run after the Skill call returns. It reads the run folder of <path>, by default the current directory's. The fork writes
every stop to review-stop.md in the run folder (code_run_folder.phase_dir) before it hands back; this prints it between
USER TEXT markers. The stop.md in the same folder is a /code phase's and is never read.
When review-stop.prev.md (the review-stop.md that `write_stop.py --start` moved aside) is newer, the run wrote no new
stop: it exits 1 and writes nothing, unless that stop is a bounced stop not yet relayed (below).
A stop with a `To go on:` line waits on the user: the rule says to make no other tool call. A stop without one is a
finished run: the rule says to go on with the invoking skill's next step when a skill the main session is running
invoked it, otherwise to make no other tool call. The relayed stop's name and mtime go in
<run folder>/relayed, so a second relay of the same stop exits 1.
Every exit 1 where the run wrote no new stop (no stop file, only a moved-aside one, or a stop relayed already) prints
NO_STOP_RULE on stderr.
A stop that waits on the user, in a tree whose source changed after the session's clean review (and no commit since),
is not relayed: the rule sends the main session back through the `To go on:` line to re-run the review round, and
`relayed` stays unwritten. The stop's stamp goes in <run folder>/bounced, so the same stop, relayed again after the
resume wrote no new stop, relays to the user with a first line in the USER TEXT block that says the tree changed
after the converged review. A bounced stop that `write_stop.py --start` moved aside since relays the same way, from the
moved file.
"""

import argparse
import os
import pathlib
import sys

sys.path[:0] = [
    str(pathlib.Path(__file__).resolve().parent),
    str(pathlib.Path(__file__).resolve().parent.parent / "lib"),
]
import code_run_folder
import iso_time
import review_credit
import script_utils
from stop_file_names import PREVIOUS_NAMES, REVIEW_STOP_FILE
from stop_lines import go_on_line

RELAYED_FILE = "relayed"
BOUNCED_FILE = "bounced"
PREVIOUS_REVIEW_STOP_FILE = PREVIOUS_NAMES[REVIEW_STOP_FILE]
RULE = (
    "Say the text between the markers as your whole reply, word for word. Make no other tool call before the "
    "user's next message: no search, read, edit or check of the fork's work. A fix goes back through "
    "the stop's `To go on:` line."
)
FINISHED_RULE = (
    "Say the text between the markers word for word. The run is finished: when a skill you are running "
    "invoked this one, go on with that skill's next step; otherwise make no other tool call."
)
RE_REVIEW_FEEDBACK = "Re-run the review round on the current tree: files changed after the review converged."
RE_REVIEW_RULE = (
    "Do not say the stop. Run the command on the stop's `To go on:` line below with this feedback, "
    f"then relay again.\nFeedback: {RE_REVIEW_FEEDBACK}\n"
)
UNREVIEWED_NOTE = "The tree changed after the converged review; this stop is unreviewed."
NO_STOP_RULE = (
    "Relay the Skill result in place of a stop. When the Skill result has a `To go on:` line, it waits "
    "on the user: say it word for word as your whole reply and make no other tool call. Otherwise the "
    "run is finished: when a skill you are running invoked this one, go on with that skill's next step; "
    "otherwise say the Skill result word for word and make no other tool call."
)


def newest_stop(folder):
    """The review stop of the run folder, or the moved-aside one when it is newer: the fork then wrote no new stop."""
    stops = [folder / name for name in (REVIEW_STOP_FILE, PREVIOUS_REVIEW_STOP_FILE) if (folder / name).is_file()]
    if not stops:
        return None
    return max(stops, key=lambda stop: stop.stat().st_mtime_ns)


def credited_after_commit(row, session, committed_at):
    """True when `row` is this session's credit, written at least one second after the HEAD commit."""
    if row.get("by") != session:
        return False
    written = row.get("at")
    if not isinstance(written, str):
        return False
    try:
        written_at = iso_time.parse_iso_timestamp(written).timestamp()
    except ValueError:
        return False
    return written_at >= committed_at + 1


def edited_after_clean_review(repo):
    """True when the session's review credit for `repo` was written after the HEAD commit, and the work tree no longer
    matches a credited one. Fail-open on purpose: no session id, no repo, no commit, no credit row of the session or a
    tree that cannot be fingerprinted means the stop relays as it always has."""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session:
        return False
    top_path = script_utils.repo_root(repo)
    if top_path is None:
        return False

    top = str(top_path)
    committed_at = script_utils.head_commit_time(top)
    if committed_at is None:
        return False
    rows = review_credit.credit_rows(top)
    kept = [row for row in rows if credited_after_commit(row, session, committed_at)]
    if not kept:
        return False
    newest_base_ref = kept[-1].get("base_ref")
    if not isinstance(newest_base_ref, str):
        return False
    # A tree that cannot be fingerprinted never matches, so every stop there would read as edited and bounce once
    # before reaching the user.
    fingerprint = review_credit.code_fingerprint(top, newest_base_ref, target=None)
    if fingerprint is None:
        return False
    checked = review_credit.check_credit(top, target=None)
    return checked.status != review_credit.CREDIT_MATCHED


def is_stamped(stamp_file, stamp):
    return stamp_file.is_file() and stamp_file.read_text().strip() == stamp


def user_text_reply(repo, text, add_unreviewed_note):
    """(0, reply) that relays `text` to the user. The unreviewed note is added only to a stop that waits on the user,
    when `add_unreviewed_note` is set and the tree is still edited after the clean review."""
    waits = go_on_line(text) is not None
    if waits and add_unreviewed_note and edited_after_clean_review(repo):
        text = f"{UNREVIEWED_NOTE}\n\n{text}"
    rule = RULE if waits else FINISHED_RULE
    return 0, f"{rule}\n-----BEGIN USER TEXT-----\n{text}\n-----END USER TEXT-----"


def relay(repo):
    """(exit code, text) for the review stop in the run folder of `repo`."""
    folder = code_run_folder.phase_dir(repo)
    stop = newest_stop(folder)
    if stop is None:
        return 1, f"code_relay: no stop file in {folder}. {NO_STOP_RULE}"
    moved_aside = stop.name == PREVIOUS_REVIEW_STOP_FILE
    stamp = f"{REVIEW_STOP_FILE} {stop.stat().st_mtime_ns}"
    relayed = folder / RELAYED_FILE
    bounced = folder / BOUNCED_FILE
    already_bounced = is_stamped(bounced, stamp)
    already_relayed = is_stamped(relayed, stamp)
    if moved_aside and (not already_bounced or already_relayed):
        return (
            1,
            f"code_relay: {stop} is the stop write_stop moved aside, so this run wrote no new stop. {NO_STOP_RULE}",
        )
    if already_relayed:
        return 1, f"code_relay: {stop} was relayed already, so this run wrote no new stop. {NO_STOP_RULE}"

    text = stop.read_text().strip()
    go_on = go_on_line(text)
    waits = go_on is not None
    # A stop bounced once relays on the next call: a resume that wrote no new stop would bounce it forever.
    if waits and not already_bounced and edited_after_clean_review(repo):
        script_utils.write_text_atomically(bounced, stamp + "\n")
        return 0, RE_REVIEW_RULE + go_on
    script_utils.write_text_atomically(relayed, stamp + "\n")
    return user_text_reply(repo, text, add_unreviewed_note=already_bounced)


def main(argv):
    parser = argparse.ArgumentParser(usage="python3 ~/.claude/scripts/code/code_relay.py [--repo <path>]")
    parser.add_argument("--repo", metavar="PATH")
    args = parser.parse_args(argv[1:])
    repo = os.getcwd() if args.repo is None else args.repo
    code, text = relay(repo)
    print(text, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
