"""escape_findings.py: the one reader of the escape findings JSON a /review findings= run hands to log_escape.py.

`load(path)` returns an EscapeFindings, or raises EscapeFindingsError naming the item index and the field. The shared
keys of each item go through validate_one_finding; load adds user_reported (a bool), found_by_check (an optional
bool, never true beside user_reported) and the optional stage, line_commit, reflect_id and PR source id.

usage: escape_findings.py check <file>   exits 0 when the file loads, else prints the reason and exits 2.
"""

import json
import pathlib
import re
import sys
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent)]
import iso_time
import plan_impact
import review_row_vocab

BAD_INPUT_EXIT = 2
REQUIRED_KEYS = ("file", "line", "severity", "title", "detail", "level", "rule_id", "class")
TOP_STRING_KEYS = ("stage", "line_commit", "branch", "seeded_at", "line_commit_failure")
PR_ID_KEYS = ("comment_id", "review_id")
ITEM_STRING_KEYS = ("stage", "line_commit", "reflect_id")
FIELD_IN_MESSAGE = re.compile(r"findings\[\d+\]\.(\w+)")
UNNAMED_FIELD = "finding"


class EscapeFindingsError(Exception):
    """The findings file is not in the documented shape. `index` is None for a problem outside the items."""

    def __init__(self, index, field, reason):
        where = "file" if index is None else f"findings[{index}]"
        super().__init__(f"{where}.{field}: {reason}")
        self.index = index
        self.field = field
        self.reason = reason


class EscapeFindings(NamedTuple):
    stage: str | None
    branch: str | None
    line_commit: str | None
    seeded_at: str | None
    items: list
    line_commit_failure: str | None


def field_of(message):
    """The field a review_row_vocab message names, or UNNAMED_FIELD, which every plan_impact message gets."""
    match = FIELD_IN_MESSAGE.search(message)
    if match is None:
        return UNNAMED_FIELD

    return match.group(1)


def read_payload(path):
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
        payload = json.loads(text)
    except (OSError, ValueError) as error:
        raise EscapeFindingsError(None, "file", str(error)) from error

    if not isinstance(payload, dict) or not isinstance(payload.get("findings"), list):
        raise EscapeFindingsError(None, "findings", "expected an object with a findings list")

    return payload


def check_top_level(payload):
    for key in TOP_STRING_KEYS:
        if key in payload and not isinstance(payload[key], str):
            raise EscapeFindingsError(None, key, "must be a string")

    seeded_at = payload.get("seeded_at")
    if seeded_at is not None:
        check_timestamp(None, "seeded_at", seeded_at)


def check_timestamp(index, field, value):
    if not isinstance(value, str):
        raise EscapeFindingsError(index, field, "must be a timestamp string")
    try:
        iso_time.parse_zoned_iso_timestamp(value)
    except iso_time.IsoTimestampError as error:
        raise EscapeFindingsError(index, field, str(error)) from error


def check_seed_credit(index, credit):
    allowed = {"pre_credit", "credit_at", "window_start", "run_id", "failed", "problem", "repo", "branch"}
    if not isinstance(credit, dict) or credit.keys() - allowed:
        raise EscapeFindingsError(index, "seed_credit", "expected stamped credit fields")
    for field in ("credit_at", "window_start"):
        if field in credit:
            check_timestamp(index, field, credit[field])
    for field in ("run_id", "failed"):
        if field in credit and not valid_string_list(credit[field]):
            raise EscapeFindingsError(index, field, "must be a list of strings")
    if "pre_credit" in credit and credit["pre_credit"] is not True:
        raise EscapeFindingsError(index, "pre_credit", "must be true when present")
    for field in ("problem", "repo", "branch"):
        if field in credit and not isinstance(credit[field], str):
            raise EscapeFindingsError(index, field, "must be a string")
    if not any(credit.get(field) for field in ("credit_at", "pre_credit", "failed")):
        raise EscapeFindingsError(index, "seed_credit", "must identify a credit, pre-credit catch or failure")


