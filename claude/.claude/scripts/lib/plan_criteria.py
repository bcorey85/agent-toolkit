"""Acceptance criteria parsing, ticket comments, and AC drift checks for lib/plan_format.py."""

import dataclasses
import functools
import pathlib
import re

import script_utils
from plan_file_names import TICKET_FILE_NAME
from plan_sections import (
    DEVIATIONS_HEADING,
    SPEC_FILE_NAME,
    NoCriteriaHeadingError,
    PlanFormatError,
    phase_spans,
)

CRITERION_LINE = re.compile(r"^\s*[-*]\s+\**(AC\d+[a-z]?)\**\s*[:.—–-]*\s*(.*)$")

CONTENT_WORD = re.compile(r"[a-z]{4,}")

AC_STOP_WORDS = frozenset(
    {
        "that",
        "this",
        "with",
        "from",
        "when",
        "then",
        "than",
        "into",
        "must",
        "shall",
        "will",
        "have",
        "does",
        "each",
        "every",
        "criterion",
        "criteria",
        "ticket",
        "spec",
        "plan",
    }
)


AC_REFERENCE = re.compile(r"(?<![A-Za-z0-9_])(?P<ticket>(?i:ticket)\s+)?AC(?P<number>\d+[a-z]?)(?![A-Za-z0-9_])")

AC_TOKEN = re.compile(r"(?<![A-Za-z0-9_])AC\d+[A-Za-z0-9_]*")

MIN_SHARED_WORDS = 2

CRITERIA_FILE_NAME = "acceptance-criteria.md"

PLAN_ONLY_PLAN_NAME = "plan.md"


def criteria_by_id(criteria_text, name=CRITERIA_FILE_NAME):
    """{"AC<n>": criterion text} for each `- **AC<n>** — text` line of the criteria file. A duplicate id raises
    PlanFormatError (`name:line:`)."""
    criteria = {}
    for number, line in enumerate(criteria_text.splitlines(), start=1):
        match = CRITERION_LINE.match(line)
        if not match:
            continue
        criterion_id = match.group(1)
        if criterion_id in criteria:
            raise PlanFormatError(f"{name}:{number}: {criterion_id} is defined twice; give each AC its own id")
        criteria[criterion_id] = match.group(2)
    return criteria


def content_words(text):
    words = CONTENT_WORD.findall(text.lower())
    return set(words) - AC_STOP_WORDS


def criterion_ids_in(text):
    """Every criterion id the text names, in order of appearance: a bare upper-case `AC<n>`, with an optional
    lower-case letter (`AC12a`), that stands alone, as AC_REFERENCE reads it. A `ticket AC<n>` and a name such as
    `ac3-evidence.md` name none."""
    ids = []
    for reference in AC_REFERENCE.finditer(text):
        if not reference.group("ticket"):
            ids.append(f"AC{reference.group('number')}")
    return ids


def criterion_id_order(criterion_id):
    """Sort key for `AC<n>` and `AC<n><letter>` ids: by number, then by suffix (AC12 before AC12a)."""
    number = criterion_id[2:].rstrip("abcdefghijklmnopqrstuvwxyz")
    return int(number), criterion_id[2 + len(number) :]


def unread_criterion_tokens(text):
    """The `AC<n>...` tokens in the text that AC_REFERENCE does not read, such as `AC3ab` or `AC3A`. A `ticket AC<n>` is
    read, so it is not listed. `criterion_ids_in` skips these tokens without a word."""
    read_starts = {reference.start("number") - len("AC") for reference in AC_REFERENCE.finditer(text)}
    return [token.group() for token in AC_TOKEN.finditer(text) if token.start() not in read_starts]


