"""Rewrite what tree-sitter-bash misreads into bytes of the same length, for `bash_ast_parse`. Only the grammar sees
the rewrite: offsets hold, and every node text is cut from the command itself. Every step takes linear time."""

import re

from bash_ast_walk import has_error

# A test's brackets, or a bare `==` word.
TEST_OR_EQUALS = re.compile(rb"\[\[|\]\]|\(\(|\)\)|(?<=[ \t])==(?=[\s;|&)<>]|\Z)")
# The one heredoc form whose look-alike lines are hidden: `<<E`, `<< 'E'` or `<<"E"`.
PLAIN_HEREDOC = re.compile(rb"""(?<![<\\])<< ?(["']?)(\w+)\1(?=[ \t\n;|&<>()]|\Z)""")
# A heredoc under any other kind of node, such as a substitution or a function body, is read as written.
PLAIN_ANCESTORS = frozenset(
    {
        "program",
        "redirected_statement",
        "list",
        "pipeline",
        "negated_command",
        "subshell",
        "compound_statement",
        "if_statement",
        "elif_clause",
        "else_clause",
        "for_statement",
        "while_statement",
        "do_group",
        "case_statement",
        "case_item",
    }
)
# The `==` step reads the command once for each heredoc, so a command with more is left as it is.
MAX_HEREDOCS = 64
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


def _heredoc_bodies(node, substituted):
    """(heredoc node, closing line offset, inside a substitution) for each closed heredoc under `node`."""
    substituted = substituted or node.kind in SUBSTITUTION_NODES
    if node.kind == "heredoc":
        parts = {child.kind: child for child in node.children}
        marker, body, end = (parts.get(kind) for kind in ("heredoc_start", "heredoc_body", "heredoc_end"))
        if marker and body and end and end.end > end.start:
            yield node, marker, end.start, substituted
    for child in node.children:
        yield from _heredoc_bodies(child, substituted)


def _ends_where_the_shell_does(source, root):
    """False when a heredoc the grammar closed holds its own closing line before that end: the grammar then reads as
    body what the shell runs. Inside a substitution a line that starts with the word and has a `)` closes it too."""
    for node, marker, end, substituted in _heredoc_bodies(root, False):
        delimiter = marker.text.strip("'\"").lstrip("\\").encode("utf-8", errors="replace")
        dash = any(token == "<<-" for token, _start, _end in node.tokens)
        line_end = source.find(b"\n", marker.start)
        for line in source[line_end + 1 : end].split(b"\n")[:-1]:
            exact = line.lstrip(b"\t") if dash else line
            closes = substituted and exact.startswith(delimiter) and (b")" in line or b"`" in line)
            if exact == delimiter or closes:
                return False
    return True


def plain_heredoc_look_alikes(source):
    """(opener match, closing line offset, offsets of the first letter of each body line that begins with the closing
    word) for a command in the plain heredoc form, else None. The text alone says where the body ends."""
    if source.count(b"<<") != 1 or b"\r" in source:
        return None
    opener = PLAIN_HEREDOC.search(source)
    if opener is None:
        return None
    word = opener.group(2)
    closer = re.compile(rb"^" + word + rb"$", re.MULTILINE).search(source, opener.end())
    if closer is None or b"\\\n" in source[opener.end() : closer.start()]:
        return None
    body_start = source.find(b"\n", opener.end()) + 1
    begins_with_word = re.compile(rb"^[ \t]*(" + word + rb")", re.MULTILINE)
    offsets = [match.start(1) for match in begins_with_word.finditer(source, body_start, closer.start())]
    return (opener, closer.start(), offsets) if offsets else None


def _is_plain_in_tree(root, opener, closing_line, offsets):
    """True when `root` holds the heredoc the text shows: under plain nodes, closed on that line, around `offsets`."""
    nodes = [(root, frozenset())]
    heredocs = []
    while nodes:
        node, above = nodes.pop()
        if node.kind == "heredoc":
            heredocs.append((node, above))
        below = above | {node.kind}
        nodes.extend((child, below) for child in node.children)
    if len(heredocs) != 1 or not heredocs[0][1] <= PLAIN_ANCESTORS:
        return False
    parts = {child.kind: child for child in heredocs[0][0].children}
    marker, body, end = (parts.get(kind) for kind in ("heredoc_start", "heredoc_body", "heredoc_end"))
    if not (marker and body and end):
        return False
    same_marker = opener.start() < marker.start < opener.end()
    return same_marker and end.start == closing_line and body.start <= offsets[0]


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
    plain = plain_heredoc_look_alikes(source)
    if plain is None:
        return base, root
    opener, closing_line, offsets = plain
    patched = bytearray(base)
    for offset in offsets:
        patched[offset] = ord("z") if opener.group(2).startswith(b"_") else ord("_")
    patched = bytes(patched)
    tree = parse(patched)
    if not _is_plain_in_tree(tree, opener, closing_line, offsets):
        return base, root
    # A tree with an error where `root` had none stands: the hidden lines showed text the shell cannot read.
    return (base, root) if has_error(root) and has_error(tree) else (patched, tree)
