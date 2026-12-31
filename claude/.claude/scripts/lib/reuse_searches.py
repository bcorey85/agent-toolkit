"""Reuse Map searches: the search each new unit's Reuse Map line ran, rerun and compared.

A new unit's line in a plan's `## Reuse Map` reads

    - New `<name>`. <what architect-core's Reuse Map asks for>. Searched: `rg <args>` → <N> hits

or, for a unit that the breakdown page beside the plan has,

    - New `<name>`: on the page, "<headline>"

whose closest piece then has to stand under that headline in the page's notes. An item that moves code shows it as
`today` on the page instead. A page from before the notes has either as a bullet of its own.

N is the number of lines the search prints. The check reruns the search from the repo root, with the plan's folder
left out (only the plan file when it sits at the repo root), and fails a line whose count differs, whose search is not
one `rg` call, or whose patterns all hold the unit's name.
"""

import os
import pathlib
import re
import subprocess
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent)]
import script_utils
from launched_command import resolved_command_words
from plan_file_names import BREAKDOWN_FILE_NAME, BREAKDOWN_NOTES_FILE_NAME
from rg_options import FILE_OPTIONS, PROGRAM_OPTIONS, REGEXP_OPTIONS, parse_rg_arguments

REUSE_MAP_HEADING = "Reuse Map"
NEW_UNIT_LINE = re.compile(r"^\s*[-*]\s+New\s+`([^`]+)`")
SEARCH_LINE = re.compile(r"Searched:\s*`([^`]+)`\s*(?:→|->)\s*(\d+)\s+hits?\b")
SEARCH_FORM = "- New `<name>`. Nearest: <piece>. ... Searched: `rg <args>` → <N> hits"
PAGE_ITEM = re.compile(r'^\s*[-*]\s+New\s+`[^`]+`:\s+on the page,\s+"(.+)"\s*$')
PAGE_HEADING = re.compile(r"^#{1,2}\s")
CLOSEST_OR_MOVED = re.compile(r"^\s*[-*]\s+[`*]*(?:closest|today)[`*]*:[`*]*\s*\S")
TODAY_COMMENT = re.compile(r"^\s*(?:#|//|--|/\*|<!--)\s*today\b", re.I)
SEARCH_TIMEOUT_SECONDS = 60


def pattern_file_lines(file_name, repo_dir):
    """The patterns a `-f` file holds, one per line, or an error text when the file cannot be read."""
    try:
        text = (repo_dir / file_name).read_text()
    except (OSError, UnicodeDecodeError) as error:
        return f"the pattern file `{file_name}` cannot be read: {error}"
    return [line for line in text.splitlines() if line]


def search_patterns(words, repo_dir):
    """The pattern words of an `rg` call (every -e and -f pattern, else the first operand), or an error text."""
    parsed = parse_rg_arguments(words[1:])
    patterns = []
    has_pattern_option = False
    for option in parsed.options:
        if option.name in REGEXP_OPTIONS:
            has_pattern_option = True
            if option.value is not None:
                patterns.append(option.value)
        elif option.name in FILE_OPTIONS:
            has_pattern_option = True
            if option.value is not None:
                file_patterns = pattern_file_lines(option.value, repo_dir)
                if isinstance(file_patterns, str):
                    return file_patterns
                patterns.extend(file_patterns)
    if has_pattern_option:
        return patterns
    return parsed.operands[:1]


def program_option(words):
    """The first option of an `rg` call that runs another program, or None."""
    for option in parse_rg_arguments(words[1:]).options:
        if option.name in PROGRAM_OPTIONS:
            return option.name
    return None


def left_out_glob(plan_rel):
    """The rg glob that leaves out the plan's own folder, or only the plan file when it sits at the repo root."""
    plan_folder = os.path.dirname(plan_rel)
    if plan_folder:
        return f"--glob=!{plan_folder}/**"
    return f"--glob=!{plan_rel}"


def with_left_out_glob(words, plan_rel):
    """The call with the plan-folder glob after the plan's own words, where rg gives it precedence; before `--`."""
    glob = left_out_glob(plan_rel)
    if "--" not in words:
        return [*words, glob]
    split = words.index("--")
    return [*words[:split], glob, *words[split:]]


