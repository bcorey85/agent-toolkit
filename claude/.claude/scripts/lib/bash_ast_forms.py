"""Rewrite what tree-sitter-bash misreads into bytes of the same length, for `bash_ast_parse`. Only the grammar sees
the rewrite: offsets hold, and every node text is cut from the command itself. Every step takes linear time."""

import re
from typing import NamedTuple

from bash_ast_walk import has_error

# A test's brackets, or a bare `==` word.
TEST_OR_EQUALS = re.compile(rb"\[\[|\]\]|\(\(|\)\)|(?<=[ \t])==(?=[\s;|&)<>]|\Z)")
# The one heredoc form whose look-alike lines are hidden: `<<E`, `<<-E`, `<<\E`, `<< 'E'` or `<<"E"`.
PLAIN_HEREDOC = re.compile(
    rb"""(?<![<\\])<<(?P<dash>-?)[ \t]*(?:(?P<quote>["'])(?P<quoted>[\w-]+)(?P=quote)|"""
    rb"""(?P<slash>\\?)(?P<bare>\w[\w-]*))"""
    rb"""(?=[ \t\n;|&<>()]|\Z)"""
)
# `[ a \< b ]`, where the grammar knows no escaped operator.
ESCAPED_COMPARISON = re.compile(rb"(?<=[ \t])\\[<>](?=[ \t])")
# `cat > f <<< x`: the grammar takes no here-string right behind a file redirect, but it takes a `<` there. Behind a
# `<` it reads each later word as one more file, so the text must be plain and end the command.
HERE_STRING_AFTER_FILE = re.compile(
    rb"""(>[ \t]*[^\s;|&<>()]+[ \t]+)<<<(?=[ \t]*(?:'[^'\n]*'|"[^"\\$`\n]*"|[\w@%+=:,./-]+)[ \t]*(?:[;&|\n]|\Z))"""
)
# The rest of the line behind the word of a quoted heredoc and a `;`. The grammar takes no `;` there, but it takes `&&`.
LINE_AFTER_QUOTED_HEREDOC = re.compile(rb"""(?<![<\\])<<-?[ \t]*(["'])[\w-]+\1[ \t]*;[ \t][^\n]*""")
SEMICOLON_BEFORE_COMMAND = re.compile(rb"(?<!;);[ \t](?=[ \t]*[^\s;&|)#])")
# A heredoc under any other kind of node is read as written. `ends_where_the_shell_does` still checks one in a
# substitution, where a line such as `E)` closes it too.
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
        "function_definition",
        "command_substitution",
        "variable_assignment",
        "command",
        "string",
    }
)
# The `==` step reads the command once for each heredoc, so a command with more is left as it is.
MAX_HEREDOCS = 64
SUBSTITUTION_NODES = frozenset({"command_substitution", "process_substitution"})


# What ends a heredoc's opening word outside its quoted parts.
OPENER_END = re.compile(r"[\s;|&<>()]")
# A heredoc's opening word: bare, or all of it in one pair of quotes or behind one backslash.
WHOLE_WORD = re.compile(r"""(["']?|\\)([^"'\\]*)\1?""")
# A newline the shell drops with the backslash before it.
JOINED_LINES = re.compile(rb"(?<!\\)((?:\\\\)*)\\\n")
QUOTED_PART = re.compile(r"\\.|'[^']*'|\"[^\"]*\"", re.DOTALL)


def misreads_words(root):
    """True when the tree reads words as the shell never does: a pattern (`regex`) as an argument of a plain command
    that runs on past a blank or an operator, a heredoc's closing word with an operator in it (`<<E; ls`) or quoted in
    part (`<<E''`), a heredoc with no end or with CR line ends, or a command lost behind a heredoc."""
    has_carriage_return = "\r" in root.text
    nodes = [root]
    while nodes:
        node = nodes.pop()
        if node.kind == "command" and any(
            child.kind == "regex" and OPENER_END.search(child.text) for child in node.children
        ):
            return True
        if node.kind == "heredoc" and (has_carriage_return or _is_never_closed(node)):
            return True
        if _loses_a_command(node):
            return True
        if node.kind == "heredoc_start" and (
            WHOLE_WORD.fullmatch(node.text) is None or OPENER_END.search(QUOTED_PART.sub("", node.text))
        ):
            return True
        nodes.extend(node.children)
    return False


