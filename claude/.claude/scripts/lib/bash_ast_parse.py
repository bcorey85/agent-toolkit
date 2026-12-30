"""Load tree-sitter-bash (in-process wheel primary, CLI fallback) and turn its tree into `BashNode`s.

`bash_ast_forms` first rewrites what the grammar misreads. The grammar can also read a later line as more words of
the command above it: `parse_bash` puts a `;` where such a newline is and parses again. Node offsets and texts stay
those of the original command."""

import functools
import os
import subprocess
import tempfile
import typing
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import tree_sitter_xml
from bash_ast_forms import ends_where_the_shell_does, misreads_words, readable_source
from bash_ast_walk import has_error
from bash_ast_words import SUBSTITUTION_KINDS

BASH_GRAMMAR_NAMES = ("bash.so", "bash.dylib", "bash.dll")
KEYWORD_ONLY_KINDS = ("declaration_command", "unset_command", "string")
# The nodes whose words all stand on one shell line.
ONE_LINE_KINDS = frozenset(
    {
        "command",
        "command_name",
        "concatenation",
        "declaration_command",
        "redirect",
        "redirected_statement",
        "unset_command",
        "variable_assignment",
        "variable_assignments",
        "word",
    }
)
# The nodes where a newline between words is ordinary text, until a substitution opens a command again.
MULTILINE_KINDS = frozenset({"arithmetic_expansion", "array", "expansion", "test_command"})
BLANK_BYTES = (b" ", b"\t", b"\r", b"\n")
_PY_PARSER = None
_PY_PARSER_CHECKED = False
_REWRITE = True
_SPLIT_LINES = True
_SPLIT_A_LINE = False


class BashNode(typing.NamedTuple):
    kind: str
    start: int
    end: int
    text: str
    field: str
    children: tuple
    tokens: tuple = ()


def _python_parser():
    global _PY_PARSER, _PY_PARSER_CHECKED
    if _PY_PARSER_CHECKED:
        return _PY_PARSER
    _PY_PARSER_CHECKED = True
    try:
        import tree_sitter
        import tree_sitter_bash

        _PY_PARSER = tree_sitter.Parser(tree_sitter.Language(tree_sitter_bash.language()))
    except (ImportError, OSError):
        _PY_PARSER = None
    return _PY_PARSER


def bash_grammar_path():
    """Return Path to the compiled bash tree-sitter grammar, or None if missing."""
    dirs = []
    override = os.environ.get(tree_sitter_xml.PARSER_DIR_ENV)
    if override:
        dirs.append(Path(override))
    try:
        import pwd

        dirs.append(Path(pwd.getpwuid(os.getuid()).pw_dir) / ".local" / "share" / "tree-sitter" / "lib")
    except (ImportError, KeyError):
        pass
    dirs.append(Path("/usr/lib/tree_sitter"))
    for base in dirs:
        for name in BASH_GRAMMAR_NAMES:
            candidate = base / name
            if candidate.is_file():
                return candidate
    return None


def _normalize_kind(kind):
    if kind == "heredoc_redirect":
        return "heredoc"
    return "redirect" if kind in ("file_redirect", "herestring_redirect") else kind


def _ts_to_node(ts_node, source_bytes, field=""):
    children = tuple(
        _ts_to_node(c, source_bytes, ts_node.field_name_for_child(i) or "")
        for i, c in enumerate(ts_node.children)
        if c.is_named
    )
    tokens = tuple((c.type, c.start_byte, c.end_byte) for c in ts_node.children if not c.is_named)
    text = source_bytes[ts_node.start_byte : ts_node.end_byte].decode("utf-8", errors="replace")
    return BashNode(
        _normalize_kind(ts_node.type),
        ts_node.start_byte,
        ts_node.end_byte,
        text,
        field,
        children,
        tokens,
    )


def _line_offsets(source_bytes):
    offsets, pos = [0], 0
    for line in source_bytes.splitlines(keepends=True):
        pos += len(line)
        offsets.append(pos)
    return offsets