def _ac_reference_failure(criterion_id, where, criteria, criteria_name, nearby):
    """The failure row for one bare `AC<n>` reference, or None when it names its AC."""
    if criterion_id not in criteria:
        return (
            f"{where} {criterion_id} is not an id in {criteria_name}; write "
            f"`ticket {criterion_id}` for the ticket's number, or cite the criteria file's id"
        )
    criterion_words = content_words(criteria[criterion_id])
    if len(nearby & criterion_words) >= MIN_SHARED_WORDS:
        return None
    return (
        f"{where} {criterion_id} shares no wording with {criterion_id} in {criteria_name} "
        f"({criteria[criterion_id][:60]!r}); it may be the ticket's number. Write "
        f"`ticket {criterion_id}`, or name the AC's behavior beside it"
    )


# The ticket's acceptance criteria. The plan check and lib/verifier_rows.py read them through ticket_criteria.
# `Done when` is the heading a queue item writes its criteria under, as bullets or as prose paragraphs.
DONE_WHEN = r"done\s+when"
# The criteria headings as the errors name them; keep in step with AC_HEADING.
CRITERIA_HEADING_NAMES = "`Acceptance`, `Acceptance` + `criteria`, `Requirements`, `Done when`"
AC_HEADING = re.compile(rf"^(#{{2,3}})\s+(?:acceptance(?:\s+criteria)?|requirements|{DONE_WHEN})\s*:?\s*$", re.I)
DONE_WHEN_HEADING = re.compile(rf"^#{{2,3}}\s+{DONE_WHEN}\s*:?\s*$", re.I)
AC_HEADING_LOOSE = re.compile(rf"^(#{{2,3}})\s+(?:acceptance|requirements|{DONE_WHEN})\b", re.I)
LISTITEM = re.compile(r"^(\s*)(?:[-*]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.*)$")
DONE_WHEN_LINE = re.compile(rf"^(?:-\s+)?(?:\*\*{DONE_WHEN}:\*\*|{DONE_WHEN}:)\s*(.*)$", re.I)
LIFTED_HEADING = "## Done when"


def lift_done_when(body_text):
    """The body with each line that starts `Done when:` or `**Done when:**` (after an optional `- `) turned into a
    `## Done when` heading. The text after the colon becomes the first `- ` item and the list items (`-`, `*` or
    numbered) that follow, after any blank lines, become `- ` items under it; the block ends at the first other
    non-blank line, and each block moves after the rest of the body so later prose stays in the context. A body that
    already has a criteria heading comes back unchanged."""
    lines = body_text.splitlines()
    if any(AC_HEADING.match(line) for line in lines):
        return body_text

    rest = []
    blocks = []
    position = 0
    while position < len(lines):
        line = lines[position]
        position += 1
        match = DONE_WHEN_LINE.match(line)
        if not match:
            rest.append(line)
            continue
        block = [LIFTED_HEADING]
        first_item = match.group(1).strip()
        if first_item:
            block.append(f"- {first_item}")
        while position < len(lines):
            lookahead = position
            while lookahead < len(lines) and not lines[lookahead].strip():
                lookahead += 1
            item = LISTITEM.match(lines[lookahead]) if lookahead < len(lines) else None
            if not item:
                break
            block.append(f"- {item.group(2)}")
            position = lookahead + 1
        blocks.append(block)

    lifted = list(rest)
    for block in blocks:
        lifted.extend(["", *block])
    return "\n".join(lifted)


# The plan-wide test rules. The review loop hands this section to a plan-bound test reviewer outside phase scope.
TEST_STRATEGY_HEADING = re.compile(r"^#{2,3}\s+test(?:ing)?\s+strategy\b", re.I)


def heading_level(line):
    match = re.match(r"^(#+)\s", line)
    return len(match.group(1)) if match else 0


