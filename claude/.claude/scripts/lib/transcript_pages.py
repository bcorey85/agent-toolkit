"""Render selected transcript rows as paged text. Summarize base64 image data and retain repeated blocks for lookup."""

import bisect
import hashlib
import json
import re

import agy_transcripts
import script_utils
import steering_files
import stored_result
from page_text import (
    OPEN_WINDOW as OPEN_WINDOW,
)
from page_text import (
    PAGE_BYTES as PAGE_BYTES,
)
from page_text import (
    PAGE_CHARS as PAGE_CHARS,
)
from page_text import (
    QUOTE_MIN_CHARS as QUOTE_MIN_CHARS,
)
from page_text import (
    QUOTE_TAIL_CHARS as QUOTE_TAIL_CHARS,
)
from page_text import (
    Rendering as Rendering,
)
from page_text import (
    Window as Window,
)
from page_text import (
    check_quote as check_quote,
)
from page_text import (
    escape_text as escape_text,
)
from page_text import (
    first_line,
    image_note,
    json_text,
    walk_strings,
)
from page_text import (
    page_spans as page_spans,
)
from page_text import (
    plain_rendering as plain_rendering,
)
from page_text import (
    ref_of as ref_of,
)
from page_text import (
    scrub_base64_text as scrub_base64_text,
)
from page_text import (
    text_hash as text_hash,
)
from page_text import (
    utf8_size as utf8_size,
)
from transcript_rows import (
    RowClock as RowClock,
)
from transcript_rows import (
    TranscriptRow as TranscriptRow,
)
from transcript_rows import (
    first_timestamp as first_timestamp,
)
from transcript_rows import (
    is_silent_hook as is_silent_hook,
)
from transcript_rows import (
    transcript_rows as transcript_rows,
)

REPEAT_MIN_CHARS = 400
TRANSPORT_STRING_MIN = 60
FULL_LENGTH_FIELDS = ("wireToolInputs", "planContent")
PAGE_SLOT_WIDTH = 5

TEXT_FIELD_KINDS = ("system", "queue-operation")
PRINTING_TRANSPORT_KINDS = (
    "api-request",
    "last-prompt",
    "ai-title",
    "custom-title",
    "file-history-snapshot",
    "file-history-delta",
)
LEFT_OUT_TRANSPORT_KINDS = (
    "data-flow-records",
    "data-flow-incomplete",
    "session-owner",
    "atis-latch",
    "mode",
    "permission-mode",
    "agent-name",
    "agent-setting",
    "cost-state",
    "derived-from",
    "tools-used",
    "api-request-blob",
    "api-request-shape",
)
LEFT_OUT_ATTACHMENTS = ("prompt_snapshot", "deferred_tools_record")
SILENT_HOOK_KIND = "silent hook_success"
NO_ANCHOR_KIND = "no anchor near"
HEADER_META_KEYS = ("type", "timestamp", "isSidechain", "isMeta", "isCompactSummary")
UNSHOWN_META_KEYS = ("cwd", "version", "gitBranch", "userType", "entrypoint", "slug")
ROW_META_KEYS = (*HEADER_META_KEYS, *UNSHOWN_META_KEYS)
METADATA_KIND = "row metadata"
RENDERED_KEYS = ("rendered", "renderedInHumanTurn")
IDS_KIND = "ids"
NON_TEXT_KIND = "non-text fields"
DIGEST_PATH = re.compile(r"(?:hash|digest)(?:\[\d+\])*$", re.IGNORECASE)
HEX_STRING = re.compile(r"[0-9a-fA-F]{32,}")
CHUNK_JOIN_CHARS = 200000
CHUNK_SEPARATOR = "\x00"


def no_stored_files(name):
    """A stored-file reader that finds nothing."""
    return None


