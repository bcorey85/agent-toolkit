"""Rewrite what tree-sitter-bash misreads into bytes of the same length, for `bash_ast_parse`. Only the grammar sees
the rewrite: offsets hold, and every node text is cut from the command itself. Every step takes linear time."""

import re

from bash_ast_walk import has_error

# A test's brackets, or a bare `==` word.
TEST_OR_EQUALS = re.compile(rb"\[\[|\]\]|\(\(|\)\)|(?<=[ \t])==(?=[\s;|&)<>]|\Z)")
# A carriage return after the word is part of the closing word, so such a heredoc is not matched.
HEREDOC_WORD = re.compile(
    rb"""(?<!<)<<(-?)[ \t]*(?:'([A-Za-z_]\w*)'|"([A-Za-z_]\w*)"|\\?([A-Za-z_]\w*))(?=[ \t\n;|&<>()]|\Z)"""
)
# The heredoc steps read the whole command once for each heredoc, so a command with more is left as it is.
MAX_HEREDOCS = 64
SUBSTITUTION_MARKS = (b"$(", b"<(", b">(", b"`")
SUBSTITUTION_NODES = frozenset({"command_substitution", "process_substitution"})


def equals_blanked(source):
    """`source` with each bare `==` word outside `[[ ]]` and `(( ))` as `__`."""
    patched = bytearray(source)
    in_brackets = in_parentheses = False
    for match in TEST_OR_EQUALS.finditer(source):
        token = match[0]
        if token in (b"[[", b"]]"):
            in_brackets = token == b"[["
        elif token in (b"((", b"))"):
            in_parentheses = token == b"(("
        elif not (in_brackets or in_parentheses):
            patched[match.start() : match.end()] = b"__"
    return bytes(patched)


def heredoc_look_alikes(source):
    """{offset: (delimiter, True when the line may end the heredoc inside a substitution)} for the first letter of
    each line that begins with a heredoc's closing word, after any blanks, and is not the closing line itself.

    Only lines the shell still reads as the body count: the text alone says where the body ends, since the grammar can
    put that end further down."""
    found = {}
    for opener in HEREDOC_WORD.finditer(source):
        dash = opener.group(1)
        delimiter = opener.group(2) or opener.group(3) or opener.group(4)
        head = source[: opener.start()]
        may_be_substituted = any(mark in head for mark in SUBSTITUTION_MARKS)
        lines = re.compile(rb"^[ \t\r]*" + delimiter + rb"[^\n]*", re.MULTILINE)
        for match in lines.finditer(source, opener.end()):
            start, line = match.start(), match[0]
            exact = line.lstrip(b"\t") if dash else line
            if exact == delimiter:
                break
            stripped = line.lstrip(b" \t\r")
            # A trailing backslash joins the next line, which can spell the closing word.
            if not stripped.startswith(delimiter) or line.endswith(b"\\"):
                continue
            # bash ends a heredoc inside `$(...)`, `<(...)` or backticks at a closing word that a `)` follows.
            closes_substitution = b")" in line or b"`" in line
            found[start + len(line) - len(stripped)] = (delimiter, closes_substitution)
            if may_be_substituted and closes_substitution and exact.startswith(delimiter):
                break
    return found


def _heredoc_bodies(node, substituted):
    """(opening word offset, body start, closing line offset, delimiter, inside a substitution) for each closed
    heredoc under `node`."""
    substituted = substituted or node.kind in SUBSTITUTION_NODES
    if node.kind == "heredoc":
        parts = {child.kind: child for child in node.children}
        marker, body, end = (parts.get(kind) for kind in ("heredoc_start", "heredoc_body", "heredoc_end"))
        if marker and body and end and end.end > end.start:
            delimiter = marker.text.strip("'\"").lstrip("\\").encode("utf-8", errors="replace")
            yield marker.start, body.start, end.start, delimiter, substituted
    for child in node.children:
        yield from _heredoc_bodies(child, substituted)


def _ends_where_the_shell_does(source, root):
    """False when a heredoc the grammar closed holds its own closing line before that end: the grammar then reads as
    body what the shell runs. Inside a substitution a line that starts with the word and has a `)` closes it too."""
    for marker, _start, end, delimiter, substituted in _heredoc_bodies(root, False):
        dash = source[max(0, marker - 80) : marker].rstrip(b" \t").endswith(b"<<-")
        line_end = source.find(b"\n", marker)
        for line in source[line_end + 1 : end].split(b"\n")[:-1]:
            exact = line.lstrip(b"\t") if dash else line
            closes = substituted and exact.startswith(delimiter) and (b")" in line or b"`" in line)
            if exact == delimiter or closes:
                return False
    return True


def _in_their_body(root, look_alikes):
    bodies = list(_heredoc_bodies(root, False))
    kept = {}
    for offset, (delimiter, closes_substitution) in look_alikes.items():
        for _marker, start, end, word, substituted in bodies:
            if start <= offset < end and word == delimiter and not (substituted and closes_substitution):
                kept[offset] = (delimiter, closes_substitution)
    return kept


def _with_look_alikes_hidden(source, look_alikes):
    patched = bytearray(source)
    for offset, (delimiter, _closes) in look_alikes.items():
        patched[offset] = ord("z") if delimiter.startswith(b"_") else ord("_")
    return bytes(patched)


def readable_source(source, root, parse):
    """(the bytes the grammar should read, their tree) for command bytes `source` that `parse` read as `root`."""
    # Both shells read a backslash before `\r\n` as an escaped carriage return, so the newline ends the command.
    # The grammar reads the three as a line join.
    base = source.replace(b"\\\r\n", b"__\n")
    if base != source:
        root = parse(base)
    if source.count(b"<<") > MAX_HEREDOCS:
        return base, root
    # The grammar can read what follows a bare `==` as part of that word, or fail on it.
    blanked = equals_blanked(base)
    if blanked != base:
        tree = parse(blanked)
        # `[ a == b ]` reads only as written.
        readable = has_error(root) or not has_error(tree)
        if readable and _ends_where_the_shell_does(source, tree):
            base, root = blanked, tree
    look_alikes = heredoc_look_alikes(source)
    if not look_alikes:
        return base, root
    for _round in range(3):
        patched = _with_look_alikes_hidden(base, look_alikes)
        tree = parse(patched)
        kept = _in_their_body(tree, look_alikes)
        if kept == look_alikes:
            if not _ends_where_the_shell_does(source, tree):
                return base, root
            # A tree with an error where `root` had none stands: the hidden lines showed text the shell cannot read.
            return (base, root) if has_error(root) and has_error(tree) else (patched, tree)
        look_alikes = kept
    return base, root