# Accepted id spans: a plain id, an id followed by a parenthetical, an id with a qualifier inside the bold,
# or several comma-separated ids inside one bold span.
ID_LINE = re.compile(r"^\s*[-*]\s+\*\*(AC\d+[a-z]?[^*]*)\*\*\s*(?:\([^)]*\))?\s*[—–-]+\s*(.*)$")
# A line opens an id span at its start (after indent and an optional list marker). A bold `**ACn` later in a line
# that never closes (a status note saying `**AC4's part is OPEN**`) is prose.
ID_START = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\[[ xX]\]\s+)?\*\*AC\d+[a-z]?")
# A closed bold id span anywhere in a line (a table cell, a quote, a prefix, a strikethrough) also marks a criterion
# line, so one that is written wrong fails instead of dropping out. Prose such as `**AC4's ...**` does not close.
ID_SPAN = re.compile(r"\*\*AC\d+[a-z]?(?:\s*\([^)]*\))?(?:,\s*AC\d+[a-z]?(?:\s*\([^)]*\))?)*\*\*")


def parse_criteria_file(text, name=CRITERIA_FILE_NAME):
    """(entries, manual_entries) from acceptance-criteria.md, one {id, text} per id.

    Lines are `- **ACn** — text`; the id span may carry a parenthetical or several ids. Any line that starts
    with a `**ACn` bold span (after indent and an optional list marker), or holds a closed bold id span anywhere,
    but does not match raises PlanFormatError; an unclosed `**ACn's ...` later in a line is prose and is skipped."""
    entries = []
    manual_entries = []
    in_manual = False
    for number, line in enumerate(text.splitlines(), 1):
        if heading_level(line):
            in_manual = bool(re.match(r"^#+\s+manual only", line, re.I))
            continue
        match = ID_LINE.match(line)
        if not match and not (ID_START.search(line) or ID_SPAN.search(line)):
            continue
        if not match:
            raise PlanFormatError(
                f"{name}:{number}: line names an acceptance id but does not match "
                f"`- **ACn** — text`: {line.strip()[:80]}"
            )
        target = manual_entries if in_manual else entries
        ac_ids = criterion_ids_in(match.group(1))
        unread = unread_criterion_tokens(match.group(1))
        if unread:
            raise PlanFormatError(
                f"{name}:{number}: id span holds {', '.join(unread)}, which is not a readable "
                f"AC id (expected `**ACn**`): {line.strip()[:80]}"
            )
        if not ac_ids:
            raise PlanFormatError(
                f"{name}:{number}: id span names no readable AC id (expected `**ACn**`): {line.strip()[:80]}"
            )
        for ac_id in ac_ids:
            target.append({"id": ac_id, "text": match.group(2).strip()})
    return entries, manual_entries


def draft_criteria_step(ticket_path):
    """The step that gives a ticket with no criteria heading its criteria: spec-criteria drafts the file beside it."""
    folder = pathlib.Path(ticket_path).parent
    return (
        f"dispatch the `spec-criteria` agent with {ticket_path} and the task dir {folder} (no plan) to write "
        f"{folder / CRITERIA_FILE_NAME}, then pass {folder} as the criteria"
    )


def no_criteria_message(name):
    return f"{name} exists but holds no `- **ACn** — text` lines"


def criteria_file_failure(text, name=CRITERIA_FILE_NAME):
    """Why acceptance-criteria.md text does not parse, or None when parse_criteria_file reads at least one id from
    it. The check the plan check and lib/verifier_rows.py both stand on: a numbered or unbolded list holds no id."""
    try:
        entries, manual_entries = parse_criteria_file(text, name)
    except PlanFormatError as error:
        return str(error)
    if entries or manual_entries:
        return None
    return no_criteria_message(name)


def section_body(lines, start_index):
    """Lines under lines[start_index] up to a heading of the same or higher level, or a `---` rule."""
    level = heading_level(lines[start_index])
    body = []
    for line in lines[start_index + 1 :]:
        if line.strip() == "---":
            break
        next_level = heading_level(line)
        if next_level and next_level <= level:
            break
        body.append(line)
    return body


def text_around_section(text, heading):
    """(text through the `heading` line, text from the next heading of its level or higher), line endings kept, or
    None unless exactly one line is that heading. A `---` rule does not end this section, unlike section_body."""
    lines = text.splitlines(keepends=True)
    starts = [index for index, line in enumerate(lines) if line.rstrip() == heading]
    if len(starts) != 1:
        return None
    body_start = starts[0] + 1
    level = heading_level(heading)
    end = next(
        (index for index in range(body_start, len(lines)) if 0 < heading_level(lines[index]) <= level),
        len(lines),
    )
    return "".join(lines[:body_start]), "".join(lines[end:])


