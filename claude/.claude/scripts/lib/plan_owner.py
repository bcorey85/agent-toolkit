"""Ticket and plan criteria ownership, GitHub issue source lines, and lane escalation metadata."""

import pathlib
import re

from plan_criteria import (
    CRITERIA_OWNER_PLAN,
    CRITERIA_OWNER_SESSION,
    CRITERIA_OWNER_USER,
    PLAN_NAMES_TEXT,
    PlanFolder,
    plan_author_criteria_missing,
    read_utf8,
    ticket_criteria,
)
from plan_sections import NoCriteriaHeadingError, PlanFormatError

PLAN_OWNER_RULE_CONDITION = "the ticket's own words, or with no ticket the user's own request, stay met"

# Who owns a ticket's criteria, and so who may cut or reword one. A ticket copied from GitHub issues names each in a
# `Source:` line; a `hitl` label there means a person wrote the criteria.
CRITERIA_OWNER_RULES = {
    CRITERIA_OWNER_USER: "only the user's recorded sign-off (who and when) cuts, narrows or rewords an AC",
    CRITERIA_OWNER_PLAN: "the plan author wrote the criteria (the ticket has no criteria heading, or there is no "
    f"ticket): the session may cut or reword one while {PLAN_OWNER_RULE_CONDITION}, "
    "records the ruling in the plan's decision log "
    "(`03-decisions.md` or `## Plan Deviations`), and asks the user otherwise",
    CRITERIA_OWNER_SESSION: "a session wrote this ticket's criteria: the session may rule on a change to one and "
    "records the ruling; no user sign-off is needed",
}
ISSUE_URL_PREFIX = "https://github.com/"
ISSUE_URL_PATTERN = rf"{re.escape(ISSUE_URL_PREFIX)}(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+)/issues/(?P<number>\d+)"
ISSUE_URL_REF = re.compile(rf"^{ISSUE_URL_PATTERN}$")
ISSUE_SOURCE_FORM = re.compile(rf"^{ISSUE_URL_PATTERN}(?: labels: (?P<labels>.+))?$")
ISSUE_HITL_LABEL = "hitl"
SOURCE_LINE = re.compile(r"^(?:-\s+)?source:\s*(.*)$", re.I)


def issue_url(repo, number):
    """The url of issue `number` in `repo` (`owner/name`)."""
    return f"{ISSUE_URL_PREFIX}{repo}/issues/{number}"


def issue_source_text(url, label_names):
    """The text after `Source: ` for an issue: its url, then `labels: a, b` when it has labels."""
    if not label_names:
        return url
    return f"{url} labels: {', '.join(label_names)}"


def issue_source_lines(ticket_lines):
    """(line number, issue url, label names) of each of the ticket's `Source:` lines that holds a GitHub issue url in
    the ISSUE_SOURCE_FORM, in ticket order; the labels come from the trailing `labels: a, b`, and are empty without
    it."""
    issue_sources = []
    for number, line in enumerate(ticket_lines, 1):
        source = SOURCE_LINE.match(line.strip())
        if not source:
            continue
        form = ISSUE_SOURCE_FORM.match(source.group(1).strip())
        if not form:
            continue
        url = issue_url(f"{form['owner']}/{form['repo']}", form["number"])
        label_text = form["labels"] or ""
        labels = tuple(name.strip() for name in label_text.split(",") if name.strip())
        issue_sources.append((number, url, labels))
    return issue_sources


def owner_record(ticket_path, owner, source):
    return {
        "owner": owner,
        "ticket": str(ticket_path) if ticket_path is not None else None,
        "source": source,
        "rule": CRITERIA_OWNER_RULES[owner],
    }


def issue_sources_owner(ticket_path, ticket_text, issue_sources):
    """The owner record for a ticket with GitHub issue `Source:` lines: `plan` when the ticket holds no criteria
    heading, else `user` (with `source` the first issue that carries the `hitl` label) when any issue carries it,
    else `session` (with `source` the first issue)."""
    try:
        ticket_criteria(ticket_text, str(ticket_path))
    except NoCriteriaHeadingError:
        return owner_record(ticket_path, CRITERIA_OWNER_PLAN, None)

    for _number, url, labels in issue_sources:
        if ISSUE_HITL_LABEL in labels:
            return owner_record(ticket_path, CRITERIA_OWNER_USER, url)

    first_url = issue_sources[0][1]
    return owner_record(ticket_path, CRITERIA_OWNER_SESSION, first_url)


def criteria_owner(ticket_path, ticket_text=None):
    """{"owner", "ticket", "source", "rule"} for the ticket's criteria. A ticket with GitHub issue `Source:` lines is
    read by issue_sources_owner. Without one, a ticket with no criteria heading is `plan`, and any other ticket is
    `user`. A `Source:` line that is not an ISSUE_SOURCE_FORM url never changes the owner.
    Raises PlanFormatError on a ticket the criteria reader cannot parse.
    `ticket_text` is the ticket's text when the caller already holds it; None reads the file."""
    ticket_name = str(ticket_path)
    if ticket_text is None:
        ticket_text = read_utf8(pathlib.Path(ticket_path))

    issue_sources = issue_source_lines(ticket_text.splitlines())
    if issue_sources:
        return issue_sources_owner(ticket_path, ticket_text, issue_sources)

    try:
        ticket_criteria(ticket_text, ticket_name)
    except NoCriteriaHeadingError:
        return owner_record(ticket_path, CRITERIA_OWNER_PLAN, None)
    return owner_record(ticket_path, CRITERIA_OWNER_USER, None)


def lane_reports_to_for(folder):
    """The lane's `reports_to` session name when `folder` sits inside a herdr lane worktree, else None."""
    try:
        import lane_entries
    except ImportError:
        return None
    try:
        lane = lane_entries.entry_containing(folder)
    except (lane_entries.LaneFileError, OSError):
        return None
    if lane is None:
        return None
    return lane["reports_to"] or None


def folder_owner(plan_folder):
    """`criteria_owner` of the folder's ticket. With no ticket, `ticket: None` and the owner is `plan` when the plan
    is an existing file named `plan.md` and its folder holds `acceptance-criteria.md` (the plan author wrote the
    criteria), else `user`. Adds `lane_reports_to` (the lane's `reports_to` session name, or None) and appends the
    lane rule when the plan sits inside a lane worktree for a `plan` or `session` owner."""
    if plan_folder.ticket is not None:
        record = criteria_owner(plan_folder.ticket, plan_folder.ticket_text)
    else:
        if not plan_folder.plan_named and not plan_folder.plan.is_file():
            raise PlanFormatError(f"{plan_folder.folder}: no plan file; expected {PLAN_NAMES_TEXT}")
        author_wrote = not plan_author_criteria_missing(plan_folder.plan)
        owner = CRITERIA_OWNER_PLAN if author_wrote else CRITERIA_OWNER_USER
        record = owner_record(None, owner, None)
    reports_to = lane_reports_to_for(plan_folder.folder)
    record["lane_reports_to"] = reports_to
    if reports_to and record["owner"] in (CRITERIA_OWNER_PLAN, CRITERIA_OWNER_SESSION):
        record["rule"] += (
            f". In a lane reporting to {reports_to}, stop and ask {reports_to} to rule; "
            "do not record a ruling as your own."
        )
    return record


def plan_criteria_owner(plan_path):
    """`PlanFolder.owner` of the plan file or folder. A plan folder's ticket is read even when no plan file exists
    yet; a folder with no ticket and no plan file raises PlanFormatError."""
    return folder_owner(PlanFolder.of(plan_path))