def valid_string_list(value):
    return isinstance(value, list) and all(isinstance(entry, str) for entry in value)


def pr_source_fields(index, raw):
    if all(key in raw for key in PR_ID_KEYS):
        reason = "use comment_id for inline comments or review_id for review bodies"
        raise EscapeFindingsError(index, "review_id", reason)
    source = {}
    for key in PR_ID_KEYS:
        if key not in raw:
            continue
        if type(raw[key]) not in (str, int) or not str(raw[key]).strip():
            raise EscapeFindingsError(index, key, "must be an integer or nonempty string")
        source[key] = raw[key]
    return source


def validate_one_finding(idx, raw):
    if not isinstance(raw, dict):
        raise EscapeFindingsError(idx, UNNAMED_FIELD, "is not an object")
    for key in REQUIRED_KEYS:
        if key not in raw:
            raise EscapeFindingsError(idx, key, "missing required key")
    if not isinstance(raw["file"], str) or not raw["file"].strip():
        raise EscapeFindingsError(idx, "file", "must be a non-empty string")
    if type(raw["line"]) is not int or raw["line"] < 1:
        raise EscapeFindingsError(idx, "line", "must be an integer >= 1")
    finding = {
        "file": raw["file"].strip(),
        "line": raw["line"],
        "severity": raw["severity"],
        "title": str(raw["title"]).strip(),
        "detail": str(raw["detail"]).strip(),
        "reviewer": raw["reviewer"].strip() if isinstance(raw.get("reviewer"), str) else "",
        **review_row_vocab.graded_fields(idx, raw),
    }
    if "plan_impact" in raw:
        record = plan_impact.record_from_fields(raw["plan_impact"])
        finding["plan_impact"] = plan_impact.record_fields(record)
    return finding


def parse_item(index, raw):
    try:
        item = validate_one_finding(index, raw)
    except ValueError as error:
        raise EscapeFindingsError(index, field_of(str(error)), str(error)) from error

    if not isinstance(raw.get("user_reported"), bool):
        raise EscapeFindingsError(index, "user_reported", "must be true or false")
    found_by_check = raw.get("found_by_check", False)
    if not isinstance(found_by_check, bool):
        raise EscapeFindingsError(index, "found_by_check", "must be true or false")
    if found_by_check and raw["user_reported"]:
        raise EscapeFindingsError(index, "found_by_check", "cannot be true with user_reported: name one finder")

    item["file"] = raw["file"].removeprefix("./")
    item["user_reported"] = raw["user_reported"]
    item["found_by_check"] = found_by_check
    for key in ITEM_STRING_KEYS:
        if key not in raw:
            continue
        if not isinstance(raw[key], str):
            raise EscapeFindingsError(index, key, "must be a string")
        item[key] = raw[key]

    item.update(pr_source_fields(index, raw))
    if "seed_credit" in raw:
        check_seed_credit(index, raw["seed_credit"])
        item["seed_credit"] = raw["seed_credit"]
    return item


def load(path):
    """The EscapeFindings in the file at `path`; raises EscapeFindingsError."""
    payload = read_payload(path)
    check_top_level(payload)
    items = [parse_item(index, raw) for index, raw in enumerate(payload["findings"])]
    return EscapeFindings(
        payload.get("stage"),
        payload.get("branch"),
        payload.get("line_commit"),
        payload.get("seeded_at"),
        items,
        payload.get("line_commit_failure"),
    )


def main(argv):
    if len(argv) != 3 or argv[1] != "check":
        print("usage: escape_findings.py check <file>", file=sys.stderr)
        return BAD_INPUT_EXIT

    try:
        load(argv[2])
    except EscapeFindingsError as error:
        print(f"escape_findings: {argv[2]}: {error}", file=sys.stderr)
        return BAD_INPUT_EXIT

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
