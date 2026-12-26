#!/usr/bin/env python3
"""Temporary walk notes. From the checkout root: add --note TEXT path:from[-to] ...
Use --hunk for deletions and positions where a standalone comment would change the code.
Remove from anywhere in this worktree. Only the recorded, intact comment blocks may disappear.
"""

import argparse
import hashlib
import io
import json
import re
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import code_run_folder
import file_lock
import script_utils
import source_text

REVIEW_NOTE = re.compile(r"(?://|#|--) NOTE: Review [0-9]+ [-|](?:\s|$)")
# PEP 263: Python reads such a comment on line 1 or 2 as the encoding of the file.
ENCODING_LINE = re.compile(r"^[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+", re.MULTILINE)
RECORD = "review-notes.json"
PREFIX = {"slash": "//", "hash": "#", "hash_triple": "#", "dash": "--"}


@dataclass
class Note:
    number: int
    path: str
    line: int
    end: int
    text: str
    block: str = ""

    def location(self, siblings):
        def shift(line):
            return sum(note.block.count("\n") for note in siblings if note.line <= line)

        offset = shift(self.line)
        return {
            "number": self.number,
            "path": self.path,
            "line": self.line + offset,
            "end": self.end + shift(self.end),
            "shift": offset,
            "lines": self.block.count("\n"),
        }