def test_strategy_range(plan_lines):
    """(start, end) of the test strategy section as 0-based start and exclusive end indexes, heading included,
    or None when the plan has none. A heading inside a fenced block, or before the first phase, does not count."""
    fenced = script_utils.fenced_line_indexes(plan_lines)
    spans, _ = phase_spans(plan_lines)
    first_phase = min((span["start"] for _, span in spans), default=0)
    start = next(
        (
            index
            for index, line in enumerate(plan_lines)
            if index >= first_phase and index not in fenced and TEST_STRATEGY_HEADING.match(line)
        ),
        None,
    )
    if start is None:
        return None

    return start, start + 1 + len(section_body(plan_lines, start))


def test_strategy_section(plan_lines):
    """The plan's test strategy section, heading included, or "" when the plan has none."""
    section_range = test_strategy_range(plan_lines)
    if section_range is None:
        return ""

    start, end = section_range
    return "\n".join(plan_lines[start:end]).strip()


def top_level_items(body, name="section", first_line=1):
    """Top-level list items of a section; wrapped and nested lines are folded into the item above.

    A line at column 0 that is not a list item but holds a word is prose the parse would drop: it raises
    PlanFormatError with `name:line`. So does a line that holds a word and stands before the first top-level item, which
    the item parse would also drop. `first_line` is the file line number of body[0]."""
    items = []
    for offset, line in enumerate(body):
        match = LISTITEM.match(line)
        is_prose = not match and line.strip() and not line.startswith((" ", "\t")) and re.search(r"\w", line)
        if is_prose:
            raise PlanFormatError(
                f"{name}:{first_line + offset}: prose in the criteria section is not a list item, "
                f"so it would be skipped: {line.strip()[:80]} "
                "(make it a list item, or move it under another heading)"
            )
        _fold_item_line(items, match, line)
        if not items and re.search(r"\w", line):
            raise PlanFormatError(
                f"{name}:{first_line + offset}: text stands before the first "
                f"top-level AC and would be dropped: {line.strip()[:80]}"
            )
    return items


PROSE_CRITERIA_FIX = "write each AC as a paragraph of plain lines or as a list item"


def paragraph_items(body, name="section", first_line=1):
    """Criteria of a section written as prose: each blank-line-separated paragraph is one item, its lines joined with
    single spaces. A fenced block, a sub-heading or a blockquote line raises PlanFormatError (`name:line`): each
    would be folded into a criterion's text or split it."""
    items = []
    paragraph = []
    for offset, line in enumerate(body):
        where = f"{name}:{first_line + offset}:"
        if script_utils.FENCE_OPEN.match(line):
            raise PlanFormatError(f"{where} fenced block in a prose criteria section; {PROSE_CRITERIA_FIX}")
        if heading_level(line):
            raise PlanFormatError(f"{where} sub-heading in a prose criteria section; {PROSE_CRITERIA_FIX}")
        if line.lstrip().startswith(">"):
            raise PlanFormatError(f"{where} blockquote line in a prose criteria section; {PROSE_CRITERIA_FIX}")
        if line.strip():
            paragraph.append(line.strip())
            continue
        if paragraph:
            items.append(" ".join(paragraph))
            paragraph = []
    if paragraph:
        items.append(" ".join(paragraph))
    return items


def criteria_section_items(lines, heading_index, name="ticket"):
    """The criteria under the heading at lines[heading_index]. Under a `Done when` heading, a section with prose and no
    list item at all is read as paragraphs (queue items write it that way). Any other section, and a `Done when`
    section that holds a list item, is read by top_level_items, so prose beside bullets, or text before the
    first item, stops loudly (PlanFormatError, `name:line`)."""
    body = section_body(lines, heading_index)
    first_line = heading_index + 2
    is_done_when = DONE_WHEN_HEADING.match(lines[heading_index]) is not None
    has_list_item = any(LISTITEM.match(line) for line in body)
    if is_done_when and not has_list_item:
        return paragraph_items(body, name, first_line)
    return top_level_items(body, name, first_line)


