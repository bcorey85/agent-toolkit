"""read_run_store.py: the state files of one hillclimb read run, `<cache home>/hillclimb-reads/<run id>/`.

`run.json` holds the run's transcripts and groups; `reads.jsonl` holds one row per page print,
per accepted quote and per lost print. Those two files hold ids, print ids, session ids, paths, sizes, offsets,
hashes, agent types (a worker's holds its custom title's bracket), labels, time bounds, group names, page numbers,
shown row ranges and
the process id and start time of a print's Bash call, and no transcript text. `moments.jsonl`
(`reader_moments`) holds quotes. `steering.json` and `steering-answers.json` (`steering_answers`) hold file paths and
line numbers, and no transcript text. Standard library, `file_lock`, `page_text` and `script_utils`."""

import json
import re
import uuid
from collections.abc import Set as AbstractSet
from typing import NamedTuple

import file_lock
import script_utils
from page_text import text_hash

RUN_ID_LENGTH = 12
RUN_ID_PATTERN = re.compile(f"[0-9a-f]{{{RUN_ID_LENGTH}}}")
PRINT_ROW = "print"
QUOTE_ROW = "quote"
NOT_PRINTED = "not printed"
NO_QUOTE = "no quote"
CHANGED = "changed since it was read"
LOST = "its reader compacted after it"
NO_TRANSCRIPT = "no transcript holds its print"
NO_GROUP = "it is in no group"
LOST_ROW = "lost"
REF_PREFIX = "ref:"
PRINT_ID_LENGTH = 16
LOCK_TIMEOUT_SECONDS = 10
SCRIPT = "hillclimb_reads.py"
RUN_HEADER_PREFIX = "=== run "
PRINT_MARK = re.compile(f"print ([0-9a-f]{{{PRINT_ID_LENGTH}}})")
PRINT_MARK_BYTES = re.compile(PRINT_MARK.pattern.encode())


def print_mark(print_id):
    """The words of a page header that carry the print id: `print <id>`. `PRINT_MARK` reads them back."""
    return f"print {print_id}"


class RunStoreError(Exception):
    """A run id that names no run, or a run file that cannot be read. The message says which."""


def new_run_id():
    """A new random run id."""
    return uuid.uuid4().hex[:RUN_ID_LENGTH]


def run_dir(run_id):
    """The folder of a run. Raises RunStoreError for text that is no run id."""
    if not RUN_ID_PATTERN.fullmatch(str(run_id)):
        raise RunStoreError(f"{run_id!r} is not a run id ({RUN_ID_LENGTH} hex characters)")
    return script_utils.xdg_cache_home() / "hillclimb-reads" / run_id


def _reads_file(run_id):
    return run_dir(run_id) / "reads.jsonl"


def _is_quote_of(row, body_hash):
    return row.get("kind") == QUOTE_ROW and row.get("page_hash") == body_hash


def write_run(run_id, run):
    """Save the run's `run.json` in one atomic write."""
    folder = run_dir(run_id)
    folder.mkdir(parents=True, exist_ok=True)
    with _run_lock(run_id):
        _replace_run_file(run_id, run)


def save_shown(run_id, item, shown):
    """Save the `shown` value of one item in `run.json` and leave the rest as it is on the disk. Does nothing for a run
    or an item that is not saved."""
    if not (run_dir(run_id) / "run.json").exists():
        return
    with _run_lock(run_id):
        run = load_run(run_id)
        for entry in run["items"]:
            if entry["item"] == item:
                entry["shown"] = shown
                _replace_run_file(run_id, run)
                return


def _run_lock(run_id):
    return file_lock.hold_exclusive(run_dir(run_id) / "run.lock", LOCK_TIMEOUT_SECONDS)


def _replace_run_file(run_id, run):
    script_utils.write_text_atomically(run_dir(run_id) / "run.json", json.dumps(run, indent=1))


def load_run(run_id):
    """The run's `run.json` as a dict. Raises RunStoreError when the run is not there or does not parse."""
    run_file = run_dir(run_id) / "run.json"
    run = script_utils.read_json_object(run_file)
    if not run:
        raise RunStoreError(f"no run {run_id}: {run_file} is missing or is not a JSON object")
    problem = _shape_problem(run)
    if problem:
        raise RunStoreError(
            f"{run_file} is not a run file: {problem}; expected `items` a list and `groups` a dict "
            f"of lists of [item, first page, last page]"
        )
    return run


def _shape_problem(run):
    """What is wrong with the `items` and `groups` of a loaded run; None when both have the expected form."""
    if not isinstance(run.get("items"), list):
        return "`items` is not a list"
    groups = run.get("groups")
    if not isinstance(groups, dict):
        return "`groups` is not a dict"
    for name, ranges in groups.items():
        if not isinstance(ranges, list):
            return f"group {name} is not a list"
        for found in ranges:
            if not isinstance(found, list) or len(found) != 3:
                return f"group {name} holds {found!r}, not a [item, first, last] list"
    return None


def new_print_id():
    """A new random print id, printed in the page header and recorded with the print."""
    return uuid.uuid4().hex[:PRINT_ID_LENGTH]


def record_print(run_id, item, page, body, print_id, session, call):
    """Append the row that says page `page` (1-based) of `item`, with the text `body`, was printed whole under
    `print_id` and its stdout flushed. `session` is the CLAUDE_CODE_SESSION_ID of the call, None when it had none.
    `call` is the BashCall the print ran in, None when it is not known."""
    row = {
        "kind": PRINT_ROW,
        "item": item,
        "page": page,
        "hash": text_hash(body),
        "print_id": print_id,
        "session": session,
        "call_session": call.session if call else None,
        "call_started": call.started if call else None,
    }
    script_utils.append_jsonl(_reads_file(run_id), row)


