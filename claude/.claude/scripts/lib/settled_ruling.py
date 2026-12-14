"""Read component findings through `build_findings.py settled` and check whether a change note records a
ruling or newer finding that lets a branch move past an avoid or HOLD.

Every failure to read a component's Settled section is a SettledError that names the step, so the gate blocks and
never lets a landing pass unchecked."""

import json
import re

import iso_time
import script_utils

COMPONENTS_FOLDER = "components"
FINDINGS_FOLDER = "findings"
BUILD_TIMEOUT_SECONDS = 120
READ_TIMEOUT_SECONDS = 60
NO_PAGE_MARKER = ": no page;"
HEADING_PATTERN = re.compile(r"^## (Keep|Avoid|Ruled out)\s*$")
ENTRY_DATE_PATTERN = re.compile(r"^- .*\(\[(\d{4}-\d{2}-\d{2})\]\(")
LATEST_PATTERN = re.compile(r"^Latest finding: (\d{4}-\d{2}-\d{2}) ([A-Z ]+)$")
ASKED_DATE_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?))?:")
FINDING_STEM_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})-[a-z0-9]+(-[a-z0-9]+)*$")
GENERATED_LINE_PATTERN = re.compile(r"^generated:\s*(\{.*\})\s*$")
AVOID = "Avoid"


class SettledError(Exception):
    """The Settled section of a component could not be read; the message names the step."""


def newest_avoid_date(settled_text):
    """The date of the newest settled finding when its kind is avoid, else None. Each group lists its findings
    newest first; a date shared by an avoid and another kind counts as avoid."""
    newest_by_kind = {}
    kind = None
    for line in settled_text.splitlines():
        heading = HEADING_PATTERN.match(line)
        if heading:
            kind = heading.group(1)
            continue
        entry = ENTRY_DATE_PATTERN.match(line)
        if entry and kind and kind not in newest_by_kind:
            newest_by_kind[kind] = entry.group(1)
    avoid_date = newest_by_kind.get(AVOID)
    if avoid_date is None:
        return None
    if any(date > avoid_date for date in newest_by_kind.values()):
        return None
    return avoid_date


def run_build_findings(lane, arguments, timeout):
    """The finished `build_findings.py` run, whatever its exit code."""
    try:
        return script_utils.run_agent_evals("build_findings.py", arguments, SettledError, lane, timeout)
    except FileNotFoundError as error:
        raise SettledError(str(error)) from error


def failed_run_error(step, finished):
    return SettledError(script_utils.failed_run_message(step, finished))


def build_component_pages(lane):
    """Rebuild agent-evals' component pages, which git does not track, so they match its findings."""
    finished = run_build_findings(lane, [], BUILD_TIMEOUT_SECONDS)
    if finished.returncode != 0:
        raise failed_run_error("build_findings.py", finished)


def read_blocking_finding(lane, component):
    """Return (reason, date) for the newest blocking finding, or None if there is none. Rebuild pages first."""
    finished = run_build_findings(lane, ["settled", component], READ_TIMEOUT_SECONDS)
    if finished.returncode != 0 and NO_PAGE_MARKER in finished.stderr:
        return None
    if finished.returncode != 0:
        raise failed_run_error(f"build_findings.py settled {component}", finished)
    lines = finished.stdout.rstrip().splitlines()
    latest = LATEST_PATTERN.fullmatch(lines[-1]) if lines else None
    if latest is None:
        raise SettledError(f"build_findings.py settled {component}: missing latest finding; update agent-evals")
    avoid_date = newest_avoid_date(finished.stdout)
    if latest[2] == "HOLD" and (avoid_date is None or latest[1] >= avoid_date):
        return "HOLD", latest[1]
    return ("settled avoid", avoid_date) if avoid_date else None


def finding_date(stem):
    """The date of the finding `stem` names, or None when agent-evals holds no such finding."""
    if not isinstance(stem, str):
        return None
    matched = FINDING_STEM_PATTERN.match(stem)
    if matched is None:
        return None
    finding_file = script_utils.agent_evals_dir() / FINDINGS_FOLDER / f"{stem}.md"
    if not finding_file.is_file():
        return None
    return matched.group(1)


def finding_generated_at(stem):
    """The parsed `generated.at` datetime of a finding file, or None when absent or unreadable."""
    finding_file = script_utils.agent_evals_dir() / FINDINGS_FOLDER / f"{stem}.md"
    if not finding_file.is_file():
        return None
    for line in finding_file.read_text(encoding="utf-8", errors="replace").splitlines()[:40]:
        matched = GENERATED_LINE_PATTERN.match(line)
        if not matched:
            continue
        try:
            generated = json.loads(matched.group(1))
            at_text = generated.get("at") if isinstance(generated, dict) else None
            return iso_time.parse_iso_timestamp(at_text) if isinstance(at_text, str) else None
        except (ValueError, iso_time.IsoTimestampError):
            return None
    return None


def blocking_finding_stem(component, reason, finding_day):
    """The newest blocking finding's stem on `finding_day` from the component's built page, or None."""
    if not component:
        return None
    page = script_utils.agent_evals_dir() / COMPONENTS_FOLDER / f"{component}.md"
    if not page.is_file():
        return None
    text = page.read_text(encoding="utf-8", errors="replace")
    link_re = re.compile(rf"\.\./\.\./findings/({re.escape(finding_day)}-[a-z0-9-]+)\.md\)")
    in_section = False
    target_heading = "# Findings" if reason == "HOLD" else "## Avoid"
    for line in text.splitlines():
        if line.strip() == target_heading:
            in_section = True
            continue
        if in_section and line.startswith("#"):
            break
        if in_section:
            matched = link_re.search(line)
            if matched:
                return matched.group(1)
    return None


def same_day_ruling_after(asked, asked_day, asked_time, component, reason):
    """True when a same-day `asked` carries a later timestamp than the finding's `generated.at` or names its stem."""
    stem = blocking_finding_stem(component, reason, asked_day)
    if stem is None:
        return False
    if asked_time:
        finding_at = finding_generated_at(stem)
        if finding_at is not None:
            try:
                asked_at = iso_time.parse_iso_timestamp(f"{asked_day}T{asked_time}")
            except iso_time.IsoTimestampError:
                asked_at = None
            if asked_at is not None:
                if asked_at.tzinfo is None and finding_at.tzinfo is not None:
                    asked_at = asked_at.replace(tzinfo=finding_at.tzinfo)
                elif asked_at.tzinfo is not None and finding_at.tzinfo is None:
                    finding_at = finding_at.replace(tzinfo=asked_at.tzinfo)
                if asked_at > finding_at:
                    return True
    return stem in asked


def records_ruling_after(meta, finding_day, component=None, reason=None):
    """True when a change note's `asked` or an existing finding it cites in `proof` is dated after finding_day."""
    asked = meta.get("asked")
    asked_match = ASKED_DATE_PATTERN.match(asked) if isinstance(asked, str) else None
    if asked_match:
        asked_day, asked_time = asked_match.group(1), asked_match.group(2)
        if asked_day > finding_day:
            return True
        if asked_day == finding_day and same_day_ruling_after(asked, asked_day, asked_time, component, reason):
            return True
    proof = meta.get("proof")
    stems = proof if isinstance(proof, list) else []
    for stem in stems:
        stem_date = finding_date(stem)
        if stem_date and stem_date > finding_day:
            return True
    return False