def _xml_tokens(elem, children, start, end, source_bytes):
    """The anonymous tokens of an element, found in order in the source gaps between its named children."""
    if not children:
        if _normalize_kind(elem.tag) not in KEYWORD_ONLY_KINDS:
            return ()
        segments = [(elem.text, start, end)]
    else:
        segments = [(elem.text, start, children[0].start)]
    for index, child_elem in enumerate(elem):
        window_end = children[index + 1].start if index + 1 < len(children) else end
        segments.append((child_elem.tail, children[index].end, window_end))
    tokens = []
    cursor = 0
    for text, low, high in segments:
        cursor = max(cursor, low)
        for word in (text or "").split():
            encoded = word.encode("utf-8")
            found = source_bytes.find(encoded, cursor, high)
            if found < 0:
                continue
            tokens.append((word, found, found + len(encoded)))
            cursor = found + len(encoded)
    return tuple(tokens)


def _xml_to_node(elem, source_bytes, offsets):
    srow, scol = int(elem.get("srow", 0)), int(elem.get("scol", 0))
    erow, ecol = int(elem.get("erow", 0)), int(elem.get("ecol", 0))
    start = offsets[srow] + scol if 0 <= srow < len(offsets) else (0 if srow < 0 else offsets[-1])
    end = offsets[erow] + ecol if 0 <= erow < len(offsets) else (0 if erow < 0 else offsets[-1])
    text = source_bytes[start:end].decode("utf-8", errors="replace")
    children = tuple(_xml_to_node(c, source_bytes, offsets) for c in elem)
    tokens = _xml_tokens(elem, children, start, end, source_bytes)
    return BashNode(_normalize_kind(elem.tag), start, end, text, elem.get("field") or "", children, tokens)


def _with_error_marker(root):
    if has_error(root):
        return root
    marker = BashNode("ERROR", root.end, root.end, "", "", ())
    return root._replace(children=(*root.children, marker))


def _parse_via_cli(source_bytes, text_bytes):
    cli, grammar = tree_sitter_xml.tree_sitter_command(), bash_grammar_path()
    if not cli or not grammar:
        return None
    with tempfile.TemporaryDirectory() as work_dir:
        script_file = Path(work_dir) / "cmd.sh"
        script_file.write_bytes(source_bytes)
        try:
            proc = subprocess.run(
                [cli, "parse", "--lib-path", str(grammar), "--lang-name", "bash", "--xml", str(script_file)],
                capture_output=True,
                text=True,
                timeout=tree_sitter_xml.TREE_SITTER_TIMEOUT_SECONDS,
                stdin=subprocess.DEVNULL,
            )
        except (subprocess.TimeoutExpired, OSError):
            return None
    xml_start = proc.stdout.find("<?xml")
    if xml_start < 0:
        return None
    xml_end = proc.stdout.find(tree_sitter_xml.SOURCES_END_TAG, xml_start)
    if xml_end < 0:
        return None
    xml_end += len(tree_sitter_xml.SOURCES_END_TAG)
    trailer = proc.stdout[xml_end:]
    try:
        source_elem = ElementTree.fromstring(proc.stdout[xml_start:xml_end]).find("source")
    except ElementTree.ParseError:
        return None
    if source_elem is None or len(source_elem) == 0:
        return None
    root = _xml_to_node(source_elem[0], text_bytes, _line_offsets(source_bytes))
    if "(ERROR" in trailer or "(MISSING" in trailer:
        return _with_error_marker(root)
    return root


def encode_source(command):
    """The bytes tree-sitter reads for `command`: UTF-8 with a final newline. Every BashNode offset indexes them."""
    return (command if command.endswith("\n") else command + "\n").encode("utf-8", errors="replace")


def _parse_source(source_bytes, text_bytes):
    """The tree of `source_bytes`, each node's text cut from `text_bytes`, a same-length copy of the command."""
    py_parser = _python_parser()
    if py_parser is not None:
        tree = py_parser.parse(source_bytes)
        if tree is not None and tree.root_node is not None:
            root = _ts_to_node(tree.root_node, text_bytes)
            return _with_error_marker(root) if tree.root_node.has_error else root
    return _parse_via_cli(source_bytes, text_bytes)