def _is_never_closed(node):
    """True for a heredoc the grammar runs to the end of the command: it missed the closing line, or there is none."""
    return not any(child.kind == "heredoc_end" and child.end > child.start for child in node.children)


def _loses_a_command(node):
    """True for `2>&1 <<E bash`: with no command before the heredoc, the grammar keeps the command's words as loose
    arguments of the heredoc."""
    if node.kind != "redirected_statement":
        return False
    body = next((child for child in node.children if child.field == "body"), None)
    if body is not None and body.kind != "redirected_statement":
        return False
    return any(
        part.field == "argument" for child in node.children if child.kind == "heredoc" for part in child.children
    )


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


def refused_forms_replaced(source):
    """`source` with three forms the grammar fails on in a form of the same meaning that it takes. Each is one word or
    operator for another, so one that stands in quotes changes no structure."""
    patched = ESCAPED_COMPARISON.sub(b"!=", source)
    patched = HERE_STRING_AFTER_FILE.sub(rb"\1<  ", patched)
    return LINE_AFTER_QUOTED_HEREDOC.sub(lambda line: SEMICOLON_BEFORE_COMMAND.sub(b"&&", line[0]), patched)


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


def ends_where_the_shell_does(source, root):
    """False when a heredoc the grammar closed holds its own closing line before that end, or ends on a line that is
    not the closing word alone (` E`): one of the two then reads as body what the other runs. Without quotes round the
    word, a backslash-newline joins two lines first. A word quoted in part (`<<z''`) or run on by a backslash is not
    followed. Inside a substitution a line that starts with the word and has a
    `)` closes it too."""
    for node, marker, end, substituted in _heredoc_bodies(root, False):
        word = WHOLE_WORD.fullmatch(marker.text)
        after_word = source[marker.start + len(marker.text.encode("utf-8", errors="replace")) :]
        if word is None or after_word.startswith(b"\\\n"):
            return False
        delimiter = word[2].encode("utf-8", errors="replace")
        dash = any(token == "<<-" for token, _start, _end in node.tokens)
        body_start = source.find(b"\n", marker.start) + 1
        body_end = source.find(b"\n", end)
        body = source[body_start:] if body_end < 0 else source[body_start:body_end]
        if not re.search(r"[\"'\\]", marker.text):
            body = JOINED_LINES.sub(rb"\1", body)
        *lines, last_line = [line.lstrip(b"\t") if dash else line for line in body.split(b"\n")]
        closes_in_place = substituted and (b")" in last_line or b"`" in last_line)
        if last_line != delimiter and not closes_in_place:
            return False
        for line in lines:
            closes = substituted and line.startswith(delimiter) and (b")" in line or b"`" in line)
            if line == delimiter or closes:
                return False
    return True


class PlainHeredoc(NamedTuple):
    """A heredoc in the plain form, as the text alone shows it. `look_alikes` holds the offset of the first letter of
    each body line that begins with the closing word, `closing_word` that of the line that closes it."""

    opener: re.Match
    word: bytes
    closing_word: int
    look_alikes: list


