"""reader_compaction.py: which prints of a hillclimb run a compacted reader lost. A print id is in the page header, so
it is in the tool_result row that carried the page to the reader. A print is lost when a `compact_boundary` system row
or an `isCompactSummary` row follows that row in the same transcript file. The transcripts of a session are its
top-level file and its subagent files (`run_transcripts.every_transcript_of`). Standard library, `run_transcripts`,
`read_run_store`, `script_utils`, `transcript_lines` and `transcript_rows`."""

import collections
import pathlib
import re
import time

import read_run_store
import run_transcripts
import script_utils
import transcript_lines
import transcript_rows

LOST = "lost"
HELD = "held"
NO_TRANSCRIPT_HOLDS = "no transcript holds it"
NOT_LOOKED_UP = "not looked up"
COMPACT_BOUNDARY = "compact_boundary"
TOOL_RESULT_WORD = b"tool_result"
GENERIC_WORD = b"GENERIC"
COMPACT_WORDS = (COMPACT_BOUNDARY.encode(), b"isCompactSummary", b"CHECKPOINT")
VERDICT_PRIORITY = {NOT_LOOKED_UP: 0, NO_TRANSCRIPT_HOLDS: 1, HELD: 2, LOST: 3}
PRINT_HEADER = read_run_store.PRINT_MARK_BYTES
CONVERSATION_TYPES = (*script_utils.CONVERSATION_RECORD_TYPES, "USER_INPUT", "PLANNER_RESPONSE")
SCRIPT_BYTES = re.escape(read_run_store.SCRIPT.encode())
RUN_HEADER_BYTES = read_run_store.RUN_HEADER_PREFIX.encode()
TRANSCRIPT_WAIT_SECONDS = 5
TRANSCRIPT_POLL_SECONDS = 0.5


def _merge_fallback_verdicts(verdicts, updates):
    for print_id, verdict in updates.items():
        current = verdicts.get(print_id, NOT_LOOKED_UP)
        if verdict in (HELD, LOST) and VERDICT_PRIORITY[verdict] > VERDICT_PRIORITY[current]:
            verdicts[print_id] = verdict


def look_up(prints, since_epoch=None, fallback_sessions=()):
    """{print id: verdict} for each print of `prints`, a list of dicts with `print_id` and `session` (None when the call
    had no session id). A verdict is LOST, HELD (a transcript holds it and no compaction follows), NO_TRANSCRIPT_HOLDS
    (the session has transcripts and none holds it, or all were last written before `since_epoch` and are not opened)
    or NOT_LOOKED_UP (no session id, or the session has no transcript). When a print has no `session`,
    `fallback_sessions` are searched if given, upgrading NOT_LOOKED_UP only when a transcript holds the print."""
    by_session = collections.defaultdict(set)
    unscoped = set()
    verdicts = {}
    for print_row in prints:
        session = print_row.get("session")
        if not session:
            unscoped.add(print_row["print_id"])
            verdicts[print_row["print_id"]] = NOT_LOOKED_UP
            continue
        by_session[session].add(print_row["print_id"])
    for session, print_ids in by_session.items():
        verdicts.update(_session_verdicts(session, print_ids, since_epoch))
    if unscoped and fallback_sessions:
        for session in fallback_sessions:
            _merge_fallback_verdicts(verdicts, _session_verdicts(session, unscoped, since_epoch))
    return verdicts


def _session_verdicts(session, print_ids, since_epoch):
    files = [transcript.path for transcript in run_transcripts.every_transcript_of(session)]
    if not files:
        return dict.fromkeys(print_ids, NOT_LOOKED_UP)
    verdicts = dict.fromkeys(print_ids, NO_TRANSCRIPT_HOLDS)
    for file in files:
        if run_transcripts.written_before(file, since_epoch):
            continue
        try:
            lines = file.read_bytes().split(b"\n")
        except OSError:
            continue
        for print_id, verdict in file_verdicts(lines, print_ids).items():
            if verdicts[print_id] != LOST:
                verdicts[print_id] = verdict
    return verdicts


def file_verdicts(lines, print_ids):
    """{print id: LOST or HELD} for the ids that a tool_result line of `lines` holds: LOST when a compaction row
    follows that line."""
    positions = print_positions(lines, print_ids)
    if not positions:
        return {}
    last_compaction = max(compaction_positions(lines), default=-1)
    return {print_id: LOST if last_compaction > number else HELD for print_id, number in positions.items()}


def print_positions(lines, print_ids):
    """{print id: the index of the first line of `lines` that is a tool_result row holding it} for the ids that some
    line holds."""
    wanted = set(print_ids)
    found = {}
    for number, line in enumerate(lines):
        if TOOL_RESULT_WORD not in line and GENERIC_WORD not in line:
            continue
        header_ids = {match.decode() for match in PRINT_HEADER.findall(line)}
        if not header_ids & wanted:
            continue
        row = transcript_lines.parse_object(line)
        if row is None:
            continue
        for print_id in _ids_in_tool_results(row, wanted):
            found.setdefault(print_id, number)
    return found


def compaction_positions(lines):
    """The indexes of the lines of `lines` that are a compaction row: a `system` row with the subtype
    `compact_boundary`, or a row with `isCompactSummary` true."""
    found = []
    for number, line in enumerate(lines):
        if not any(word in line for word in COMPACT_WORDS):
            continue
        row = transcript_lines.parse_object(line)
        if row is not None and is_compaction_row(row):
            found.append(number)
    return found


