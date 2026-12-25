"""A plan's Automated Verification items: their text and tags, the command each one runs and the gate environment."""

import pathlib
import re
import shutil

import script_utils
from plan_sections import MANUAL_HEADING, PHASE_HEADING, SUCCESS_GROUP_HEADING, PlanFormatError

AUTOMATED_HEADING = "#### Automated Verification"
AUTOMATED_HEADING_LINE = re.compile(r"^#{1,6}\s+Automated Verification\b")
# A top-level list item of any marker: "- x", "* x", "+ x", "1. x", "1) x".
TOP_LEVEL_LIST_ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s")
AUTOMATED_ITEM_BOX = re.compile(r"^- \[[ x]\]\s*")

# An Automated Verification item that says there is nothing to run: "- [ ] N/A — docs only", "- [ ] none".
# A bold label may come first when the word after it is N/A: "- [ ] **Test-verified**: N/A on the machines."
NO_AUTOMATED_CHECK = re.compile(r"^- \[[ x]\]\s*(?:[*_`]*\s*(?:n/a|none)\b|\*\*[^*]+\*\*:?\s*n/a\b)", re.IGNORECASE)

# An Automated Verification item that the code step never runs because the plan says another place does:
# "- [ ] **CI-verified**: the pipeline runs it", "- [ ] Human-only: look at the page", "- [ ] **Agent-run**: time the
# import on the real data" (the session or the branch check runs it and records its output). A bold label may come
# first.
DEFERRED_VERIFICATION = re.compile(
    r"^- \[[ x]\]\s*(?:\*\*[^*]+\*\*:?\s*)?[*_`]*\s*(?P<tag>ci-verified|human-only|agent-run)\b", re.IGNORECASE
)
AGENT_RUN_TAG = "agent-run"
DEFERRED_TAG_NAMES = {"ci-verified": "CI-verified", "human-only": "human-only", AGENT_RUN_TAG: AGENT_RUN_TAG}


def automated_verification_rows(lines, name="plan", first_line=1, strict=False, phase=None):
    """(index, line) for each item under an Automated Verification heading, in file order. A top-level list item
    that is not a checkbox (`- \\`make test\\``, `1. N/A — docs only`) is read as an open box: its line comes back as
    `- [ ] <text>`. See verification_list_items for where the list ends and what `strict` raises."""
    verification_items = []
    for index, line in verification_list_items(lines, name, first_line, strict, phase):
        if not AUTOMATED_ITEM_BOX.match(line):
            line = TOP_LEVEL_LIST_ITEM.sub("- [ ] ", line, count=1)
        verification_items.append((index, line))
    return verification_items


def phase_verification_rows(plan_lines, section, closing, plan_name, phase_id):
    # (index, line) of the checkbox items to check in one phase section, indexes relative to the section. A closing
    # phase has no Automated Verification heading, so every checkbox line in it counts.
    section_lines = plan_lines[section["start"] : section["end"]]
    if closing:
        return [(index, line) for index, line in enumerate(section_lines) if AUTOMATED_ITEM_BOX.match(line)]
    return automated_verification_rows(section_lines, plan_name, section["start"] + 1, strict=True, phase=phase_id)


def plain_verification_item_warnings(lines, name="plan", first_line=1):
    """One `name:line: warning:` row for each top-level list item under Automated Verification that is not a checkbox,
    which automated_verification_rows reads as an open box."""
    return [
        f"{name}:{first_line + index}: warning: list item `{line.strip()[:80]}` under the Automated Verification "
        f"heading is not a checkbox; it is read as an open `- [ ]` check. Write it as `- [ ] <check>` "
        f"(or `- [ ] N/A — <reason>`), or move it out of the section"
        for index, line in verification_list_items(lines, name, first_line)
        if not AUTOMATED_ITEM_BOX.match(line)
    ]


def _refuse_misworded_heading(line, location):
    """Raise PlanFormatError when a heading of any level names automated verification in words other than the
    Automated Verification heading."""
    lowered = line.lower()
    misworded = (
        "automated" in lowered
        and "verif" in lowered
        and not MANUAL_HEADING.match(line)
        and not PHASE_HEADING.match(line)
    )
    if not misworded:
        return
    raise PlanFormatError(
        f"{location}: heading `{line.strip()}` is not a verification heading; "
        f"rename it to `{AUTOMATED_HEADING}` for commands, or `#### Manual Verification:` for human "
        f"checks, or its items are not read"
    )


