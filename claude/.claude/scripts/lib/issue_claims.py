"""issue_claims.py: the claim and reservation records an issue's comments hold, one per repo. Standard library only.
Owner of the claim comment grammar. Import it; never parse a claim comment another way."""

import json
import re
from typing import NamedTuple

RESERVATION_PREFIX = "**Claim setup:** "
CLAIMED_PREFIX = "**Claimed ("
UNCLAIMED_PREFIX = "Unclaimed on `"

PULL_REQUEST_LABEL = "Pull request:"
PULL_REQUEST_LINE = re.compile(r"Pull request: (https://github\.com/([\w.-]+)/([\w.-]+)/pull/\d+)")
REPO_IN_TEXT = re.compile(r"github\.com/([\w.-]+)/([\w.-]+)")
BRANCH_IN_LINE = re.compile(r"Branch: `([^`]+)`")


class ClaimFormatError(ValueError):
    """A claim or reservation comment that cannot be read."""


class ClaimRecord(NamedTuple):
    url: str
    branch: str | None
    id: str | None
    released: bool


class IssueClaims(NamedTuple):
    reservations: dict[str, str]
    claims: dict[str, ClaimRecord]


def repo_key(text):
    """`owner/name`, casefolded, from a PR URL or a `github.com/owner/name` repo."""
    key = _key_in_text(text)
    if key is None:
        raise ClaimFormatError(f"no GitHub repo in {text!r}")
    return key


def _key_in_text(text):
    match = REPO_IN_TEXT.search(text)
    if match is None:
        return None
    owner, name = match.groups()
    return f"{owner}/{name}".casefold()


def issue_claims(issue):
    """Reservations (oldest per repo wins) and claims (newest per repo wins) from `issue["comments"]`,
    which are in creation order."""
    comments = issue["comments"]
    return IssueClaims(_reservations(comments), _claims(comments))


def _reservations(comments):
    reservations = {}
    for comment in comments:
        body = comment["body"]
        if not body.startswith(RESERVATION_PREFIX):
            continue
        identity_text = body.removeprefix(RESERVATION_PREFIX).strip()
        key = _reservation_key(comment, identity_text)
        reservations.setdefault(key, identity_text)
    return reservations


def _reservation_key(comment, identity_text):
    comment_id = comment.get("id")
    try:
        identity = json.loads(identity_text)
    except ValueError as error:
        raise ClaimFormatError(f"unreadable claim setup in comment {comment_id}: {error}") from error
    if not isinstance(identity, list) or not identity or not isinstance(identity[0], str):
        raise ClaimFormatError(f"claim setup in comment {comment_id} is not a list that starts with a repo")
    return repo_key(identity[0])


def _claims(comments):
    claims = {}
    released = False
    for comment in reversed(comments):
        body = comment["body"]
        if body.startswith(UNCLAIMED_PREFIX):
            released = True
            continue
        if not body.startswith(CLAIMED_PREFIX):
            continue
        if PULL_REQUEST_LABEL not in body:
            released = True
            continue
        match = _claim_match(comment, claims)
        if match is None:
            continue
        record_key = repo_key(match.group(1))
        if record_key in claims:
            continue
        claims[record_key] = _claim_record(comment, match, released)
    return claims


def _claim_match(comment, claims):
    """The `Pull request:` match of a PR claim comment, or None for a malformed one a newer valid claim of its repo
    outranks."""
    body = comment["body"]
    match = PULL_REQUEST_LINE.fullmatch(_pull_request_line(body))
    if match:
        return match
    comment_id = comment.get("id")
    key = _key_in_text(body)
    if key is None:
        raise ClaimFormatError(f"unreadable pull request link and repo in claim comment {comment_id}")
    if key in claims:
        return None
    raise ClaimFormatError(f"unreadable pull request link in claim comment {comment_id}")


def _pull_request_line(body):
    for line in body.splitlines():
        if PULL_REQUEST_LABEL in line:
            return line
    return ""


def _claim_record(comment, pull_request_match, released):
    body = comment["body"]
    url = pull_request_match.group(1)
    branch_match = BRANCH_IN_LINE.search(body)
    branch = branch_match.group(1) if branch_match else None
    return ClaimRecord(url=url, branch=branch, id=comment.get("id"), released=released)


def active_claim_id(records, url):
    """The id of the claim comment for `url` when its repo's newest claim names `url` exactly and is not released."""
    record = records.claims.get(repo_key(url))
    if record is None or record.released or record.url != url:
        return None
    return record.id


def to_json(records):
    """The `lane_pr.py claims` stdout shape."""
    claims = {key: record._asdict() for key, record in records.claims.items()}
    return {"reservations": dict(records.reservations), "claims": claims}