def printed_in_call(rows, call):
    """Whether a print row of a page (an item that does not start with `ref:`) carries the BashCall `call`. `rows` is
    the list from `read_log_rows`."""
    for row in rows:
        if row.get("kind") != PRINT_ROW or str(row.get("item")).startswith(REF_PREFIX):
            continue
        if row.get("call_session") == call.session and row.get("call_started") == call.started:
            return True
    return False


def record_lost(run_id, print_row):
    """Append the row that says the reader of the print `print_row` compacted after it."""
    row = {
        "kind": LOST_ROW,
        "item": print_row.get("item"),
        "page": print_row.get("page"),
        "print_id": print_row.get("print_id"),
    }
    script_utils.append_jsonl(_reads_file(run_id), row)


def record_quote(run_id, item, page, quote, body):
    """Append the row for a quote that is on the page `body`: its offset, length and hash, never its text."""
    row = {
        "kind": QUOTE_ROW,
        "item": item,
        "page": page,
        "page_hash": text_hash(body),
        "offset": body.rfind(quote),
        "length": len(quote),
        "hash": text_hash(quote),
    }
    script_utils.append_jsonl(_reads_file(run_id), row)


def read_log_rows(run_id):
    """The rows of `reads.jsonl`, in order. Raises RunStoreError for a line that is not a JSON object."""
    return read_state_rows(_reads_file(run_id))


def read_state_rows(rows_file):
    """The rows of a JSON-lines state file, in order; [] when the file is absent. Raises RunStoreError for a line that
    is not a JSON object."""
    try:
        text = rows_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except OSError as error:
        raise RunStoreError(f"{rows_file} cannot be read: {error}") from error
    return [row for _, row in numbered_json_objects(text, rows_file, "one JSON object per line")]


def numbered_json_objects(text, source, expected):
    """(line number from 1, dict) for each non-blank line of `text`, split on newlines only. Raises RunStoreError
    naming `source`, the line number and the `expected` form for a line that is not JSON or not an object."""
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except ValueError as error:
            raise RunStoreError(f"{source} line {number}: not JSON ({error}); expected {expected}") from error
        if not isinstance(parsed, dict):
            raise RunStoreError(f"{source} line {number}: not a JSON object; expected {expected}")
        yield number, parsed


def index_rows(rows):
    """The rows by (item, page), for a check of many pages."""
    index = {}
    for row in rows:
        index.setdefault((row.get("item"), row.get("page")), []).append(row)
    return index


def lost_print_ids(rows):
    """The set of print ids that a `lost` row of `rows` (a list of rows) names."""
    return {row.get("print_id") for row in rows if row.get("kind") == LOST_ROW}


def unlost_prints(rows):
    """The print rows of `rows` (a list of rows) that have a print id and no `lost` row, in order."""
    lost_ids = lost_print_ids(rows)
    return [
        row for row in rows if row.get("kind") == PRINT_ROW and row.get("print_id") and row["print_id"] not in lost_ids
    ]


class PageEvidence(NamedTuple):
    """Live prints in log order and the prefix followed by a valid quote. Only that prefix counts."""

    unread_reason: str | None
    live_prints: list
    counted_prints: list


def page_evidence(rows, item, page, body, not_held: AbstractSet = frozenset()):
    """Judge the current page against its indexed rows. A lost row cancels even an earlier quoted print."""
    page_rows = rows.get((item, page), [])
    if not page_rows:
        return PageEvidence(NOT_PRINTED, [], [])
    lost = lost_print_ids(page_rows)
    body_hash = text_hash(body)
    live = []
    counted = 0
    quote_problem = NO_QUOTE
    rejected = set()
    for row in page_rows:
        if row.get("kind") == PRINT_ROW:
            if row.get("hash") != body_hash:
                rejected.add(CHANGED)
            elif row.get("print_id") in lost:
                rejected.add(LOST)
            elif row.get("print_id") in not_held:
                rejected.add(NO_TRANSCRIPT)
            else:
                live.append(row)
        elif live and _is_quote_of(row, body_hash):
            if _quote_holds(row, body):
                counted = len(live)
            else:
                quote_problem = CHANGED
    if live:
        return PageEvidence(None if counted else quote_problem, live, live[:counted])
    # Report the print that came closest to counting: matching and unlost beats matching but lost.
    reason = next((why for why in (NO_TRANSCRIPT, LOST, CHANGED) if why in rejected), NOT_PRINTED)
    return PageEvidence(reason, [], [])


def unread_reason(rows, item, page, body, not_held: AbstractSet = frozenset()):
    """None when a live print has a valid later quote; otherwise why the page is unread."""
    return page_evidence(rows, item, page, body, not_held).unread_reason


def is_printed(rows, item, page, body, not_held: AbstractSet = frozenset()):
    """Whether a print of the current text is live, quoted or not."""
    return bool(page_evidence(rows, item, page, body, not_held).live_prints)


def _quote_holds(row, body):
    offset = row.get("offset")
    length = row.get("length")
    if not isinstance(offset, int) or not isinstance(length, int) or offset < 0:
        return False
    return text_hash(body[offset : offset + length]) == row.get("hash")