def verification_list_items(lines, name="plan", first_line=1, strict=False, phase=None):
    """(index, line) for each top-level list item under an Automated Verification heading of any level, checkbox or
    not, in file order. The list ends at the next heading of level 4 or higher up (or of its own level, when that is
    deeper than 4), the next Success Criteria, Automated Verification or Manual Verification heading of any level, or a
    `---` rule. A heading that names automated
    verification in other words raises PlanFormatError when `strict` is set (`name:line:`, then `Phase <phase>:` when
    given; `first_line` is the file line of lines[0]), because its items would otherwise be read as absent. A Manual
    Verification heading is never misworded."""
    verification_items = []
    open_level = None
    for index, line in enumerate(lines):
        heading = script_utils.MARKDOWN_HEADING.match(line)
        if heading:
            level = len(heading.group(1))
            if AUTOMATED_HEADING_LINE.match(line):
                open_level = level
                continue
            if strict:
                location = f"{name}:{first_line + index}" + (f": Phase {phase}" if phase else "")
                _refuse_misworded_heading(line, location)
            if open_level is not None and (level <= max(open_level, 4) or SUCCESS_GROUP_HEADING.match(line)):
                open_level = None
            continue
        if line.strip() == "---":
            open_level = None
        if open_level is not None and TOP_LEVEL_LIST_ITEM.match(line):
            verification_items.append((index, line))
    return verification_items


# A `git diff` span that ends or starts at a branch name that moves: `main...HEAD`, `origin/master..HEAD`. Once the
# branch merges, that span is empty, so a box that diffs it passes after merge with nothing read.
MOVING_BASE_DIFF = re.compile(
    r"git\s+(?:-\S+\s+)*diff\b[^`\n]*?(?<![\w./-])(?:origin/|upstream/)?(?:main|master|develop|trunk)\.\.\.?[\w./^~-]+"
)
MOVING_BASE_DIFF_FIX = (
    "it diffs a moving branch name, which is empty once the branch merges. Diff two recorded commit ids "
    "(`<base-sha>..<head-sha>`) or the merge's first parent (`<merge-sha>^1..<merge-sha>`), and make the box fail "
    'on an empty diff: `test -n "$(git diff --name-only <base-sha>..<head-sha>)"`'
)


def moving_base_diff(line):
    """True for an Automated Verification item whose command diffs a span that starts at a branch name that moves."""
    return bool(MOVING_BASE_DIFF.search(line))


def automated_item_text(line):
    """The words of an Automated Verification item, without the `- [ ]` box."""
    return AUTOMATED_ITEM_BOX.sub("", line.strip())


def deferred_verification_tag(line):
    """ "CI-verified", "human-only" or "agent-run" for an Automated Verification item tagged that way, else None."""
    tag_match = DEFERRED_VERIFICATION.match(line)
    return DEFERRED_TAG_NAMES[tag_match.group("tag").lower()] if tag_match else None


def runs_no_command(line):
    """True for an Automated Verification item that gets no command run: it says N/A or none, or it is left to CI or
    a person, or it is tagged Agent-run (the session or the branch check runs it, never the plan check)."""
    return bool(NO_AUTOMATED_CHECK.match(line) or deferred_verification_tag(line))


# `env` may lead the assignments (`env CI=1 cargo test`) or stand alone (`env cargo test`).
COMMAND_START = re.compile(
    r"^(?:env\s+)?(?:" + script_utils.ENV_PREFIX.pattern + r")?"
    r"(cd |npm |npx |pnpm |yarn |git |node |python3? |pytest|ruff |bash |curl |make "
    r"|cargo |go |deno |bun |uv |poetry |pipenv |pdm |tsc\b|eslint |vitest|jest|mvn |gradle |\./"
    r"|dotnet |docker |just |rake |bundle |ruby |php |composer |mix |swift |sbt |bazel |tox\b"
    r"|mypy |pyright|sh )"
)
# Exclude these names and `tail` in follow mode from PATH fallback, even for programs that can finish, like `sleep`.
NOT_A_CHECK_PROGRAMS = ("claude", "yes", "watch", "top", "htop", "less", "more", "vi", "vim", "nano", "sleep")
TAIL_FOLLOWS = re.compile(r"^(?:-[A-Za-z0-9]*[fF][A-Za-z0-9]*|--follow(?:=\w+)?)$")
SHELL_CODE_PROBLEM = (
    "it hands a shell its code with `-c`, which the plan format forbids (the shell hook also blocks "
    "it when run by hand); write the command plainly, or put the pipeline in an executable repo "
    "script and run `path/to/script args`"
)


def never_returns(words):
    name = pathlib.PurePath(words[0]).name
    return name in NOT_A_CHECK_PROGRAMS or (name == "tail" and any(TAIL_FOLLOWS.match(word) for word in words[1:]))


def starts_like_a_program_here(span, repo_dir, *, allow_path_lookup=True):
    """Look up a candidate's leading name without validating the span as shell syntax."""
    program = script_utils.first_command_word(span)
    if not program:
        return False

    has_slash = "/" in program
    if has_slash and repo_dir is not None and script_utils.is_executable_file_inside(repo_dir, program):
        return True
    # Relative paths with a slash resolve from the working directory, not PATH.
    if not allow_path_lookup or (has_slash and not pathlib.PurePath(program).is_absolute()):
        return False
    candidate = script_utils.without_leading_env_assignments(span)
    return candidate != program and shutil.which(program) is not None