def _fold_item_line(items, match, line):
    """Add the line to `items`: a new item for a top-level list line, else folded into the item above."""
    if match and len(match.group(1)) < 2:
        items.append(match.group(2).strip())
        return
    if match and items:
        items[-1] += " " + match.group(2).strip()
        return
    if line.strip() and line.startswith((" ", "\t")) and items:
        items[-1] += " " + line.strip()


def _missing_criteria_heading(name):
    return NoCriteriaHeadingError(
        f"{name}: no criteria heading ({CRITERIA_HEADING_NAMES}) in "
        "the ticket; refusing to treat zero criteria as a pass"
    )


def criteria_sections(lines, name):
    """[(heading index, items)] of the sections a ticket's criteria are read from, in document order: each criteria
    heading that holds items, at the highest heading level where any does. A lower-level section is not read. Raises
    NoCriteriaHeadingError when there is no criteria heading and PlanFormatError when none holds items."""
    candidates = [i for i, line in enumerate(lines) if AC_HEADING.match(line)]
    if not candidates:
        raise _missing_criteria_heading(name)

    candidates.sort(key=lambda i: (heading_level(lines[i]), i))
    for level in sorted({heading_level(lines[i]) for i in candidates}):
        at_level = [i for i in candidates if heading_level(lines[i]) == level]
        sections = [(i, criteria_section_items(lines, i, name)) for i in at_level]
        filled = [(index, items) for index, items in sections if items]
        if filled:
            return filled
    raise PlanFormatError(
        f"{name}: heading `{lines[candidates[0]].strip()}` has no criteria "
        "(no list item, and no paragraph under `Done when`); "
        "refusing to treat zero criteria as a pass"
    )


def ticket_criteria(ticket_text, name="ticket"):
    """Criteria from a ticket (or legacy flat plan), numbered in order and labelled by source
    (`Ticket #2`): the ticket's own numbering, never an id from the criteria file. Every section at the highest
    heading level that holds items is read, in document order; lower-level sections are not. Raises PlanFormatError
    when none are found or when a heading starts like a criteria heading but is not one."""
    lines = ticket_text.splitlines()
    for number, line in enumerate(lines, 1):
        if AC_HEADING_LOOSE.match(line) and not AC_HEADING.match(line):
            raise PlanFormatError(
                f"{name}:{number}: heading `{line.strip()}` is not a recognized criteria heading "
                f"({CRITERIA_HEADING_NAMES}); rename it or what it holds is not read"
            )
    sections = criteria_sections(lines, name)
    items = [item for _index, section_items in sections for item in section_items]
    return [{"number": n, "label": f"Ticket #{n}", "text": text} for n, text in enumerate(items, 1)]


CRITERIA_OWNER_USER = "user"
CRITERIA_OWNER_PLAN = "plan"
CRITERIA_OWNER_SESSION = "session"


DECISION_LOG_NAME = "03-decisions.md"


PLAN_FILE_NAMES = (SPEC_FILE_NAME, PLAN_ONLY_PLAN_NAME)
PLAN_GLOB = "*-05-plan.md"
PLAN_NAMES_TEXT = ", ".join(PLAN_FILE_NAMES) + f" or {PLAN_GLOB}"


def find_plan_in_dir(task_dir):
    """The first task-dir file named in `PLAN_FILE_NAMES`, else the single `PLAN_GLOB` match (legacy
    `<KEY>-05-plan.md` name); None when there is none. Raises PlanFormatError when several `PLAN_GLOB` files match."""
    for fixed_name in PLAN_FILE_NAMES:
        fixed = task_dir / fixed_name
        if fixed.is_file():
            return fixed
    matches = sorted(task_dir.glob(PLAN_GLOB))
    if len(matches) > 1:
        raise PlanFormatError(f"{task_dir} holds several {PLAN_GLOB}: {', '.join(m.name for m in matches)}")
    return matches[0] if matches else None