def _is_continuation(source_bytes, newline):
    before = source_bytes[:newline].removesuffix(b"\r")
    return (len(before) - len(before.rstrip(b"\\"))) % 2 == 1


def _separator_position(source_bytes, low, high, comment_starts):
    """Where to put a `;` for the first newline in `source_bytes[low:high]` that ends a shell line, else None. A
    comment that runs to that newline would swallow the `;`, so the blank before the comment takes it.
    `comment_starts` maps the end of each comment to its start."""
    newline = source_bytes.find(b"\n", low, high)
    while newline >= 0:
        for end in (newline, newline - 1):
            if end in comment_starts:
                return comment_starts[end] - 1
        if not _is_continuation(source_bytes, newline):
            # The grammar drops the text after a `\r;`, so a `;` takes the place of a `\r` before the newline.
            return newline - 1 if source_bytes[newline - 1 : newline] == b"\r" else newline
        newline = source_bytes.find(b"\n", newline + 1, high)
    return None


def _comment_starts(node):
    if node.kind == "comment":
        yield node.end, node.start
    for child in node.children:
        yield from _comment_starts(child)


def _positions_under(node, source_bytes, comment_starts, multiline):
    if node.kind in MULTILINE_KINDS:
        multiline = True
    elif node.kind in SUBSTITUTION_KINDS:
        multiline = False
    if node.kind in ONE_LINE_KINDS and not multiline:
        words = [child for child in node.children if child.kind != "comment"]
        lows = [node.start, *(word.end for word in words)]
        highs = [*(word.start for word in words), node.end]
        for low, high in zip(lows, highs, strict=True):
            position = _separator_position(source_bytes, low, high, comment_starts)
            if position is not None:
                yield position
    for child in node.children:
        yield from _positions_under(child, source_bytes, comment_starts, multiline)


def merged_line_positions(root, source_bytes):
    """The bytes to turn into `;` so that no command under `root` holds words from two shell lines."""
    comment_starts = dict(_comment_starts(root))
    return _positions_under(root, source_bytes, comment_starts, False)


def _with_lines_split(root, source_bytes, grammar_bytes):
    """`root` parsed again with a `;` at each merged newline, until none is left. A tree that still merges lines after
    that carries an error marker, so the command reads as unreadable."""
    patched = bytearray(grammar_bytes)
    while root is not None and not has_error(root):
        positions = set(merged_line_positions(root, source_bytes))
        if not positions:
            break
        stuck = any(patched[at : at + 1] not in BLANK_BYTES for at in positions)
        if stuck:
            return _with_error_marker(root)
        for at in positions:
            patched[at] = ord(";")
        root = _parse_source(bytes(patched), source_bytes)
    return root


@functools.lru_cache(maxsize=256)
def parse_bash(command):
    """Parse `command` into a root `BashNode` (`program`), or None if tree-sitter-bash is unavailable."""
    global _SPLIT_A_LINE
    source_bytes = encode_source(command)
    root = _parse_source(source_bytes, source_bytes)
    grammar_bytes = source_bytes
    if _REWRITE and root is not None:
        grammar_bytes, root = readable_source(source_bytes, root, lambda patched: _parse_source(patched, source_bytes))
    if root is not None and (misreads_words(root) or not ends_where_the_shell_does(source_bytes, root)):
        root = _with_error_marker(root)
    if not _SPLIT_LINES:
        return root
    split = _with_lines_split(root, source_bytes, grammar_bytes)
    _SPLIT_A_LINE = _SPLIT_A_LINE or split is not root
    return split


def set_rewriting(rewrite):
    """Turn the rewrites of `bash_ast_forms` on or off for the trees parsed from here on."""
    global _REWRITE
    _REWRITE = rewrite
    parse_bash.cache_clear()


def set_line_splitting(split):
    """Turn the split of merged lines on or off for the trees parsed from here on."""
    global _SPLIT_LINES
    _SPLIT_LINES = split
    parse_bash.cache_clear()


def lines_were_split():
    """True once this process has split a merged line of any command it parsed."""
    return _SPLIT_A_LINE
