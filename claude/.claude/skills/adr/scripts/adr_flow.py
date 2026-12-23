#!/usr/bin/env python3
"""Fixed steps of the /adr skill in one call each.

  adr_flow.py prep [<path-or-ticket>]
  adr_flow.py prep-close [<absolute-plan-or-task-dir>]
  adr_flow.py check <adr-path>
  adr_flow.py finish <adr-path> [--task-dir <absolute-task-dir>] [--draft-is-current] [--keep-task-dir]
  adr_flow.py finish --no-adr --task-dir <absolute-task-dir>
  adr_flow.py finish-close <adr-path> [--task-dir <absolute-task-dir>] [--draft-is-current] [--extra-file <name>]...
  adr_flow.py cleanup-close --task-dir <absolute-task-dir> [--extra-file <name>]...

Env overrides (tests): ADR_RESOLVE_SCRIPT, ADR_TEMPLATE, ADR_GH.
Exit: 0 ok, 1 usage / not a repo / check failed, 2 refused delete.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import NamedTuple

CLAUDE_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(CLAUDE_DIR / "scripts" / "lib"))
import plan_folder_files
import plan_format
import review_credit
import script_utils

RESOLVE_SCRIPT = script_utils.toolkit_script("ADR_RESOLVE_SCRIPT", "scripts/tools/resolve-task-dir.sh")
TEMPLATE_PATH = script_utils.toolkit_script("ADR_TEMPLATE", "skills/adr/adr-template.md")
GH_COMMAND = os.environ.get("ADR_GH") or "gh"

TASK_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
TICKET_KEY_PATTERN = re.compile(rf"^({plan_format.TICKET_KEY})(?:-(.+))?$")
SOURCE_FILES = ("spec.md", "03-decisions.md", "02-research.md")
DEFAULT_BRANCHES = ("main", "master")

SECTION_CAPS = {"Problem": 8, "Decision": 8, "Alternatives rejected": 12, "Assumptions": 6, "Watch out for": 10}
TLDR_SENTENCE_CAP = 3
REQUIRED_SECTIONS = ("TL;DR", "Problem", "Decision", "Alternatives rejected", "Assumptions", "Watch out for")
ASK_USER_SECTIONS = ("Alternatives rejected", "Assumptions")
REQUIRED_HEADER_FIELDS = ("Status", "Date", "Reversibility")
ALLOWED_EXTRA_SECTIONS = ("Addenda", "Related")
KNOWN_SECTIONS = REQUIRED_SECTIONS + ALLOWED_EXTRA_SECTIONS

BRACKET_PATTERN = re.compile(r"\[([^\]]*)\](?:\(([^)]*)\))?")
CHECKBOX_MARKS = (" ", "x", "X")
LINK_TARGET_MARKS = ("://", "/", ".", "#")
TEMPLATE_TOKENS = ("ABC-XXX", "ABC-YYY", "repo#NNN")
CODE_SAFE_TEMPLATE_TOKENS = ("[subsystem]",)
ABBREVIATION_PATTERN = re.compile(r"\b(e\.g|i\.e)\.")
INLINE_CODE_PATTERN = re.compile(r"`[^`]*`")
ISO_DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\b")

PENDING_PR = "(pending)"
NO_VALUE = "(none)"
SOURCES_HEADING = "sources (read with Read; bodies are not printed):"
NO_TASK_DIR_LINE = "no task dir to delete: finish takes no --task-dir"
KEEP_WORD = "keep"
MODEL_STEPS_PREP = (
    "Model still does: read the sources above with Read, draft the ADR, ask the user when Alternatives "
    "rejected or Assumptions cannot be filled, Write the draft to the target path, then run "
    "`adr_flow.py finish <draft> [--task-dir <absolute task dir>]{keep_flag}`."
)
MODEL_STEPS_AMBIGUOUS = "Model still does: ask the user which candidate is the source, then rerun prep with it."
MODEL_STEPS_FINISH = (
    "Model still does: ask the user `Drafted to <path>. Adjust?`, apply their edits, "
    "then run `adr_flow.py check <path>`."
)


class RefusedError(Exception):
    pass


class FinishOptions(NamedTuple):
    """The flags of a finish or finish-close call. `closing` is finish-close; only it takes `extra_files`."""

    task_dir: str | None
    draft_is_current: bool
    keep_task_dir: bool
    closing: bool
    extra_files: tuple[str, ...]


def run(command, cwd=None, timeout=30):
    try:
        return subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess(command, 127, "", str(error))


def _git_root(path=None, message="adr-flow: not inside a git repository"):
    root = script_utils.repo_root(path)
    if root is None:
        print(message, file=sys.stderr)
    return root


def default_branches(root):
    names = set(DEFAULT_BRANCHES)
    origin_head = script_utils.remote_default_branch(root, RefusedError)
    if origin_head:
        names.add(str(origin_head).removeprefix("origin/"))
    return names


def resolve_task_dir(root, argument):
    command = ["bash", RESOLVE_SCRIPT, *([argument] if argument else [])]
    resolution = run(command, cwd=root)
    lines = [line for line in resolution.stdout.splitlines() if line.strip()]
    kind = {0: "task-dir", 5: "legacy-plan", 3: "ambiguous", 4: "none"}.get(resolution.returncode)
    if kind is None:
        raise SystemExit(f"adr-flow: resolve-task-dir.sh exited {resolution.returncode}: {resolution.stderr.strip()}")
    return kind, lines, resolution.stderr.strip()


def split_key_slug(name):
    match = TICKET_KEY_PATTERN.match(name)
    return (match.group(1), match.group(2) or "") if match else None


def ticket_key_for(argument, task_name, branch_name):
    arg_parts = split_key_slug(argument.upper())
    if arg_parts and not arg_parts[1]:
        return arg_parts[0]
    for name in (task_name, branch_name):
        parts = split_key_slug(name)
        if parts:
            return parts[0]
    return None


def prep_target_slug(key, task_name, branch, closing):
    branch_name = branch.removeprefix("feature/")
    if key:
        slug = next(
            (
                f"{key}-{parts[1]}" if parts[1] else key
                for name in (task_name, branch_name)
                if (parts := split_key_slug(name)) and parts[0] == key
            ),
            key,
        )
    else:
        slug = (branch_name if branch.startswith("feature/") else "") or task_name or None
    return (slug or branch).replace("/", "-") or None if closing else slug


def ticket_url(task_dir):
    ticket_file = Path(task_dir) / "00-ticket.md"
    if not ticket_file.is_file():
        return None
    for line in ticket_file.read_text(errors="replace").splitlines():
        match = re.search(r"\*\*URL:\*\*\s*(\S+)", line)
        if match:
            return match.group(1)
    return None


def detect_pr(root, branch):
    if not branch or branch in default_branches(root):
        return PENDING_PR
    view = run([GH_COMMAND, "pr", "view", "--json", "url", "-q", ".url"], cwd=root, timeout=20)
    if view.returncode == 0 and view.stdout.strip().startswith("http"):
        return view.stdout.strip()
    listing = run(
        [GH_COMMAND, "pr", "list", "--head", branch, "--state", "all", "--json", "url", "--limit", "1"],
        cwd=root,
        timeout=20,
    )
    if listing.returncode == 0:
        pull_requests = json.loads(listing.stdout or "[]")
        if pull_requests and str(pull_requests[0].get("url", "")).startswith("http"):
            return pull_requests[0]["url"]
    return PENDING_PR


def source_line(path):
    if not path.is_file():
        return f"- {path} (missing)"
    return f"- {path} ({len(path.read_text(errors='replace').splitlines())} lines)"


def task_dir_problem(root, task_dir):
    plans_dir = root / "docs" / "plans"
    given = Path(os.path.abspath(task_dir))
    if given.parent != plans_dir:
        return f"{task_dir} is not exactly one slug under {plans_dir}"
    if not TASK_SLUG_PATTERN.match(given.name):
        return f"{given}: slug `{given.name}` does not match the task-dir grammar {TASK_SLUG_PATTERN.pattern}"
    return None


def classify_task_dir(root, kind, resolved_lines):
    if kind not in ("task-dir", "legacy-plan"):
        return kind, None, None
    task_path = root / resolved_lines[0]
    if kind == "legacy-plan":
        return kind, task_path, None
    problem = task_dir_problem(root, task_path)
    if problem is None:
        return kind, task_path, None
    if Path(os.path.abspath(task_path)).parent == root / "docs" / "eng-specs":
        return "old-style-dir", task_path, None
    return kind, task_path, problem


def _prep_source_lines(kind, task_path, resolve_error, *, close_folder=None):
    if kind == "task-dir":
        url = ticket_url(task_path) or "(none recorded; use the key as plain text)"
        sources = [task_path / name for name in SOURCE_FILES]
        finish_verb = "finish-close" if close_folder is not None else "finish"
        if close_folder is not None:
            sources[0] = close_folder.plan
        return [
            f"ticket url: {url}",
            f"task dir: {task_path} (pass exactly this to {finish_verb} --task-dir)",
            SOURCES_HEADING,
            *(source_line(path) for path in sources),
        ]
    if kind == "old-style-dir":
        return [
            f"old-style plan dir: {task_path}",
            NO_TASK_DIR_LINE,
            SOURCES_HEADING,
            *(source_line(path) for path in sorted(task_path.rglob("*")) if path.is_file()),
        ]
    if kind == "legacy-plan":
        return [f"legacy flat plan: {task_path}", NO_TASK_DIR_LINE, SOURCES_HEADING, source_line(task_path)]
    return [f"no spec ({resolve_error}): use the conversation, the branch diff and the ticket"]


def is_committed(root, relative):
    listing = run(["git", "--literal-pathspecs", "ls-tree", "HEAD", "--", relative], cwd=root)
    return listing.returncode == 0 and bool(listing.stdout.strip())


def is_own_record(root, target):
    """True when the record is committed and this branch changed it."""
    relative = target.relative_to(root).as_posix()
    return is_committed(root, relative) and review_credit.branch_changed_path(root, relative, "HEAD")


def _resolve_prep_input(root, argument, *, closing):
    if closing:
        if not argument:
            return "none", [], "no task folder supplied", None
        candidate = Path(argument)
        folder = plan_format.PlanFolder.of(candidate)
        _check_task_dir_path(root, folder.folder)
        if candidate != folder.folder and not candidate.is_file():
            raise RefusedError(f"{candidate}: expected the existing plan file or its exact folder")
        return "task-dir", [str(folder.folder)], "", folder
    return (*resolve_task_dir(root, argument), None)


def prep(raw_argument, *, closing=False):
    words = raw_argument.split()
    remaining = words if closing else [word for word in words if word.lower() != KEEP_WORD]
    argument, keep_requested = (" ".join(remaining) if not closing else raw_argument), len(remaining) != len(words)

    root = _git_root()
    if root is None:
        return 1
    if any(ch.isspace() for ch in argument) and not (os.path.exists(argument) or os.path.exists(root / argument)):
        print(
            f"adr-flow: prep takes one path or ticket key plus an optional keep; got: {raw_argument}",
            file=sys.stderr,
        )
        return 1

    branch = script_utils.current_branch(root) or ""
    kind, resolved_lines, resolve_error, close_folder = _resolve_prep_input(root, argument, closing=closing)
    kind, task_path, task_problem = classify_task_dir(root, kind, resolved_lines)
    if task_problem:
        print(f"not a task dir: {task_problem}", file=sys.stderr)
        return 1

    task_name = task_path.name.removesuffix(".md") if task_path else ""
    key = ticket_key_for(argument, task_name, branch.removeprefix("feature/"))
    report = ["# adr prep", f"repo: {root}", f"branch: {branch or '(detached)'}", f"ticket key: {key or NO_VALUE}"]

    if kind == "ambiguous":
        rerun_arg = f'"<one candidate path above> {KEEP_WORD}"' if keep_requested else "<one candidate path above>"
        report.extend(
            [
                "AMBIGUOUS: several matches, no target chosen. Candidates:",
                *(f"- {root / line}" for line in resolved_lines),
                f"rerun: python3 {Path(__file__).resolve()} prep {rerun_arg}",
                "",
                MODEL_STEPS_AMBIGUOUS,
            ]
        )
        print("\n".join(report))
        return 0

    slug = prep_target_slug(key, task_name, branch, closing)
    if slug is None:
        report.append("target: (no ticket key or feature/<slug> branch: ask the user for a name)")
    else:
        target = root / "docs" / "decisions" / f"{slug}.md"
        report.append(f"target: {target}")
        if closing and target.exists() and is_own_record(root, target):
            report.append(f"OWN RECORD: {target} is this branch's own record. Run finish-close on it.")
        elif target.exists():
            report.append(f"COLLISION: {target} already exists. Ask the user: pick another name or supersede it.")

    template_file = Path(TEMPLATE_PATH)
    template_body = (
        template_file.read_text().rstrip() if template_file.is_file() else f"(template missing: {TEMPLATE_PATH})"
    )
    report.extend(
        [
            f"date: {date.today().isoformat()}",
            f"PR: {detect_pr(root, branch)}",
            *_prep_source_lines(kind, task_path, resolve_error, close_folder=close_folder),
            "\n## Template",
            template_body,
        ]
    )
    if not closing:
        keep_flag = " --keep-task-dir" if keep_requested else ""
        report.extend(["", MODEL_STEPS_PREP.format(keep_flag=keep_flag)])
    print("\n".join(report))
    return 0


def parse_adr(text):
    raw_lines = text.splitlines()
    fenced = script_utils.fenced_line_indexes(raw_lines)
    header_lines, sections, first_seen, repeats = [], {}, {}, []
    current_lines, in_comment = header_lines, False

    for index, raw_line in enumerate(raw_lines):
        is_fenced = index in fenced
        line = raw_line if is_fenced else None
        if not is_fenced:
            line, in_comment = script_utils.visible_text(raw_line, in_comment)
        heading = None if is_fenced else re.match(r"^## (.+?)\s*$", line)
        if heading:
            name = heading.group(1)
            if name in sections:
                repeats.append((name, first_seen[name], index + 1))
            else:
                sections[name] = []
                first_seen[name] = index + 1
            current_lines = sections[name]
        elif line.strip():
            current_lines.append((index + 1, line, is_fenced))
    return header_lines, sections, repeats, first_seen


def has_placeholder(line):
    if any(token in line for token in CODE_SAFE_TEMPLATE_TOKENS):
        return True
    outside_code = INLINE_CODE_PATTERN.sub("", line)
    if any(token in outside_code for token in TEMPLATE_TOKENS):
        return True
    for match in BRACKET_PATTERN.finditer(outside_code):
        label, target = match.group(1), match.group(2)
        if (target is None and label not in CHECKBOX_MARKS) or (
            target is not None and not any(mark in target for mark in LINK_TARGET_MARKS)
        ):
            return True
    return False


def header_field_value(header_lines, field):
    pattern = re.compile(rf"^\s*[-*]\s+\*\*{field}(?::\*\*|\*\*:)\s*(\S.*)$")
    for _, text, is_fenced in header_lines:
        if not is_fenced and (match := pattern.match(text)):
            return match.group(1)
    return None


def _check_adr_sections(adr_path, sections, repeats, first_seen):
    allowed = ", ".join(f"`## {name}`" for name in KNOWN_SECTIONS)
    problems = [f"{adr_path}:{rep}: heading `## {name}` repeats line {first}" for name, first, rep in repeats]
    problems.extend(
        f"{adr_path}:{first_seen[name]}: unknown section `## {name}`; allowed sections: {allowed}; "
        "use ### for a sub-heading"
        for name in sections
        if name not in KNOWN_SECTIONS
    )
    problems.extend(f"{adr_path}: missing section `## {name}`" for name in REQUIRED_SECTIONS if name not in sections)
    return problems


def _check_adr_content(adr_path, header_lines, sections):
    problems = []
    for field in REQUIRED_HEADER_FIELDS:
        value = header_field_value(header_lines, field)
        if value is None:
            problems.append(f"{adr_path}: missing header bullet `- **{field}**: <value>`")
        elif field == "Date" and not ISO_DATE_PATTERN.match(value):
            problems.append(f"{adr_path}: header `Date` is `{value}`, expected YYYY-MM-DD")

    all_lines = header_lines + [entry for lines in sections.values() for entry in lines]
    problems.extend(
        f"{adr_path}:{number}: unfilled placeholder: {line.strip()}"
        for number, line, is_fenced in sorted(all_lines)
        if not is_fenced and has_placeholder(line)
    )
    for name in REQUIRED_SECTIONS:
        if name in sections and not any(entry[2] or not has_placeholder(entry[1]) for entry in sections[name]):
            suffix = "; ask the user, never invent" if name in ASK_USER_SECTIONS else ""
            problems.append(f"{adr_path}: `{name}` is empty or only placeholders{suffix}")
    return problems


def check_adr(adr_path):
    text = Path(adr_path).read_text(errors="replace")
    header_lines, sections, repeats, first_seen = parse_adr(text)
    problems = _check_adr_sections(adr_path, sections, repeats, first_seen)
    problems.extend(_check_adr_content(adr_path, header_lines, sections))

    if "TL;DR" in sections:
        joined = " ".join(line for _, line, _ in sections["TL;DR"]).strip()
        stripped = ABBREVIATION_PATTERN.sub(lambda m: m.group(1).replace(".", ""), joined)
        sentences = len([part for part in re.split(r"(?<=[.!?])\s+", stripped) if part])
        if sentences > TLDR_SENTENCE_CAP:
            problems.append(f"{adr_path}: TL;DR has {sentences} sentences, cap {TLDR_SENTENCE_CAP}")

    for name, cap in SECTION_CAPS.items():
        if name in sections and len(sections[name]) > cap:
            problems.append(f"{adr_path}: `{name}` has {len(sections[name])} lines, cap {cap}")

    total = len(text.splitlines())
    notes = [f"{total} lines; target 50-80 (past that is eng-arch material)"] if total > 80 else []
    return problems, notes


def command_check(adr_path):
    if not Path(adr_path).is_file():
        print(f"adr-flow: no such file: {adr_path}", file=sys.stderr)
        return 1
    problems, notes = check_adr(adr_path)
    for problem in problems:
        print(f"FAIL {problem}")
    for note in notes:
        print(f"note: {note}")
    if problems:
        return 1
    print(f"check ok: {adr_path}")
    return 0


def git_status_entries(root, relative):
    listing = run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching", "--", relative],
        cwd=root,
    )
    if listing.returncode != 0:
        raise RefusedError(f"git status failed: {listing.stderr.strip()}")
    entries, skip_next = [], False
    for field in listing.stdout.split("\0"):
        if skip_next or not field:
            skip_next = False
            continue
        if len(field) < 4 or field[2] != " ":
            raise RefusedError(f"git status gave an entry this script cannot read: {field!r}")
        status, path = field[:2], field[3:]
        skip_next = "R" in status or "C" in status
        entries.append((status, path))
    return entries


def refuse_hidden_edits(root, relative):
    listing = run(["git", "ls-files", "-v", "-z", "--", relative], cwd=root)
    if listing.returncode != 0:
        raise RefusedError(f"git ls-files failed: {listing.stderr.strip()}")
    hidden = [
        entry[2:] for entry in listing.stdout.split("\0") if len(entry) >= 3 and (entry[0] == "S" or entry[0].islower())
    ]
    if hidden:
        raise RefusedError(
            f"tracked files hidden from git status (skip-worktree or assume-unchanged): {', '.join(hidden[:5])}"
        )


def removable_extra_files(root, task_dir, status_entries):
    """{repo-relative path: name} of the extra files that git can give back: regular, committed and unchanged."""
    changed = {path for _status, path in status_entries}
    removable = {}
    for name in plan_folder_files.extra_files(task_dir):
        extra = task_dir / name
        relative = extra.relative_to(root).as_posix()
        if extra.is_symlink() or not extra.is_file() or relative in changed:
            continue
        if is_committed(root, relative):
            removable[relative] = name
    return removable


def non_plan_entries(root, task_dir, status_entries, *, closing=False):
    relative = task_dir.relative_to(root).as_posix()
    offenders = []
    for path in sorted(task_dir.rglob("*")):
        is_prior = path.name == plan_folder_files.PRIOR_WORK_FILE
        unsafe_prior = closing and is_prior and (path.is_symlink() or not path.is_file())
        is_named = plan_folder_files.is_plan_file(path.name, closing=closing)
        if path.parent != task_dir or path.is_dir() or not is_named or unsafe_prior:
            offenders.append(path.relative_to(root).as_posix())
    for status, path in status_entries:
        if status == "!!" and (relative + "/").startswith(path):
            continue
        inside = path[len(relative) + 1 :] if path.startswith(relative + "/") else path
        if "/" in inside or not plan_folder_files.is_plan_file(inside, closing=closing):
            offenders.append(path)
    return list(dict.fromkeys(offenders))


def last_commit_of(root, path):
    listing = run(["git", "log", "-1", "--format=%H %at", "--", str(path)], cwd=root)
    fields = listing.stdout.split()
    return (fields[0], int(fields[1]) * 10**9) if listing.returncode == 0 and len(fields) == 2 else None


def refuse_task_files_newer_than(task_files, cutoff_ns):
    newer = sorted(path.name for path in task_files if path.is_file() and script_utils.last_change_ns(path) > cutoff_ns)
    if newer:
        raise RefusedError(
            f"task dir files are newer than the draft: {', '.join(newer[:10])}. "
            "Fold them into the draft, or rerun finish with --draft-is-current if the user says the draft holds them"
        )


def refuse_unproven_draft(root, adr_file, task_dir, status_entries, options):
    adr_path = adr_file.resolve()
    tracked = run(["git", "ls-files", "--error-unmatch", "--", str(adr_path)], cwd=root)
    changes = run(["git", "status", "--porcelain", "--", str(adr_path)], cwd=root)
    draft_mtime_ns = adr_path.stat().st_mtime_ns
    if tracked.returncode != 0 or changes.stdout.strip():
        if not options.draft_is_current:
            refuse_task_files_newer_than(list(task_dir.rglob("*")), draft_mtime_ns)
        return

    relative = task_dir.relative_to(root).as_posix()
    # The close writes this copy from the tracker, so deleting it loses nothing.
    ticket_copy = ("??", f"{relative}/{plan_format.TICKET_FILE_NAME}") if options.closing else None
    uncommitted = [path for status, path in status_entries if status != "!!" and (status, path) != ticket_copy]
    if uncommitted:
        raise RefusedError(
            f"task dir has uncommitted changes: {', '.join(uncommitted[:10])}. "
            "Commit or discard them, then run finish again"
        )
    if options.draft_is_current:
        return

    ignored = []
    for status, path in status_entries:
        if status == "!!":
            ignored.extend(task_dir.rglob("*") if (relative + "/").startswith(path) else [root / path])

    draft_commit = last_commit_of(root, adr_path)
    if draft_commit is not None:
        refuse_task_files_newer_than(ignored, min(draft_mtime_ns, draft_commit[1]))
        task_commit = last_commit_of(root, task_dir)
        if task_commit is not None and script_utils.is_ancestor(root, task_commit[0], draft_commit[0]):
            return
    raise RefusedError(
        f"{adr_file} is already committed and unchanged; write the new draft before deleting the task dir. "
        "If the user says the committed draft already holds the decision, rerun finish with --draft-is-current"
    )


def _check_task_dir_path(root, given):
    if problem := task_dir_problem(root, given):
        raise RefusedError(problem)
    for candidate in (given, root / "docs", root / "docs" / "plans"):
        if candidate.is_symlink():
            raise RefusedError(f"{candidate} is a symlink")
    if not given.is_dir():
        raise RefusedError(f"{given} is not a directory")
    if os.path.realpath(given) != str(given) or os.path.realpath(root) != str(root):
        raise RefusedError(f"{given} does not resolve to itself")
    given_root = script_utils.repo_root(given)
    if given_root != root:
        raise RefusedError(
            f"{given} belongs to the git repository at {given_root}, not {root}; git status cannot vouch for it"
        )


def validate_task_dir(root, task_dir_argument, *, closing=False, extra_files=()):
    if not task_dir_argument:
        raise RefusedError("--task-dir is empty; pass the absolute task dir printed by prep, or omit the flag")
    if not os.path.isabs(task_dir_argument):
        raise RefusedError(f"--task-dir `{task_dir_argument}` is relative; pass the absolute task dir printed by prep")
    given = Path(os.path.abspath(task_dir_argument))
    _check_task_dir_path(root, given)

    relative = given.relative_to(root).as_posix()
    refuse_hidden_edits(root, relative)
    status_entries = git_status_entries(root, relative)
    staged_paths = [path for status, path in status_entries if status[0] not in " ?!"]
    if staged_paths:
        raise RefusedError(
            f"STOP: staged entries in the task dir: {', '.join(staged_paths[:10])}. "
            "The user must commit or unstage them, then run finish again. Nothing was unstaged."
        )
    removable = removable_extra_files(root, given, status_entries) if closing else {}
    named = {path for path, name in removable.items() if name in extra_files}
    entries = non_plan_entries(root, given, status_entries, closing=closing)
    offenders = [path for path in entries if path not in named]
    if offenders:
        refusal = f"the task dir holds files that are not plan files: {', '.join(offenders[:10])}"
        unnamed = [removable[path] for path in offenders if path in removable]
        if unnamed:
            flags = " ".join(f"--extra-file {name}" for name in unnamed)
            refusal += f". These are committed and unchanged: name each in the recap first, then pass {flags}"
        raise RefusedError(refusal)
    return given, status_entries


def kept_task_dir(root, argument):
    if not argument or not os.path.isabs(argument) or not os.path.isdir(argument):
        return None
    return Path(os.path.abspath(argument)) if task_dir_problem(root, argument) is None else None


def _finish_keep_task_dir(kept, task_dir_argument, draft_inside_task_dir):
    if draft_inside_task_dir:
        print("FAIL the draft lives inside the task dir; move it to the prep target")
        return 1
    if kept is not None:
        print(f"task dir kept: {kept}")
    elif task_dir_argument is None:
        print("no task dir passed")
    elif task_dir_argument == "":
        print("no task dir kept: --task-dir is empty")
    else:
        print(f"no task dir kept: {task_dir_argument} is not a task dir")
    return 0


def delete_task_dir(root, task_dir):
    """Delete a task dir that validate_task_dir passed, which leaves no extra file in it that was not named."""
    extra_files = plan_folder_files.extra_files(task_dir)
    shutil.rmtree(task_dir)
    print(f"deleted task dir: {task_dir.relative_to(root)}")
    if extra_files:
        print(f"deleted extra files: {', '.join(extra_files)}")


def _finish_delete_task_dir(root, adr_path, options, kept, draft_inside_task_dir):
    if draft_inside_task_dir:
        print("REFUSED delete: the draft lives inside the task dir; move it to the prep target")
        print(f"The draft passed the checks and stays at {adr_path}. Task dir kept.")
        return 2
    adr_file = Path(adr_path)
    try:
        task_dir, status_entries = validate_task_dir(
            root, options.task_dir, closing=options.closing, extra_files=options.extra_files
        )
        adr_parts, task_parts = split_key_slug(adr_file.stem), split_key_slug(task_dir.name)
        if adr_parts and task_parts and adr_parts[0] != task_parts[0]:
            raise RefusedError(f"the draft is for {adr_parts[0]} but the task dir is for {task_parts[0]}")
        refuse_unproven_draft(root, adr_file, task_dir, status_entries, options)
    except RefusedError as refusal:
        outcome = "Task dir kept." if kept is not None else "Nothing was deleted."
        print(f"REFUSED delete: {refusal}")
        print(f"The draft passed the checks and stays at {adr_path}. {outcome}")
        if not options.closing:
            print(
                "To finish without deleting the task dir, rerun finish with --keep-task-dir."
                if kept is not None
                else "Pass the absolute task dir printed by prep, or omit --task-dir."
            )
        return 2
    delete_task_dir(root, task_dir)
    return 0


def finish(adr_path, options):
    adr_file = Path(adr_path)
    if not adr_file.is_file():
        print(f"adr-flow: no such file: {adr_path}", file=sys.stderr)
        return 1
    root = _git_root(adr_file.resolve().parent, "adr-flow: the draft is not inside a git repository")
    if root is None:
        return 1

    problems, notes = check_adr(adr_path)
    for note in notes:
        print(f"note: {note}")
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print("Nothing deleted. Fix the draft, then run finish again.")
        return 1

    kept = kept_task_dir(root, options.task_dir)
    draft_inside = kept is not None and kept in adr_file.resolve().parents
    if options.keep_task_dir:
        rc = _finish_keep_task_dir(kept, options.task_dir, draft_inside)
    elif options.task_dir is not None:
        rc = _finish_delete_task_dir(root, adr_path, options, kept, draft_inside)
    else:
        print("no task dir deleted (none passed)")
        rc = 0
    if rc != 0:
        return rc

    print(
        f"Checked close ADR: {adr_file.resolve()}"
        if options.closing
        else f"Drafted to {adr_path}. Adjust?\n{MODEL_STEPS_FINISH}"
    )
    return 0


def finish_no_adr(task_dir_argument, *, closing=False, extra_files=()):
    root = _git_root()
    if root is None:
        return 1
    try:
        task_dir, _ = validate_task_dir(root, task_dir_argument, closing=closing, extra_files=extra_files)
    except RefusedError as refusal:
        print(f"REFUSED delete: {refusal}\nNothing was deleted.")
        return 2
    delete_task_dir(root, task_dir)
    return 0


def take_extra_files(arguments):
    """(the `--extra-file` names, the other arguments). A flag with no value stays among the others, so the caller's
    usage check refuses it."""
    names, others = [], []
    position = 0
    while position < len(arguments):
        if arguments[position] == "--extra-file" and position + 1 < len(arguments):
            names.append(arguments[position + 1])
            position += 2
            continue
        others.append(arguments[position])
        position += 1
    return tuple(names), others


def _run_finish_cli(rest, *, closing=False):
    extra_files = ()
    if closing:
        extra_files, rest = take_extra_files(rest)
    task_dir_argument = None
    if "--task-dir" in rest:
        position = rest.index("--task-dir")
        if position + 1 >= len(rest):
            print("adr-flow: --task-dir needs a value", file=sys.stderr)
            return 1
        task_dir_argument = rest[position + 1]
        rest = rest[:position] + rest[position + 2 :]
    flags = {"--no-adr", "--draft-is-current", "--keep-task-dir"}
    no_adr, draft_is_current, keep_task_dir = (
        ("--no-adr" in rest),
        ("--draft-is-current" in rest),
        ("--keep-task-dir" in rest),
    )
    rest = [argument for argument in rest if argument not in flags]
    if closing and (keep_task_dir or no_adr):
        print("adr-flow: finish-close requires a draft and cannot keep the task dir", file=sys.stderr)
        return 1
    if no_adr:
        if rest or draft_is_current or keep_task_dir or task_dir_argument is None:
            print("usage: adr_flow.py finish --no-adr --task-dir <absolute-task-dir>", file=sys.stderr)
            return 1
        return finish_no_adr(task_dir_argument)
    if len(rest) != 1:
        print(
            "usage: adr_flow.py finish <adr-path> [--task-dir <absolute-task-dir>] "
            "[--draft-is-current] [--keep-task-dir]",
            file=sys.stderr,
        )
        return 1
    options = FinishOptions(task_dir_argument, draft_is_current, keep_task_dir, closing, extra_files)
    return finish(rest[0], options)


def main(argv):
    if len(argv) < 2 or argv[1] not in ("prep", "prep-close", "check", "finish", "finish-close", "cleanup-close"):
        print(__doc__, file=sys.stderr)
        return 1
    verb, rest = argv[1], argv[2:]
    if verb in ("prep", "prep-close"):
        if len(rest) > 1:
            print("adr-flow: prep takes one optional argument; quote it", file=sys.stderr)
            return 1
        try:
            return prep(rest[0] if rest else "", closing=verb == "prep-close")
        except (RefusedError, plan_format.PlanFormatError) as refusal:
            print(f"adr-flow: {refusal}", file=sys.stderr)
            return 1
    if verb == "check":
        if len(rest) != 1:
            print("usage: adr_flow.py check <adr-path>", file=sys.stderr)
            return 1
        return command_check(rest[0])
    if verb == "cleanup-close":
        extra_files, rest = take_extra_files(rest)
        if len(rest) != 2 or rest[0] != "--task-dir":
            print(
                "usage: adr_flow.py cleanup-close --task-dir <absolute-task-dir> [--extra-file <name>]...",
                file=sys.stderr,
            )
            return 1
        return finish_no_adr(rest[1], closing=True, extra_files=extra_files)
    return _run_finish_cli(rest, closing=verb == "finish-close")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