def plan_file_of(plan_path):
    """`plan_path` itself when it is not a folder; else the plan file inside the folder. Raises PlanFormatError naming
    the expected plan-file names when the folder holds none."""
    folder = pathlib.Path(plan_path)
    if not folder.is_dir():
        return folder
    plan_file = find_plan_in_dir(folder)
    if plan_file is None:
        raise PlanFormatError(f"{folder}: no plan file; expected {PLAN_NAMES_TEXT}")
    return plan_file


def ticket_beside(plan_path):
    """The plan folder's `00-ticket.md`, else its single `*-00-ticket.md`; None when there is none. Raises
    PlanFormatError naming the folder and the files when there are several `*-00-ticket.md` and no exact one, because
    no one of them can be picked."""
    folder = pathlib.Path(plan_path).parent
    exact_ticket = folder / TICKET_FILE_NAME
    if exact_ticket.is_file():
        return exact_ticket
    ticket_paths = sorted(folder.glob(f"*-{TICKET_FILE_NAME}"))
    if not ticket_paths:
        return None
    if len(ticket_paths) > 1:
        names = ", ".join(ticket.name for ticket in ticket_paths)
        raise PlanFormatError(f"{folder}: several tickets ({names}); keep one `*-00-ticket.md` in the plan folder")
    return ticket_paths[0]


def plan_author_criteria_missing(plan_path):
    """The names still missing for the plan author to own the criteria: `a plan.md` when the plan is not an existing
    file named `plan.md`, and `acceptance-criteria.md` when its folder lacks that file."""
    plan = pathlib.Path(plan_path)
    missing = []
    if plan.name != PLAN_ONLY_PLAN_NAME or not plan.is_file():
        missing.append(f"a {PLAN_ONLY_PLAN_NAME}")
    if not (plan.parent / CRITERIA_FILE_NAME).is_file():
        missing.append(CRITERIA_FILE_NAME)
    return missing


def criteria_entries_as_labelled(criteria_entries):
    """The criteria-file entries as ticket-shaped entries, each labelled by its id."""
    return [
        {"number": number, "label": entry["id"], "text": entry["text"]}
        for number, entry in enumerate(criteria_entries, 1)
    ]


def ticket_entries(ticket_text, ticket_name):
    """Return None without a ticket, [] without a recognized criteria heading, or nonempty entries.
    Raise on a malformed criteria heading or when no recognized section supplies criteria."""
    if ticket_text is None:
        return None
    try:
        return ticket_criteria(ticket_text, ticket_name)
    except NoCriteriaHeadingError:
        return []


def _select_criteria(ticket, ticket_name, entries, criteria_name, manual):
    if ticket:
        return ticket
    if entries:
        return criteria_entries_as_labelled(entries)
    if ticket is None:
        raise PlanFormatError(f"{criteria_name} holds no AC outside its manual-only section")
    if manual:
        return []
    raise _missing_criteria_heading(ticket_name)


def labelled_ticket_criteria(ticket_text, ticket_name="ticket", criteria_entries=None):
    """The ticket's criteria, labelled `Ticket #n`. A ticket with no Acceptance, Requirements or Done when heading
    (criteria under topical headings) takes `criteria_entries` instead (the non-manual entries parsed from
    acceptance-criteria.md), each labelled by its id; with no entries it raises the missing-heading error."""
    return run_criteria_entries(ticket_text, ticket_name, criteria_entries, None)


def run_criteria_entries(ticket_text, ticket_name, criteria_entries, criteria_name, *, manual_entries=()):
    """The labelled criteria of a run. `ticket_text` None (no ticket) takes the criteria file's non-manual entries,
    each labelled by its id, and raises when there are none. A headingless ticket with only manual file entries
    returns no ordinary labels; the manual IDs remain in scope for the verifier."""
    ticket = ticket_entries(ticket_text, ticket_name)
    return _select_criteria(ticket, ticket_name, criteria_entries, criteria_name, manual_entries)