def render_transcript(raw, window=OPEN_WINDOW, stored_text=no_stored_files, shown_rows=None):
    """The Rendering of transcript bytes. `stored_text(name)` gives a stored result's text by file name, or None.
    `shown_rows` holds the row numbers to print (None: every row); each run of other rows prints as one gap line and
    counts as left out."""
    renderer = _Renderer(window, stored_text, shown_rows)
    renderer.read(raw)
    draft_text = renderer.joined(lambda offset: "0" * PAGE_SLOT_WIDTH)
    starts = [start for start, _end in page_spans(draft_text)]

    def page_number(offset):
        return f"{bisect.bisect_right(starts, offset):0{PAGE_SLOT_WIDTH}d}"

    text = renderer.joined(page_number)
    spans = page_spans(text)
    blocks = {ref: text[start:end] for ref, (start, end) in renderer.spans.items()}
    blocks.update(renderer.row_texts)
    return Rendering(
        text,
        spans,
        renderer.row_starts,
        renderer.left_out,
        blocks,
        renderer.named_stored,
        renderer.steering_named,
        renderer.first_time,
        renderer.last_time,
    )


class _PageSlot:
    """The place in the stream where a pointer names the page that first printed its block: a fixed width, so the
    pages are the same before and after the number is known."""

    def __init__(self, offset):
        self.offset = offset