class Walk(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        assert isinstance(values, list)  # nargs=2
        text, anchor = values
        match = re.fullmatch(r"(.+):([1-9]\d*)(?:-([1-9]\d*))?", anchor)
        if not match or not text.strip() or not text.isprintable() or REVIEW_NOTE.search(text):
            parser.error(f"expected plain text and path:from[-to], got {values!r}")
        name, start, end = match.groups()
        if int(end or start) < int(start):
            parser.error(f"backwards range: {anchor}")
        body = text if option_string == "--note" else ""
        namespace.notes.append(Note(len(namespace.notes) + 1, name, int(start), int(end or start), body))


def source_path(root, name):
    relative = Path(name)
    path = root / relative
    if relative.is_absolute() or relative.as_posix() != name or ".git" in relative.parts or path.resolve() != path:
        raise ValueError(f"expected a non-symlink checkout-relative path: {name}")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError(f"not a single regular file: {path}")
    return path


def render(note, lines):
    if not note.text or note.end > len(lines):
        return ""
    index = note.line - 1
    target = lines[index]
    if target.startswith(("#!", "\ufeff")) or (index and lines[index - 1].rstrip().endswith("\\")):
        return ""
    style = source_text.comment_style_of(note.path)
    if note.path.endswith(".vue"):
        before = "".join(lines[:index])
        if before.rfind("<script") > before.rfind("</script>"):
            style = "slash"
    if not style:
        return ""
    regions = source_text.string_data_regions(lines, style)
    if note.line in regions.numbers or note.line in regions.closing_tails:
        return ""
    indent = target[: len(target) - len(target.lstrip(" \t"))]
    prefix = f"{indent}{PREFIX[style]} NOTE: Review {note.number} "
    rows = textwrap.wrap(note.text, width=max(1, 98 - len(prefix)), break_long_words=False, break_on_hyphens=False)
    if len(rows) > 3:
        raise ValueError(f"{note.path}:{note.line}: shorten note {note.number} to three lines")
    ending = "\r\n" if target.endswith("\r\n") else "\n"
    block = "".join(prefix + ("| " if i else "- ") + row + ending for i, row in enumerate(rows))
    if note.line <= 2 and ENCODING_LINE.search("".join(lines[:2]) + block):
        return ""
    return block


def apply_changes(changes):
    for path, (before, after) in changes.items():
        if path.resolve() != path or path.read_bytes() != before:
            raise ValueError(f"{path} changed during the walk; inspect it and retry remove")
        script_utils.write_text_atomically(path, after)


def insert_blocks(path, raw, group):
    text = raw.decode("utf-8")
    lines = io.StringIO(text).readlines()
    for note in group:
        note.block = render(note, lines)
    inline = sorted((note for note in group if note.block), key=lambda note: note.line)
    if not inline:
        return raw, []
    if REVIEW_NOTE.search(text) or len({note.line for note in inline}) != len(inline):
        raise ValueError(f"{path}: existing review marker or two notes at the same line")
    for note in reversed(inline):
        lines.insert(note.line - 1, note.block)
    return "".join(lines).encode(), [note.block for note in inline]


def add(root, record, notes):
    if record.exists():
        raise ValueError(f"{record} already exists; remove the previous walk first")
    groups = {}
    for note in notes:
        groups.setdefault(note.path, []).append(note)
    changes = {}
    journal = {}
    for name, group in groups.items():
        path = source_path(root, name)
        if not path.exists() or not any(note.text for note in group):
            continue
        raw = path.read_bytes()
        if b"\0" in raw:
            continue
        after, blocks = insert_blocks(path, raw, group)
        if blocks:
            changes[path] = raw, after
            journal[name] = {"before": hashlib.sha256(raw).hexdigest(), "blocks": blocks}
    if journal:
        # Journal first: a fresh session can undo even a partially written walk.
        script_utils.write_json_atomically(record, journal)
        apply_changes(changes)
    return [note.location(groups[note.path]) for note in notes]


def strip_blocks(path, raw, blocks):
    lines = io.StringIO(raw.decode("utf-8")).readlines()
    marked = [line for line in lines if REVIEW_NOTE.search(line)]
    for block in blocks:
        rows = io.StringIO(block).readlines()
        if not rows or not all(REVIEW_NOTE.search(row) for row in rows):
            raise ValueError(f"{path}: invalid recorded note")
        positions = [i for i, line in enumerate(lines) if line == rows[0]]
        if len(positions) != 1 or lines[positions[0] : positions[0] + len(rows)] != rows:
            raise ValueError(
                f"{path}: changed, missing or ambiguous note; inspect and restore before remove\n"
                f"expected:\n{block}found markers:\n{''.join(marked)}"
            )
        del lines[positions[0] : positions[0] + len(rows)]
    if any(REVIEW_NOTE.search(line) for line in lines):
        raise ValueError(f"{path}: unexpected review markers; inspect before remove\n{''.join(marked)}")
    return "".join(lines).encode()


def remove(root, record):
    changes = {}
    result = []
    for name, entry in script_utils.read_json_object(record, strict=True).items():
        path = source_path(root, name)
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() == entry["before"]:
            continue
        clean = strip_blocks(path, raw, entry["blocks"])
        changes[path] = raw, clean
        result.append({"path": name, "edited": hashlib.sha256(clean).hexdigest() != entry["before"]})
    apply_changes(changes)
    record.unlink(missing_ok=True)
    return result


def leftovers(directory):
    """Paths whose uncommitted changes still add a walk line, by place."""
    found = {}
    for place, flags in (("staged", ["--cached"]), ("on disk", [])):
        options = ("-U0", "--no-ext-diff", "--no-textconv", "--no-color", "--no-prefix", "-G", "NOTE: Review [0-9]")
        diff = script_utils.run_git(directory, "diff", *flags, *options, "--")
        if diff.returncode:
            raise ValueError("cannot check for review notes: " + diff.stderr.strip())
        name = ""
        for line in diff.stdout.splitlines():
            if line.startswith("+++ "):
                name = line[4:].rstrip("\t")
            elif line.startswith("+") and REVIEW_NOTE.search(line):
                found.setdefault(place, set()).add(name)
    return found


def leftover_message(found):
    messages = []
    if "staged" in found:
        paths = ", ".join(sorted(found["staged"]))
        messages.append(f"notes are still staged in {paths}: stage the reviewed changes again")
    if "on disk" in found:
        paths = ", ".join(sorted(found["on disk"]))
        messages.append(
            f"notes are in {paths} with no record, perhaps saved by an open editor: "
            "delete those lines and any that carry on the text"
        )
    return "; ".join(messages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    insert = commands.add_parser("add")
    insert.add_argument("--note", "--hunk", nargs=2, action=Walk, dest="notes", default=[], required=True)
    commands.add_parser("remove")
    args = parser.parse_args()
    root = script_utils.repo_root(Path.cwd())
    if root is None:
        parser.error("run inside a git worktree")
    folder = code_run_folder.phase_dir(root, caller="review_notes")
    record = folder / RECORD
    folder.mkdir(parents=True, exist_ok=True)
    with file_lock.hold_exclusive(folder / "review-notes.lock", timeout_seconds=5):
        if args.command == "add":
            return add(root, record, args.notes)
        removed = remove(root, record) if record.exists() else []
    found = leftovers(root)
    if found:
        raise ValueError(f"removed {json.dumps(removed)}, but {leftover_message(found)}")
    return removed


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"review_notes: {error}")