def search_hits(words, repo_dir, plan_rel):
    """The number of lines the search prints with the plan's folder left out, or an error text."""
    command = with_left_out_glob(words, plan_rel) if plan_rel else words
    try:
        finished = subprocess.run(
            command,
            cwd=repo_dir,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=SEARCH_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return f"the search did not run: {error}"
    if finished.returncode > 1:
        return f"rg failed: {finished.stderr.strip()}"
    return len([line for line in finished.stdout.splitlines() if line.strip()])


def item_lines(file, headline):
    """The lines under `## headline` up to the next heading outside a code block, or None without that headline."""
    lines = file.read_text().splitlines()
    fenced = script_utils.fenced_line_indexes(lines)
    headings = [index for index, line in enumerate(lines) if index not in fenced and PAGE_HEADING.match(line)]
    start = next((index for index in headings if lines[index].strip() == f"## {headline}"), None)
    if start is None:
        return None
    end = next((index for index in headings if index > start), len(lines))
    return lines[start + 1 : end]


def page_item_failure(name, headline, page):
    """The failure text of a new unit that names an item of the breakdown page, or None when that item holds."""
    if not page.is_file():
        return f"New unit `{name}` names an item of {page}, which does not exist."
    on_page = item_lines(page, headline)
    if on_page is None:
        return f'New unit `{name}`: {page} has no headline "{headline}".'

    notes = page.with_name(BREAKDOWN_NOTES_FILE_NAME)
    in_notes = (item_lines(notes, headline) or []) if notes.is_file() else []
    names_piece = any(CLOSEST_OR_MOVED.match(line) for line in [*on_page, *in_notes])
    shows_today = any(TODAY_COMMENT.match(line) for line in on_page)
    if names_piece or shows_today:
        return None
    return f'New unit `{name}`: "{headline}" has no `closest:` line in {notes} and no `today` code in {page}.'


def search_failure(name, line, repo_dir, plan_rel):
    # The failure text of one new unit's line, or None when its search holds.
    search = SEARCH_LINE.search(line)
    if search is None:
        return f"New unit `{name}` has no search line. Expected form: {SEARCH_FORM}"

    command_text, claimed = search.group(1), int(search.group(2))
    commands = resolved_command_words(command_text)
    if len(commands) != 1 or not commands[0] or commands[0][0] != "rg":
        return f"New unit `{name}`: the search must be one `rg` call, not `{command_text}`."
    words = commands[0]
    banned = program_option(words)
    if banned is not None:
        return f"New unit `{name}`: the search may not run another program (`{banned}`)."
    patterns = search_patterns(words, repo_dir)
    if isinstance(patterns, str):
        return f"New unit `{name}`: {patterns}"
    if not patterns or all(name.lower() in pattern.lower() for pattern in patterns):
        return f"New unit `{name}`: search by what the unit does, not only by its name: `{command_text}`."

    hits = search_hits(words, repo_dir, plan_rel)
    if isinstance(hits, str):
        return f"New unit `{name}`: {hits}"
    if hits != claimed:
        return f"New unit `{name}`: the line says {claimed} hits, the rerun of `{command_text}` prints {hits}."
    return None


def search_failures(plan_lines, plan_path, repo_dir):
    """One row per new unit in the plan's Reuse Map whose search is missing, malformed or does not match its rerun."""
    repo_dir = pathlib.Path(repo_dir)
    plan_abs = pathlib.Path(plan_path).resolve()
    plan_rel = os.path.relpath(plan_abs, repo_dir.resolve()) if plan_abs.is_relative_to(repo_dir.resolve()) else ""
    rows = []
    for index in script_utils.heading_section_indexes(plan_lines, REUSE_MAP_HEADING):
        line = plan_lines[index]
        unit = NEW_UNIT_LINE.match(line)
        if unit is None:
            continue
        page_item = PAGE_ITEM.match(line)
        if page_item:
            failure = page_item_failure(unit.group(1), page_item.group(1), plan_abs.parent / BREAKDOWN_FILE_NAME)
        else:
            failure = search_failure(unit.group(1), line, repo_dir, plan_rel)
        if failure:
            rows.append(f"{plan_path}:{index + 1}: {failure}")
    return rows