def _accepts_fallback_command(span, repo_dir):
    from bash_ast import read_command

    command = script_utils.without_leading_env_assignments(span)
    parsed = read_command(command)
    statement = parsed.statements[0] if parsed.readable and parsed.statements else None
    if statement is None or statement.name_start != 0:
        return False
    program = statement.raw_words[0]
    # Only a plain leading program qualifies for fallback lookup; quoted arguments are fine.
    if program != statement.words[0] or command[len(program) : len(program) + 1].strip():
        return False

    allow_path_lookup = len(statement.words) > 1 and not never_returns(statement.words)
    return starts_like_a_program_here(span, repo_dir, allow_path_lookup=allow_path_lookup)


def first_command_span(line, spans, repo_dir):
    """First recognized prefix, else last eligible span after the em dash, else first eligible span anywhere."""
    from criteria_verdict import without_negation

    candidates = [without_negation(span) for span in spans]
    for span in candidates:
        if COMMAND_START.match(span):
            return span

    _, _, after_dash = line.partition(" — ")
    spans_after_dash = [without_negation(span) for span in script_utils.backticked_spans(after_dash)]
    fallbacks = [*reversed(spans_after_dash), *candidates]
    return next((span for span in fallbacks if _accepts_fallback_command(span, repo_dir)), None)


# A round bracket, with one more pair allowed inside it.
ROUND_BRACKET = re.compile(r"\((?:[^()]|\([^()]*\))*\)")


def without_command_notes(line):
    """The item without each round bracket that holds a backticked command beside other words, such as (needs
    `docker compose up -d`). Such a command is a note and never runs; one alone in its bracket is the item's own."""
    spans_masked = script_utils.BACKTICKED.sub(lambda span: "`" * len(span[0]), line)
    kept = []
    kept_from = 0
    for bracket in ROUND_BRACKET.finditer(spans_masked):
        inside = line[bracket.start() + 1 : bracket.end() - 1].strip()
        if not script_utils.BACKTICKED.search(inside) or script_utils.BACKTICKED.fullmatch(inside):
            continue
        kept.append(line[kept_from : bracket.start()])
        kept_from = bracket.end()
    return "".join(kept) + line[kept_from:]


BOLD_LABEL = re.compile(r"^\*\*[^*]+\*\*:?\s*")
# "what it checks - `npm test`", the shape the plan format asks for.
DASH_BEFORE_SPAN = re.compile(r"\s[\u2013\u2014-]\s+`([^`]+)`")


def without_description(line, repo_dir):
    """The item from the dash that its command follows, so that a command the description quotes never runs. An item
    that opens with its command, or has no command right after a dash, comes back whole."""
    from criteria_verdict import without_negation

    item_text = BOLD_LABEL.sub("", automated_item_text(line))
    if item_text.startswith("`"):
        return line

    for dash in DASH_BEFORE_SPAN.finditer(item_text):
        span = without_negation(dash.group(1))
        if COMMAND_START.match(span) or _accepts_fallback_command(span, repo_dir):
            return item_text[dash.start() :]
    return line


def verification_item(line, repo_dir):
    """Return (selected command, validation problem). A deferred or N/A item has neither."""
    from command_words import words_with_operators
    from criteria_verdict import without_leading_cd_and_env
    from launched_command import shell_code_argument

    if runs_no_command(line):
        return None, None

    text_without_notes = without_command_notes(line)
    own_text = without_description(text_without_notes, repo_dir)
    spans = script_utils.backticked_spans(own_text)
    if not spans:
        return None, (
            "it has no backticked command outside a note in brackets and is not marked N/A, CI-verified, human-only "
            "or agent-run"
        )
    span = first_command_span(own_text, spans, repo_dir)
    if span is None:
        start_words = [f"`{script_utils.first_command_word(span) or span}`" for span in spans]
        return None, (
            "no backticked span starts with a program on PATH (with an argument) or an executable file in the repo "
            f"(it starts with {', '.join(start_words)})"
        )
    words = words_with_operators(without_leading_cd_and_env(span)) or []
    return (None, SHELL_CODE_PROBLEM) if shell_code_argument(words) is not None else (span, None)


def verification_command(line, repo_dir=None):
    command, _ = verification_item(line, repo_dir)
    return command


def verification_commands(plan_text, repo_dir, *, for_env=False):
    """The selected Automated Verification commands, each once in file order."""
    items = automated_verification_rows(plan_text.splitlines())
    commands = (verification_command(line, repo_dir) for _, line in items if not for_env or "=" in line)
    selected = filter(None, commands)
    return list(dict.fromkeys(selected))


def gate_env(plan_text, repo_dir=None):
    """The first literal leading `NAME=value` per name from selected commands in file order."""
    return script_utils.leading_env_assignments(verification_commands(plan_text, repo_dir, for_env=True))