def is_compaction_row(row):
    """Whether a parsed transcript row is a compaction boundary, compaction summary, or agy CHECKPOINT."""
    if row.get("type") == "system" and row.get("subtype") == COMPACT_BOUNDARY:
        return True
    if row.get("type") == "CHECKPOINT":
        return True
    return row.get("isCompactSummary") is True


def _ids_in_tool_results(row, print_ids):
    held = set()
    for block in script_utils.record_blocks(row, "tool_result"):
        content = str(block.get("content"))
        content_ids = set(read_run_store.PRINT_MARK.findall(content))
        held.update(content_ids & print_ids)
    if row.get("type") == "GENERIC":
        content = row.get("content")
        if isinstance(content, str):
            content_ids = set(read_run_store.PRINT_MARK.findall(content))
            held.update(content_ids & print_ids)
    return held


def not_looked_up_line(pages):
    """The one check line for the pages whose reader was not looked up; None when there are none."""
    if not pages:
        return None
    return (
        f"note: {pages} pages counted read with no look at their reader (the call had no session id, or the "
        "session has no transcript)"
    )


def _is_own_reader_bytes(raw, run_id, print_ids):
    """Whether transcript bytes belong to a reader subagent of `run_id`."""
    run_bytes = run_id.encode()
    if run_bytes in raw and (
        b"for run " + run_bytes in raw
        or RUN_HEADER_BYTES + run_bytes + b" " in raw
        or re.search(SCRIPT_BYTES + rb"\s+(?:next|show|quote|moments)\s+" + run_bytes, raw)
    ):
        return True
    if not print_ids:
        return False
    return any(match.decode() in print_ids for match in PRINT_HEADER.findall(raw))


def _started_after_until(raw, until_epoch):
    """Whether the transcript's first conversation row is stamped after `until_epoch`."""
    if until_epoch is None:
        return False
    for row in transcript_rows.transcript_rows(raw):
        record = row.record
        if isinstance(record, dict) and record.get("type") in CONVERSATION_TYPES:
            return row.epoch is not None and row.epoch > until_epoch
    return False


def is_excluded_new_subagent(entry, run_id, until_epoch, print_ids):
    """Whether a newly discovered subagent entry is this run's own reader or started after `until_epoch`."""
    if entry.get("top_level"):
        return False
    try:
        raw = pathlib.Path(entry["path"]).read_bytes()
    except OSError:
        return False
    return _is_own_reader_bytes(raw, run_id, print_ids) or _started_after_until(raw, until_epoch)


def run_print_ids(run_id):
    """All print ids recorded in `reads.jsonl` for `run_id`."""
    rows = read_run_store.read_log_rows(run_id)
    return {row["print_id"] for row in rows if row.get("kind") == read_run_store.PRINT_ROW and row.get("print_id")}


def partition_new_entries(run, entries):
    """Split newly discovered transcript entries into `(kept, excluded)` for `run`."""
    print_ids = run_print_ids(run["run_id"])
    kept = []
    excluded = []
    for entry in entries:
        if is_excluded_new_subagent(entry, run["run_id"], run["until_epoch"], print_ids):
            excluded.append(entry)
        else:
            kept.append(entry)
    return kept, excluded


def fallback_sessions_of(run):
    """Sessions of the run to search when a print row carries no session id (for example in agy, where
    CLAUDE_CODE_SESSION_ID is unset)."""
    scope = run.get("scope") or {}
    sessions = []
    for candidate in (scope.get("current"), *(scope.get("explicit") or ())):
        if candidate and candidate not in sessions:
            sessions.append(candidate)
    return sessions


def verdict_for_prints(prints, verdicts):
    """HELD when any counted print was held, else the first verdict; None when no print counts."""
    found = [verdicts.get(row.get("print_id")) for row in prints]
    if HELD in found:
        return HELD
    return found[0] if found else None


class ReadLog:
    """Indexed read-log rows and reader compaction verdicts for one run."""

    def __init__(self, run, *, record_lost=False):
        self.run_id = run["run_id"]
        self.since_epoch = run["since_epoch"]
        self.fallback_sessions = fallback_sessions_of(run)
        prints = self._look_up_prints()
        if record_lost:
            for print_row in prints:
                if self.verdicts.get(print_row["print_id"]) == LOST:
                    read_run_store.record_lost(self.run_id, print_row)
            self.reload_rows()

    def _look_up_prints(self):
        """Read the rows and judge each print that is not lost; returns those print rows."""
        rows = read_run_store.read_log_rows(self.run_id)
        prints = read_run_store.unlost_prints(rows)
        self.rows = read_run_store.index_rows(rows)
        self.verdicts = look_up(prints, self.since_epoch, self.fallback_sessions)
        self.not_held = {pid for pid, verdict in self.verdicts.items() if verdict == NO_TRANSCRIPT_HOLDS}
        return prints

    def evidence_after_wait(self, item, page, body):
        """The page's evidence, looked up again for a few seconds while no transcript holds its print: a reader's
        transcript file can lag behind the page it just printed."""
        deadline = time.monotonic() + TRANSCRIPT_WAIT_SECONDS
        evidence = self.evidence(item, page, body)
        while evidence.unread_reason == read_run_store.NO_TRANSCRIPT and time.monotonic() < deadline:
            time.sleep(TRANSCRIPT_POLL_SECONDS)
            self._look_up_prints()
            evidence = self.evidence(item, page, body)
        return evidence

    def reload_rows(self):
        self.rows = read_run_store.index_rows(read_run_store.read_log_rows(self.run_id))

    def evidence(self, item, page, body):
        return read_run_store.page_evidence(self.rows, item, page, body, self.not_held)

    def counting_verdict(self, evidence):
        return verdict_for_prints(evidence.counted_prints, self.verdicts)