def read_utf8(path):
    """The text of the file. A file that is not UTF-8 raises a PlanFormatError whose message starts with its full
    path; an OSError propagates naming its file."""
    try:
        return path.read_text()
    except UnicodeDecodeError as error:
        raise PlanFormatError(f"{path}: not UTF-8 ({error.reason} at byte {error.start})") from error


@dataclasses.dataclass
class PlanFolder:
    """A plan folder's files, each resolved on first use and kept: `plan` is the plan file (it may not exist yet; a
    folder with none anchors on `spec.md`), `ticket` the ticket beside it or None, `criteria` the
    acceptance-criteria.md file or None. `criteria_text`, `criteria_entries` and `ticket_text` read the files once."""

    folder: pathlib.Path
    with_criteria: bool = True
    plan_named: bool = False

    @classmethod
    def of(cls, path):
        """The folder of a plan file or of a plan folder."""
        path = pathlib.Path(path)
        if path.is_dir():
            return cls(path)
        plan_folder = cls(path.parent, plan_named=True)
        plan_folder.plan = path
        return plan_folder

    @classmethod
    def for_run(cls, ticket, plan, with_criteria=True):
        """The folder of a run's ticket (its plan when it has no ticket), which has the given ticket and plan."""
        plan_folder = cls((ticket or plan).parent, with_criteria, plan_named=True)
        plan_folder.ticket = ticket
        plan_folder.plan = plan
        return plan_folder

    @functools.cached_property
    def plan(self):
        """Raises PlanFormatError on several `PLAN_GLOB` files."""
        return find_plan_in_dir(self.folder) or self.folder / SPEC_FILE_NAME

    @functools.cached_property
    def ticket(self):
        """Raises PlanFormatError on several `*-00-ticket.md` files."""
        return ticket_beside(self.folder / SPEC_FILE_NAME)

    @property
    def criteria_path(self):
        return self.folder / CRITERIA_FILE_NAME

    @functools.cached_property
    def criteria(self):
        if not self.with_criteria or not self.criteria_path.is_file():
            return None
        return self.criteria_path

    @functools.cached_property
    def criteria_text(self):
        """The criteria file's text, None with no file."""
        if self.criteria is None:
            return None
        return read_utf8(self.criteria)

    @functools.cached_property
    def criteria_entries(self):
        """(entries, manual) parsed from the criteria file; ([], []) with no file."""
        if self.criteria is None:
            return [], []
        return parse_criteria_file(self.criteria_text, str(self.criteria))

    @functools.cached_property
    def ticket_text(self):
        """The ticket's text, None with no ticket."""
        if self.ticket is None:
            return None
        return read_utf8(self.ticket)

    @functools.cached_property
    def ticket_entries(self):
        return ticket_entries(self.ticket_text, str(self.ticket))

    def labelled_criteria(self):
        """Ordinary labelled criteria from cached ticket entries, falling back to criteria-file entries.
        A headingless ticket with only manual entries returns []."""
        entries, manual = self.criteria_entries
        return _select_criteria(self.ticket_entries, str(self.ticket), entries, str(self.criteria_path), manual)

    def owner(self):
        """`plan_owner.folder_owner` of this folder."""
        import plan_owner

        return plan_owner.folder_owner(self)


# Ticket-criteria drift. A plan or criteria file never cuts, narrows, splits or rewords a ticket criterion without the
# user's sign-off (or, for a ticket whose criteria a session owns, the session's ruling), so each ticket criterion's
# text must be the text of some AC in acceptance-criteria.md.
SIGN_OFF = re.compile(r"sign-?off", re.I)
SESSION_RULING_MARK = re.compile(rf"{SIGN_OFF.pattern}|\bruled\b|\bruling\b", re.I)
MARKDOWN_MARKS = re.compile(r"[*_`]")