def _plain_heredoc_from(source, start):
    """The PlainHeredoc whose `<<` is the first one after `start`, or None when that one has another form."""
    opener = PLAIN_HEREDOC.search(source, start)
    if opener is None or opener.start() != source.find(b"<<", start):
        return None
    word = opener["quoted"] or opener["bare"]
    is_quoted = bool(opener["quoted"] or opener["slash"])
    tabs = rb"\t*" if opener["dash"] else b""
    closer = re.compile(rb"^" + tabs + re.escape(word) + rb"$", re.MULTILINE).search(source, opener.end())
    if closer is None:
        return None
    body_start = source.find(b"\n", opener.end()) + 1
    if b"<<" in source[opener.end() : body_start] or source[:body_start].endswith(b"\\\n"):
        return None
    if not is_quoted and b"\\\n" in source[body_start : closer.start()]:
        return None
    begins_with_word = re.compile(rb"^[ \t]*(" + re.escape(word) + rb")", re.MULTILINE)
    look_alikes = [match.start(1) for match in begins_with_word.finditer(source, body_start, closer.start())]
    return PlainHeredoc(opener, word, closer.end() - len(word), look_alikes)


def plain_heredocs(source):
    """Each heredoc of a command whose every `<<` opens one in the plain form, one after the other, else []. The text
    alone says where a body ends."""
    heredocs = []
    position = 0
    while source.find(b"<<", position) >= 0:
        heredoc = _plain_heredoc_from(source, position)
        if heredoc is None:
            return []
        heredocs.append(heredoc)
        position = heredoc.closing_word
    return heredocs


def _heredoc_nodes(root):
    """(heredoc node, the kinds of the nodes above it) for each heredoc under `root`, in the order of the text."""
    nodes = [(root, frozenset())]
    heredocs = []
    while nodes:
        node, above = nodes.pop()
        if node.kind == "heredoc":
            heredocs.append((node, above))
        below = above | {node.kind}
        nodes.extend((child, below) for child in node.children)
    return sorted(heredocs, key=lambda entry: entry[0].start)


def _is_that_heredoc(node, heredoc):
    """True when the tree's heredoc `node` is the one the text shows: same opener, closed on that line, around every
    look-alike."""
    parts = {child.kind: child for child in node.children}
    marker, body, end = (parts.get(kind) for kind in ("heredoc_start", "heredoc_body", "heredoc_end"))
    if not (marker and end):
        return False
    same_marker = heredoc.opener.start() < marker.start < heredoc.opener.end()
    if not same_marker or end.start != heredoc.closing_word:
        return False
    if not heredoc.look_alikes:
        return True
    return body is not None and body.start <= heredoc.look_alikes[0]


def _are_plain_in_tree(root, heredocs):
    """True when `root` holds the heredocs the text shows and no other, each under plain nodes."""
    nodes = _heredoc_nodes(root)
    if len(nodes) != len(heredocs) or not all(above <= PLAIN_ANCESTORS for _node, above in nodes):
        return False
    return all(_is_that_heredoc(node, heredoc) for (node, _above), heredoc in zip(nodes, heredocs, strict=True))


def readable_source(source, root, parse):
    """(the bytes the grammar should read, their tree) for command bytes `source` that `parse` read as `root`."""
    if b"\r" in source or source.count(b"<<") > MAX_HEREDOCS:
        return source, root
    base = source
    # The grammar can read what follows a bare `==` as part of that word, or fail on it.
    blanked = equals_blanked(base)
    if blanked != base:
        tree = parse(blanked)
        # `[ a == b ]` reads only as written.
        readable = has_error(root) or not has_error(tree)
        if readable and ends_where_the_shell_does(source, tree):
            base, root = blanked, tree
    if has_error(root):
        replaced = refused_forms_replaced(base)
        tree = parse(replaced) if replaced != base else root
        if not has_error(tree):
            base, root = replaced, tree
    heredocs = plain_heredocs(source)
    if not any(heredoc.look_alikes for heredoc in heredocs):
        return base, root
    patched = bytearray(base)
    for heredoc in heredocs:
        hidden = ord("z") if heredoc.word.startswith(b"_") else ord("_")
        for offset in heredoc.look_alikes:
            patched[offset] = hidden
    patched = bytes(patched)
    tree = parse(patched)
    if not _are_plain_in_tree(tree, heredocs):
        return base, root
    # A tree with an error where `root` had none stands: the hidden lines showed text the shell cannot read.
    return (base, root) if has_error(root) and has_error(tree) else (patched, tree)