class _Renderer:
    def __init__(self, window, stored_text, shown_rows=None):
        self.window = window
        self.shown_rows = shown_rows
        self.gap = None
        self.stored_text = stored_text
        self.parts = []
        self.length = 0
        self.expanded = []
        self.row_starts = []
        self.left_out = {}
        self.counted = set()
        self.spans = {}
        self.row_texts = {}
        self.first_offsets = {}
        self.named_stored = set()
        self.steering_named = set()
        self.seen_texts = set()
        self.segments = []
        self.pending = []
        self.pending_chars = 0
        self.held_hits = set()
        self.seen_rows = {}
        self.row_number = 0
        self.first_time = None
        self.last_time = None

    def joined(self, page_number):
        """The stream with each page slot written by `page_number(offset)`."""
        return "".join(page_number(part.offset) if isinstance(part, _PageSlot) else part for part in self.parts)

    def read(self, raw):
        for row in transcript_rows(raw):
            self._row(row)
        self._close_gap()

    def _close_gap(self):
        if self.gap is None:
            return
        first, last = self.gap
        self.gap = None
        self._emit(f"[rows #{first}-#{last}: no anchor near, not shown]\n")

    def _emit(self, text, expanded=None):
        """Print `text` escaped. `expanded` is what stands for it in the whole text of the row (a pointer stands for
        its block); it is `text` when not given."""
        text = escape_text(text)
        self.parts.append(text)
        self.length += len(text)
        self.expanded.append(text if expanded is None else expanded)

    def _emit_page_slot(self, offset):
        self.parts.append(_PageSlot(offset))
        self.length += PAGE_SLOT_WIDTH

    def _count_left_out(self, kind, size):
        entry = self.left_out.setdefault(kind, [0, 0])
        if (self.row_number, kind) not in self.counted:
            self.counted.add((self.row_number, kind))
            entry[0] += 1
        entry[1] += size

    def _row(self, row):
        number, line, record, time_text = row.number, row.line, row.record, row.time_text
        unfinished = row.unfinished
        row_epoch = row.epoch
        self.row_number = number
        if record is not None:
            self.named_stored.update(stored_result.stored_names(record))
        if not self.window.is_after(row_epoch):
            self.steering_named.update(steering_files.names_in_row(record))
        if not self.window.holds(row_epoch):
            self._count_left_out("outside window", len(line))
            return
        self.first_time = self.first_time or time_text
        self.last_time = time_text or self.last_time
        if self.shown_rows is not None and number not in self.shown_rows:
            self._count_left_out(NO_ANCHOR_KIND, len(line))
            first = number if self.gap is None else self.gap[0]
            self.gap = (first, number)
            return
        self._close_gap()
        self.row_starts.append((self.length, number))
        self._rendered_row(number, line, record, time_text, unfinished)

    def _rendered_row(self, number, line, record, time_text, unfinished):
        kind = str(record.get("type", "unknown")) if record is not None else "malformed"
        if unfinished:
            kind = "unfinished"
        self._emit(f"#{number} {time_text or '-'} {kind}{_flags(record)}\n")
        if kind in LEFT_OUT_TRANSPORT_KINDS:
            self._count_left_out(kind, len(line))
            return
        left_out_attachment = _left_out_attachment_type(record)
        if left_out_attachment:
            self._count_left_out(left_out_attachment, len(line))
            return
        row_hash = hashlib.sha256(line).hexdigest()
        if row_hash in self.seen_rows:
            self._row_pointer(row_hash)
            return
        body_start = self.length
        self.expanded = []
        if record is None:
            self._emit_block("raw", line.decode("utf-8", errors="surrogateescape"), undecodable=True)
        else:
            self._body(kind, line, record)
        if self.length == body_start:
            return
        row_text = "".join(self.expanded)
        self.seen_rows[row_hash] = (number, kind, first_line(row_text), len(row_text), body_start)
        self.row_texts[ref_of(row_hash)] = row_text

    def _row_pointer(self, row_hash):
        first_number, first_kind, preview, size, body_start = self.seen_rows[row_hash]
        self._emit(
            f"[repeat row: same bytes as #{first_number} · {first_kind} · first line: {preview!r} · "
            f"{size} characters · ref {ref_of(row_hash)} · first printed on page "
        )
        self._emit_page_slot(body_start)
        self._emit("]\n")

    def _body(self, kind, line, record):
        if kind in script_utils.CONVERSATION_RECORD_TYPES:
            self._conversation(record)
        elif agy_transcripts.is_agy_record(record):
            self._agy_row(kind, record)
        elif kind == "attachment":
            self._attachment(record)
        elif kind in TEXT_FIELD_KINDS:
            self._printed_strings(kind, line, record, 0)
        elif kind in PRINTING_TRANSPORT_KINDS:
            self._printed_strings(kind, line, record, TRANSPORT_STRING_MIN)
        else:
            self._emit_block("json", json_text(record))

    def _agy_row(self, kind, record):
        usage_fields = {k: record[k] for k in ("input_tokens", "cache_read_tokens", "output_tokens") if k in record}
        if usage_fields:
            usage_size = utf8_size(json_text(usage_fields))
            self._count_left_out("usage", usage_size)
        if kind == "PLANNER_RESPONSE":
            self._agy_planner(record)
        elif kind == "GENERIC":
            self._agy_generic(record)
        else:
            content = record.get("content")
            if isinstance(content, str) and content:
                self._emit_block("text", content)
            elif content is not None:
                self._emit_block("json", json_text(content))

    def _agy_planner(self, record):
        thinking = record.get("thinking")
        if isinstance(thinking, str) and thinking:
            self._emit("[thinking]\n")
            self._emit_block("thinking", thinking)
        content = record.get("content")
        if isinstance(content, str) and content:
            self._emit_block("text", content)
        for tool_call in record.get("tool_calls") or []:
            if not isinstance(tool_call, dict):
                self._emit_block("json", json_text(tool_call))
                continue
            name = tool_call.get("name", "")
            args = agy_transcripts.decode_tool_args(tool_call.get("args"))
            self._tool_use({"name": name, "input": args})

    def _agy_generic(self, record):
        error = record.get("error")
        self._emit("[tool_result is_error]\n" if error else "[tool_result]\n")
        content = record.get("content")
        if isinstance(content, str) and content:
            self._emit_block("tool_result", content)
        elif content is not None:
            self._emit_block("tool_result", json_text(content))
        if error:
            self._emit_block("tool_result", error if isinstance(error, str) else json_text(error))

    def _printed_strings(self, kind, line, record, minimum):
        """Print each string of the row that is at least `minimum` characters and, for a transport row, equals no
        printed text; the ids and, for a transport row, the rest are counted as left out."""
        fields = {key: value for key, value in record.items() if key not in ROW_META_KEYS}
        ids = []
        others = []
        printed_bytes = 0
        for path, text in walk_strings(fields, ids=ids, others=others):
            escaped = escape_text(text)
            held_elsewhere = bool(minimum) and self._is_printed(escaped)
            if len(text) < minimum or not text or held_elsewhere or (minimum and _is_digest(path, text)):
                continue
            self._emit(f"{path}: ")
            self._emit_block(kind, text)
            printed_bytes += utf8_size(text)
        self._count_dropped(ids, [] if minimum else others)
        if minimum:
            line_size = len(line)
            left_out_bytes = max(line_size - printed_bytes, 0)
            self._count_left_out(kind, left_out_bytes)
        else:
            self._count_row_metadata(record)

    def _count_row_metadata(self, record):
        """Count the string values of the row keys that the row header does not show as left out."""
        metadata_bytes = 0
        for key in UNSHOWN_META_KEYS:
            value = record.get(key)
            if isinstance(value, str):
                metadata_bytes += utf8_size(value)
        if metadata_bytes:
            self._count_left_out(METADATA_KIND, metadata_bytes)

    def _count_dropped(self, ids, others):
        """Count the ids and the values that are no text of a row as left out."""
        if ids:
            ids_size = sum(utf8_size(text) for text in ids)
            self._count_left_out(IDS_KIND, ids_size)
        if others:
            other_texts = [json.dumps(value) for value in others]
            others_size = sum(utf8_size(text) for text in other_texts)
            self._count_left_out(NON_TEXT_KIND, others_size)

    def _conversation(self, record):
        message = record.get("message")
        if not isinstance(message, dict):
            self._emit_block("json", json_text(record))
            self._print_stored_files(record)
            return
        if "usage" in message:
            usage_size = utf8_size(json_text(message["usage"]))
            self._count_left_out("usage", usage_size)
        self._unprinted_fields(message, ("content", "usage"))
        content = message.get("content")
        if isinstance(content, str):
            self._emit_block("text", content)
        elif isinstance(content, list):
            for item in content:
                self._content_item(item)
        elif content is not None:
            self._emit_block("json", json_text(content))
        self._tool_use_result(record)
        self._unprinted_fields(record, (*ROW_META_KEYS, "message", "toolUseResult"))
        self._count_row_metadata(record)

    def _unprinted_fields(self, item, handled_keys):
        """Print or count the fields of a row, message or content block other than `handled_keys`, which its
        caller prints, counts or drops. Print each string that no printed text holds, when it has 60 characters or
        more or sits under a key of FULL_LENGTH_FIELDS (any length). Count the copies of printed text as "row field
        copy", the other short strings as "short row field", then the ids and the values that are no text. A short
        string is a copy only when it equals a printed text."""
        fields = {key: value for key, value in item.items() if key not in handled_keys}
        ids = []
        others = []
        copy_bytes = 0
        short_bytes = 0
        for path, text in walk_strings(fields, ids=ids, others=others):
            must_print = len(text) >= TRANSPORT_STRING_MIN or _prints_at_any_length(path)
            if must_print and self._held_elsewhere(text):
                copy_bytes += utf8_size(text)
            elif must_print:
                self._emit(f"{path}: ")
                self._emit_block("row field", text)
            elif self._is_printed(escape_text(text)):
                copy_bytes += utf8_size(text)
            else:
                short_bytes += utf8_size(text)
        if copy_bytes:
            self._count_left_out("row field copy", copy_bytes)
        if short_bytes:
            self._count_left_out("short row field", short_bytes)
        self._count_dropped(ids, others)

    def _content_item(self, item):
        kind = item.get("type") if isinstance(item, dict) else None
        if kind == "text" and isinstance(item.get("text"), str):
            self._emit_block("text", item["text"])
            self._unprinted_fields(item, ("type", "text"))
        elif kind == "thinking" and isinstance(item.get("thinking"), str):
            self._emit("[thinking]\n")
            self._emit_block("thinking", item["thinking"])
            signature = str(item.get("signature", ""))
            signature_size = utf8_size(signature)
            self._count_left_out("signature", signature_size)
            self._unprinted_fields(item, ("type", "thinking", "signature"))
        elif kind == "tool_use":
            self._tool_use(item)
            self._unprinted_fields(item, ("type", "name", "input"))
        elif kind == "tool_result":
            self._tool_result(item)
            self._unprinted_fields(item, ("type", "content", "is_error"))
        elif kind == "image":
            self._emit(f"[image {image_note(item)}]\n")
            self._unprinted_fields(item, ("type", "source"))
        else:
            self._emit_block("json", json_text(item))

    def _tool_use(self, item):
        self._emit(f"[tool_use {item.get('name', '')}]\n")
        tool_input = item.get("input")
        if not isinstance(tool_input, dict):
            self._emit_block("tool_use input", json_text(tool_input, scrub_images=False))
            return
        for key, value in tool_input.items():
            self._emit(f"{key}: ")
            self._emit_block(
                "tool_use input", value if isinstance(value, str) else json_text(value, scrub_images=False)
            )

    def _tool_result(self, item):
        self._emit("[tool_result is_error]\n" if item.get("is_error") else "[tool_result]\n")
        content = item.get("content")
        if isinstance(content, str):
            self._emit_block("tool_result", content)
        elif isinstance(content, list):
            for part in content:
                self._tool_result_part(part)
        elif content is not None:
            self._emit_block("tool_result", json_text(content))

    def _tool_result_part(self, part):
        text = stored_result.result_part_text(part)
        if text is not None:
            self._emit_block("tool_result", text)
            if isinstance(part, dict):
                self._unprinted_fields(part, ("type", "text"))
        elif isinstance(part, dict) and part.get("type") == "image":
            self._emit(f"[image {image_note(part)}]\n")
            self._unprinted_fields(part, ("type", "source"))
        else:
            self._emit_block("tool_result", json_text(part))

    def _print_stored_files(self, record):
        """Print the stored files the row names. Returns (names, names of the files that are missing)."""
        names = stored_result.stored_names(record)
        missing = [name for name in names if not self._stored_file(name)]
        return names, missing

    def _tool_use_result(self, record):
        """Print the stored files the row names, then its toolUseResult unless a copy of its text printed above."""
        names, missing = self._print_stored_files(record)
        if "toolUseResult" not in record:
            return
        has_plain_text = any(
            text.strip() and not stored_result.is_stored_text(text) for text in stored_result.result_texts(record)
        )
        if not missing and (names or has_plain_text):
            copy_size = utf8_size(json_text(record["toolUseResult"]))
            self._count_left_out("toolUseResult copy", copy_size)
            return
        self._emit("[toolUseResult]\n")
        self._emit_block("toolUseResult", json_text(record["toolUseResult"]))

    def _stored_file(self, name):
        text = self.stored_text(name)
        if text is None:
            self._emit(f"[stored result {name} is not in the tool-results folders of this session]\n")
            return False
        self._emit(f"[stored result {name}]\n")
        self._emit_block("stored result", text, undecodable=True)
        return True

    def _attachment(self, record):
        attachment = record.get("attachment")
        rendered = _rendered_texts(record)
        if attachment is None and not rendered:
            self._emit_block("attachment", json_text(record))
            return
        if rendered:
            self._rendered_attachment(attachment, rendered)
        else:
            self._emit_block("attachment", json_text(attachment))
        self._unprinted_fields(record, (*ROW_META_KEYS, "attachment", *RENDERED_KEYS))
        self._count_row_metadata(record)

    def _rendered_attachment(self, attachment, rendered):
        for text in rendered:
            self._emit_block("attachment", text)
        ids = []
        others = []
        for path, text in walk_strings(attachment, ids=ids, others=others):
            if self._held_elsewhere(text):
                self._count_left_out("attachment copy", utf8_size(text))
                continue
            self._emit(f"{path}: ")
            self._emit_block("attachment", text)
        self._count_dropped(ids, others)

    def _is_printed(self, escaped):
        """Whether the escaped text is empty or equals a text printed before it in this transcript."""
        return not escaped or escaped in self.seen_texts

    def _held_elsewhere(self, text):
        escaped = escape_text(text)
        if self._is_printed(escaped) or escaped in self.held_hits:
            return True
        held = any(escaped in segment for segment in self.segments) or any(escaped in chunk for chunk in self.pending)
        if held:
            self.held_hits.add(escaped)
        return held

    def _emit_block(self, kind, text, undecodable=False):
        """Print `text` and a newline, or a pointer when a block of REPEAT_MIN_CHARS or more printed before."""
        text = scrub_base64_text(escape_text(text, undecodable))
        if len(text) < REPEAT_MIN_CHARS:
            self._remember(text)
            self._emit(text + "\n")
            return
        digest = text_hash(text)
        ref = ref_of(digest)
        description = f"first line: {first_line(text)!r} · {len(text)} characters · {kind} · ref {ref}"
        if digest in self.first_offsets:
            self._emit(f"[repeat: {description} · first printed on page ", expanded=text + "\n")
            self._emit_page_slot(self.first_offsets[digest])
            self._emit("]\n", expanded="")
        else:
            self.first_offsets[digest] = self.length
            self.spans[ref] = (self.length, self.length + len(text))
            self._remember(text)
            self._emit(text + "\n")

    def _remember(self, text):
        self.seen_texts.add(text)
        self.pending.append(text)
        self.pending_chars += len(text)
        if self.pending_chars >= CHUNK_JOIN_CHARS:
            self.segments.append(CHUNK_SEPARATOR.join(self.pending))
            self.pending = []
            self.pending_chars = 0