def normalized_words(text):
    """The text without markdown marks (`*`, `_`, backticks) and with each run of whitespace made one space."""
    return " ".join(MARKDOWN_MARKS.sub("", text).split())


def sign_off_names(lines, entry, mark=SIGN_OFF):
    """True when a line holds the `mark` (a sign-off by default) and names the ticket AC: it quotes the
    AC's text or says `Ticket #<n>`."""
    label = ticket_label_pattern(entry)
    for line in lines:
        if mark.search(line) and (normalized_words(entry["text"]) in normalized_words(line) or label.search(line)):
            return True
    return False


def ticket_label_pattern(entry):
    """The regex for the label `Ticket #<n>` of the ticket AC `entry`."""
    return re.compile(rf"ticket\s*#{entry['number']}(?!\d)", re.I)


def names_ticket_criterion(lines, entry):
    """True when a line says `Ticket #<n>` for the ticket AC `entry`."""
    label = ticket_label_pattern(entry)
    return any(label.search(line) for line in lines)


def ac_drift_failures(
    ticket_text,
    criteria_text,
    spec_text,
    ticket_name=TICKET_FILE_NAME,
    criteria_name=CRITERIA_FILE_NAME,
    owner=CRITERIA_OWNER_USER,
    rewords_ruled=False,
):
    """One message for each ticket AC whose text (compared after markdown marks and whitespace are normalised)
    is the text of no AC in the criteria file, unless a line of the criteria file or of the spec's `## Plan Deviations`
    section holds a sign-off that names it. For a `session` owner, a line holding a ruling (`ruled`, `ruling`) counts
    too. With `rewords_ruled` (a standing ruling covers rewords), a criterion that an AC names as `Ticket #<n>` passes
    too: the change is a reword, not a cut. A criterion no AC names still fails. A ticket with no criteria heading
    has nothing to drift from and gives []; any other ticket the reader cannot parse raises
    PlanFormatError (`ticket_name:line:`)."""
    return drift_from_entries(
        ticket_entries(ticket_text, ticket_name), criteria_text, spec_text, criteria_name, owner, rewords_ruled
    )


def drift_from_entries(ticket_entries, criteria_text, spec_text, criteria_name, owner, rewords_ruled):
    if not ticket_entries:
        return []
    ac_texts = list(criteria_by_id(criteria_text, criteria_name).values())
    criteria_texts = {normalized_words(text) for text in ac_texts}
    spec_lines = spec_text.splitlines()
    deviation_lines = [
        spec_lines[index] for index in script_utils.heading_section_indexes(spec_lines, DEVIATIONS_HEADING)
    ]
    sign_off_lines = criteria_text.splitlines() + deviation_lines
    session_owned = owner == CRITERIA_OWNER_SESSION
    mark = SESSION_RULING_MARK if session_owned else SIGN_OFF
    failures = []
    for entry in ticket_entries:
        if normalized_words(entry["text"]) in criteria_texts or sign_off_names(sign_off_lines, entry, mark):
            continue
        if rewords_ruled and names_ticket_criterion(ac_texts, entry):
            continue
        if session_owned:
            failures.append(
                f"{criteria_name}: ticket AC {entry['number']} reads {entry['text'][:100]!r}: no AC "
                "in the criteria file carries this wording and no sign-off or ruling names it. Copy it "
                "verbatim into one AC, or add a line under `## Plan Deviations` that holds `ruling` and "
                f"names `Ticket #{entry['number']}`, with who and when (in `decide`, put "
                f"`Ticket #{entry['number']}` in `--ruling`)"
            )
            continue
        failures.append(
            f"{criteria_name}: ticket AC {entry['number']} reads {entry['text'][:100]!r}: no AC in "
            f"the criteria file carries this wording and no sign-off names it. Copy it verbatim into one "
            f"AC, or record the user's sign-off (who and when) naming it"
        )
    return failures
