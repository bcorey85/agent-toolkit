"""Rewrite what tree-sitter-bash cannot read into bytes of the same length that it can, for `bash_ast_parse`. Only the
grammar sees the rewrite: offsets hold, and every node text is cut from the command itself.

A zsh form is rewritten only when the command does not parse as it stands, and only when no part of it evaluates or
runs text. A heredoc line that begins with the closing word but does not end the heredoc is rewritten whenever the
new tree puts it in that heredoc's body."""

import re

from bash_ast_walk import has_error

# zsh expansion flags that only split, join, sort, change case or quote. `e`, `P`, `%`, `#`, `A`, `p` and the padding
# flags evaluate the value or their arguments.
FLAG = (
    rb"(?:[fF0@zkvoOinuLUCqQtaMwWcDV]|[sj](?P<delim>[:./|,])"
    rb"(?:(?!(?P=delim))[A-Za-z0-9 _,;:./|\t-]|\\[nt0])*(?P=delim))"
)
ZSH_FLAGS = re.compile(rb"(?<!\\)\$\{(\((?:" + FLAG + rb")+\))(?=[A-Za-z_]\w*\})")
ZSH_SPLIT = re.compile(rb"(?<![\\$])\$([=^])(?=[A-Za-z_])")
ZSH_SPLIT_BRACED = re.compile(rb"(?<![\\$])\$\{([=^])(?=[A-Za-z_]\w*\})")
# Null-glob and folders. Other qualifiers stay unread, `e` and `+` among them, which run code.
GLOB_QUALIFIER = rb"[N/]+"
# Not as a redirect target, which zsh writes to every match, nor before a word that could close a compound command.
ZSH_GLOB = re.compile(
    rb"(?<![\w./*?<>-])(?<![<>&|] )[\w./-]*\*[\w./*?-]*(\(" + GLOB_QUALIFIER + rb"\))(?=[\s;|&)<>]|\Z)"
    rb"(?![ \t]+(?:done|fi|esac|then|else|elif|\})(?![\w-]))"
)
# A `$` before `)` is an ordinary character, as in `$(ls | rg py$)`.
LAST_DOLLAR = re.compile(rb"(?<![\\$])(\$)(?=\))")
BARE_EQUALS = re.compile(rb"(?<=[ \t])(==)(?=[\s;|&)<>]|\Z)")
# A carriage return after the word is part of the closing word, so such a heredoc is not matched.
HEREDOC_WORD = re.compile(
    rb"""(?<!<)<<(-?)[ \t]*(?:'([A-Za-z_]\w*)'|"([A-Za-z_]\w*)"|\\?([A-Za-z_]\w*))(?=[ \t\n;|&<>()]|\Z)"""
)
DASH_OPENER = re.compile(rb"<<-[ \t]*\Z")
SUBSTITUTION_MARKS = (b"$(", b"<(", b">(", b"`")
SUBSTITUTION_NODES = frozenset({"command_substitution", "process_substitution"})


def _blank(source, match):
    """Turn the first group of `match` into `_`."""
    start, end = match.span(1)
    source[start:end] = b"_" * (end - start)


def _inside_test(source, offset):
    head = source[:offset]
    return head.rfind(b"[[") > head.rfind(b"]]") or head.rfind(b"((") > head.rfind(b"))")


def _in_array_on_open_line(source, offset):
    """True for a glob in a command with an array assignment whose line leaves a heredoc, quote or line join open:
    bash rejects the array, drops that line alone and runs what follows as commands."""
    if b"=(" not in source:
        return False
    start = source.rfind(b"\n", 0, offset) + 1
    end = source.find(b"\n", offset)
    line = source[start : end if end >= 0 else len(source)]
    unpaired = any(line.count(quote) % 2 for quote in (b"'", b'"', b"`"))
    return unpaired or line.rstrip(b"\r").endswith(b"\\") or HEREDOC_WORD.search(line) is not None


def equals_blanked(source):
    """`source` with each bare `==` word outside a test as `__`."""
    patched = bytearray(source)
    for match in BARE_EQUALS.finditer(source):
        if not _inside_test(source, match.start()):
            _blank(patched, match)
    return bytes(patched)


def zsh_rewritten(source):
    patched = bytearray(equals_blanked(source))
    for pattern in (ZSH_FLAGS, ZSH_SPLIT, ZSH_SPLIT_BRACED, ZSH_GLOB, LAST_DOLLAR):
        for match in pattern.finditer(source):
            if pattern is ZSH_GLOB and _in_array_on_open_line(source, match.start()):
                continue
            _blank(patched, match)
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
        offset = 0
        for line in source.split(b"\n"):
            start, offset = offset, offset + len(line) + 1
            if start < opener.end():
                continue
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
        dash = DASH_OPENER.search(source[:marker])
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
    """(the bytes the grammar should read, their tree) for command bytes `source` that `parse` read as `root`: the
    rewrite when it parses, else `source` and `root` unchanged."""
    rewritten = zsh_rewritten(source) if has_error(root) else source
    look_alikes = heredoc_look_alikes(source)
    if rewritten == source and not look_alikes:
        return source, root
    for _round in range(3):
        patched = _with_look_alikes_hidden(rewritten, look_alikes)
        tree = parse(patched)
        kept = _in_their_body(tree, look_alikes)
        if kept == look_alikes:
            if not _ends_where_the_shell_does(source, tree):
                return source, root
            # A tree with an error where `root` had none stands: the hidden lines showed text the shell cannot read.
            return (source, root) if has_error(root) and has_error(tree) else (patched, tree)
        look_alikes = kept
    return source, root
