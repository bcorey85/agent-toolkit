"""transcript_time.py: owner of the conversion of a transcript's ISO 8601 timestamp to epoch seconds, and of whether
evidence falls inside a call's transcript time window. Standard library and `iso_time` only, so a hook that runs on
every Write can import it cheaply."""

from datetime import timezone

import iso_time


def epoch_of_timestamp(timestamp):
    """Epoch seconds of an ISO 8601 timestamp such as `2026-11-15T06:22:12.305Z`. A timestamp with no offset is read
    as UTC. Raises ValueError (iso_time.IsoTimestampError) for any other."""
    moment = iso_time.parse_iso_timestamp(timestamp)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def is_within_call(evidence_started, evidence_finished, call_started, call_finished):
    """Whether evidence written over a span of epoch seconds falls inside a call's transcript times, start included
    and end excluded, with 1 ms allowed past the end. False when any time is missing or not a number."""
    times = (evidence_started, evidence_finished, call_started, call_finished)
    if not all(isinstance(time, (int, float)) for time in times):
        return False
    if evidence_started > evidence_finished:
        return False
    # Claude truncates transcript timestamps to milliseconds; receipts and file times have finer precision.
    return call_started <= evidence_started and evidence_finished < call_finished + 0.001