def _left_out_attachment_type(record):
    """The attachment type of a row whose type is in LEFT_OUT_ATTACHMENTS; None for any other row."""
    if record is None:
        return None
    attachment = record.get("attachment")
    if not isinstance(attachment, dict):
        return None
    attachment_type = attachment.get("type")
    if attachment_type in LEFT_OUT_ATTACHMENTS:
        return attachment_type
    if attachment_type == "hook_success" and is_silent_hook(attachment):
        return SILENT_HOOK_KIND
    return None


def _prints_at_any_length(path):
    """Whether a string path sits under a key of FULL_LENGTH_FIELDS."""
    root = re.split(r"[.\[]", path, maxsplit=1)[0]
    return root in FULL_LENGTH_FIELDS


def _is_digest(path, text):
    """Whether a transport string is a hash or digest: it sits under a hash or digest key, or is only hex digits."""
    if DIGEST_PATH.search(path):
        return True
    return HEX_STRING.fullmatch(text) is not None


def _rendered_texts(record):
    """The text the model saw for an attachment row: the `content` of each item of its `rendered` lists."""
    texts = []
    for key in RENDERED_KEYS:
        items = record.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            text = item.get("content") if isinstance(item, dict) else item
            if isinstance(text, str):
                texts.append(text)
    return texts


def _flags(record):
    if record is None:
        return ""
    flags = ""
    if record.get("isMeta"):
        flags += " [meta]"
    if record.get("isCompactSummary"):
        flags += " [compact-summary]"
    if record.get("isSidechain"):
        flags += " [sidechain]"
    message = record.get("message")
    if isinstance(message, dict) and isinstance(message.get("model"), str):
        flags += f" model={message['model']}"
    return flags
