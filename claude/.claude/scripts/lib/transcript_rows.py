"""Numbered and timed transcript rows from bytes or a seekable stream, plus silent-hook classification.
Imports `agy_transcripts`, `api_error_stop` and `transcript_lines`."""

import dataclasses
import io

import agy_transcripts
import api_error_stop
import transcript_lines

SILENT_HOOK_STDOUTS = ("", "{}")


@dataclasses.dataclass(frozen=True)
class TranscriptRow:
    """One line of a transcript: its 1-based number, bytes, parsed record (None when malformed or unfinished), time
    text and epoch, and whether it is the unfinished last line."""

    number: int
    line: bytes
    record: object
    time_text: object
    epoch: object
    unfinished: bool


def transcript_rows(source):
    """Number and time rows from bytes or a seekable binary stream at byte zero. Rewind after the timestamp scan
    and include any unfinished final row without a parsed record."""
    stream = io.BytesIO(source) if isinstance(source, bytes) else source
    clock = RowClock(first_timestamp(stream))
    stream.seek(0)
    for number, raw_line in enumerate(stream, 1):
        unfinished = not raw_line.endswith(b"\n")
        line = raw_line.removesuffix(b"\n")
        record = None if unfinished else transcript_lines.parse_object(line)
        time_text, epoch = clock.time_of(record)
        yield TranscriptRow(number, line, record, time_text, epoch, unfinished)


def first_timestamp(lines):
    """The first timestamp that any row of the file holds; None when none does."""
    for line in lines:
        record = transcript_lines.parse_object(line)
        stamp = _usable_timestamp(record) if record is not None else None
        if stamp:
            return stamp
    return None


def _usable_timestamp(record):
    """The record's timestamp text when `api_error_stop.record_epoch` reads it; else None, and the row then takes the
    time of the row before it."""
    if api_error_stop.record_epoch(record) is None:
        return None
    return agy_transcripts.record_timestamp(record)


class RowClock:
    """The time a row prints: its own usable stamp, else the row before it, else the head of the file."""

    def __init__(self, head_time):
        self.head_time = head_time
        self.previous_time = None

    def time_of(self, record):
        """(time text, epoch) of a row; `record` is None for a row that did not parse."""
        stamp = _usable_timestamp(record) if record is not None else None
        if stamp:
            self.previous_time = stamp
        time_text = stamp or self.previous_time or self.head_time
        epoch = api_error_stop.record_epoch({"timestamp": time_text})
        return time_text, epoch


def is_silent_hook(attachment):
    """Whether a hook_success attachment told the model nothing: exit 0, no content, no stderr, and a stdout that is
    empty or an empty JSON object."""
    if attachment.get("exitCode") != 0 or attachment.get("content") or attachment.get("stderr"):
        return False
    return str(attachment.get("stdout") or "").strip() in SILENT_HOOK_STDOUTS
