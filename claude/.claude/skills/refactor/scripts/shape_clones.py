"""Shape clones for `refactor_flow.py helpers`: compare function bodies with names, attribute names and literals
stripped, which jscpd's token runs miss.

A changed function is held against every function in the repo. The same normalized body is a renamed copy; a body a few
tokens away (`<` against `<=`, one extra guard) is a near match.

Python bodies are read with `ast`. TypeScript and TSX bodies are read from the `tree-sitter parse --xml` output of
the grammar nvim installed; a missing CLI or grammar is a note, not a stop.
"""

import ast
import sys
import warnings
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import changed_lines
import script_utils
import sequence_similarity
import shape_rust_sql
import source_paths
import tree_sitter_xml
from shape_contract import ATTRIBUTE_TOKEN, ID_TOKEN, LIST_END_TOKEN, LITERAL_TOKEN, FunctionShape

MIN_BODY_TOKENS = 16
# A near match is within one token edit per this many tokens, and at least one edit.
TOKENS_PER_EDIT = 20
MAX_CALCULATION_EDITS = 4
MAX_CATALOG_FUNCTIONS = 12
MAX_NEIGHBOURS = 3
NGRAM_SIZE = 2
# (suffix, grammar file, tree-sitter language name)
TYPESCRIPT_GRAMMARS = ((".tsx", "tsx", "tsx"), (".ts", "typescript", "typescript"))
# One tree-sitter run per this many files: the XML of a whole large tree passes the 6G script memory cap.
TREE_SITTER_BATCH_FILES = 200

TS_PLACEHOLDERS = {
    "identifier": ID_TOKEN,
    "shorthand_property_identifier": ID_TOKEN,
    "shorthand_property_identifier_pattern": ID_TOKEN,
    "statement_identifier": ID_TOKEN,
    "property_identifier": ATTRIBUTE_TOKEN,
    "private_property_identifier": ATTRIBUTE_TOKEN,
    "type_identifier": ID_TOKEN,
    "jsx_text": LITERAL_TOKEN,
    "string": LITERAL_TOKEN,
    "number": LITERAL_TOKEN,
    "template_string": LITERAL_TOKEN,
    "regex": LITERAL_TOKEN,
    "true": LITERAL_TOKEN,
    "false": LITERAL_TOKEN,
    "null": LITERAL_TOKEN,
    "undefined": LITERAL_TOKEN,
}
TS_DROPPED_TAGS = {"comment", "type_annotation", "type_arguments", "type_parameters"}
TS_FUNCTION_TAGS = {
    "function_declaration",
    "generator_function_declaration",
    "method_definition",
    "arrow_function",
    "function_expression",
    "generator_function",
}
PY_DROPPED_FIELDS = {"annotation", "returns", "type_comment"}


class ShapePair(NamedTuple):
    changed: FunctionShape
    other: FunctionShape
    distance: int  # 0 is a renamed copy


class FunctionsRead(NamedTuple):
    shapes: list  # FunctionShape
    notes: list  # strings: what was not read


# ------------------------------------------------------------------ Python


def _ast_children(value):
    if isinstance(value, ast.AST):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, ast.AST)]
    return []


def _walk_python(node, tokens):
    if isinstance(node, ast.expr_context):
        return
    tokens.append(type(node).__name__)
    for field, value in ast.iter_fields(node):
        if field in PY_DROPPED_FIELDS:
            continue
        children = _ast_children(value)
        for child in children:
            _walk_python(child, tokens)
        # The end marker keeps a statement moved out of a block, or an argument moved out of a nested call,
        # from reading as the same token run.
        if isinstance(value, list) and children:
            tokens.append(LIST_END_TOKEN)


def python_body_tokens(function_node):
    """Node class names of the arguments and body: a name, an attribute name and a constant each reduce to their
    node class, an operator keeps its own class. The docstring and every annotation are left out."""
    tokens = []
    _walk_python(function_node.args, tokens)
    body = function_node.body
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    for statement in body:
        _walk_python(statement, tokens)
    return tuple(tokens)


def python_functions(path, source_bytes):
    """The FunctionShape of every def in the file; raises SyntaxError or ValueError on a file that does not parse."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source_bytes)
    shapes = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body_tokens = python_body_tokens(node)
        shapes.append(FunctionShape(path, node.name, node.lineno, node.end_lineno, body_tokens))
    return shapes


# -------------------------------------------------------------- TypeScript


def _emit_ts(element, tokens):
    tag = element.tag
    if tag in TS_DROPPED_TAGS:
        return
    placeholder = TS_PLACEHOLDERS.get(tag)
    if placeholder:
        tokens.append(placeholder)
        return
    if len(element) == 0:
        words = (element.text or "").split()
        tokens.extend(words or [tag])
        return
    tokens.extend((element.text or "").split())
    for child in element:
        _emit_ts(child, tokens)
        tokens.extend((child.tail or "").split())


def ts_body_tokens(function_element):
    """Keyword, operator and punctuation tokens of the function with identifiers, property names and literals
    replaced by placeholders. The function's own name, comments and type annotations are left out."""
    tokens = list((function_element.text or "").split())
    for child in function_element:
        if child.get("field") != "name":
            _emit_ts(child, tokens)
        tokens.extend((child.tail or "").split())
    return tuple(tokens)


def ts_function_name(element, parent):
    """The declared name: the function's own `name`, or the name a variable, field or object key gives an arrow or
    function expression. None for an anonymous function."""
    own = tree_sitter_xml.field_child(element, "name")
    if own is None and parent is not None:
        own = tree_sitter_xml.field_child(parent, "name", "key")
    if own is None:
        return None
    return (own.text or "").strip() or None


def ts_signature(name, element, lines):
    parameters = tree_sitter_xml.field_child(element, "parameters", "parameter")
    if parameters is None:
        return f"{name}()"
    text = tree_sitter_xml.node_source_text(lines, parameters)
    if parameters.get("field") == "parameter":
        text = f"({text})"
    return f"{name}{text}"


def ts_functions(path, source_element):
    """The FunctionShape of every named function, method and arrow function in one `<source>` element."""
    shapes = []
    stack = [(child, source_element) for child in source_element]
    while stack:
        element, parent = stack.pop()
        stack.extend((child, element) for child in element)
        if element.tag not in TS_FUNCTION_TAGS:
            continue
        name = ts_function_name(element, parent)
        if name is None:
            continue
        first_line = int(element.get("srow")) + 1
        last_line = int(element.get("erow")) + 1
        shapes.append(FunctionShape(path, name, first_line, last_line, ts_body_tokens(element)))
    return shapes


def read_typescript(root_dir, paths, suffix, grammar, language):
    """(shapes, notes) for the repo files with `suffix`.

    Parsed with one tree-sitter run per `TREE_SITTER_BATCH_FILES` files.
    """
    command = tree_sitter_xml.tree_sitter_command()
    if not command:
        return [], ["TypeScript functions not read: tree-sitter CLI not found"]
    grammar_file = tree_sitter_xml.parser_dir() / f"{grammar}.so"
    if not grammar_file.is_file():
        return [], [f"{suffix} functions not read: grammar {grammar_file} not found"]

    absolute = {str(Path(root_dir) / path): path for path in paths}
    absolute_paths = list(absolute)
    shapes = []
    for start in range(0, len(absolute_paths), TREE_SITTER_BATCH_FILES):
        batch = absolute_paths[start : start + TREE_SITTER_BATCH_FILES]
        xml_root, note = tree_sitter_xml.run_tree_sitter(command, grammar_file, language, batch)
        if note:
            return [], [note]
        for source in xml_root:
            path = absolute.get(source.get("name"))
            if path is None:
                name = source.get("name")
                return [], [tree_sitter_xml.tree_sitter_not_parsed_note(f"unexpected source name {name!r}")]
            shapes.extend(ts_functions(path, source))
    return shapes, []


# --------------------------------------------------------------- the repo


def _read_files(root_dir, paths, reader, errors, language_label, reason):
    shapes = []
    skipped = []
    for path in paths:
        try:
            raw = (Path(root_dir) / path).read_bytes()
            found = reader(path, raw)
            shapes.extend(found)
        except errors:
            skipped.append(path)
    if not skipped:
        return shapes, []
    return shapes, [f"{len(skipped)} {language_label} file(s) not read ({reason}), first: {skipped[0]}"]


def read_python_files(root_dir, paths):
    """(shapes, notes); a file that is unreadable or does not parse is counted in a note."""
    return _read_files(
        root_dir,
        paths,
        python_functions,
        (OSError, SyntaxError, ValueError),
        "Python",
        "unreadable or not valid Python",
    )


def read_text_shapes(root_dir, paths, extractor, language_label):
    """(shapes, notes) for text files read with `extractor(path, text)`."""
    return _read_files(
        root_dir,
        paths,
        lambda path, raw: extractor(path, raw.decode("utf-8", errors="replace")),
        (OSError,),
        language_label,
        "unreadable",
    )


def read_functions(root_dir):
    """FunctionsRead for every Python, TypeScript, Rust and SQL file git lists in the repo at root_dir; None when git
    cannot list the files."""
    paths = script_utils.repo_file_paths(root_dir)
    if paths is None:
        return None
    return read_path_functions(root_dir, paths)


def read_path_functions(root_dir, paths):
    """FunctionsRead for the Python, TypeScript, Rust and SQL files among `paths`, relative to root_dir."""
    # A tracked file deleted in the work tree is still listed; tree-sitter stops on a missing path.
    paths = [path for path in paths if (Path(root_dir) / path).is_file()]
    shapes, notes = read_python_files(root_dir, [path for path in paths if path.endswith(".py")])
    rust_shapes, rust_notes = read_text_shapes(
        root_dir,
        [path for path in paths if path.endswith(".rs")],
        shape_rust_sql.rust_functions,
        "Rust",
    )
    shapes.extend(rust_shapes)
    notes.extend(rust_notes)
    sql_shapes, sql_notes = read_text_shapes(
        root_dir,
        [path for path in paths if path.endswith(".sql")],
        shape_rust_sql.sql_ctes,
        "SQL",
    )
    shapes.extend(sql_shapes)
    notes.extend(sql_notes)
    for suffix, grammar, language in TYPESCRIPT_GRAMMARS:
        suffix_paths = [path for path in paths if path.endswith(suffix) and not path.endswith(".d.ts")]
        if not suffix_paths:
            continue
        typescript_shapes, typescript_notes = read_typescript(root_dir, suffix_paths, suffix, grammar, language)
        shapes.extend(typescript_shapes)
        notes.extend(typescript_notes)
    return FunctionsRead(shapes, notes)


# ------------------------------------------------------------- comparison


def same_place(first, second):
    """Whether the two functions are one function or nested in each other."""
    if first.path != second.path:
        return False
    return first.first_line <= second.last_line and second.first_line <= first.last_line


# Short accessors have little left after normalization. Compound calculations
# retain operators even when every local name changes.
OPERATORS = {
    "Add",
    "Sub",
    "Mult",
    "Div",
    "FloorDiv",
    "Mod",
    "Lt",
    "LtE",
    "Gt",
    "GtE",
    "Eq",
    "NotEq",
    "And",
    "Or",
    "+",
    "-",
    "*",
    "/",
    "%",
    "<",
    "<=",
    ">",
    ">=",
    "==",
    "!=",
    "===",
    "!==",
    "&&",
    "||",
    "??",
}


def calculation_operators(tokens):
    """Number of operators in a short calculation, or zero for wrappers, JSX and other shapes."""
    if not 10 <= len(tokens) <= 64 or "</" in tokens or "/>" in tokens or "</>" in tokens:
        return 0
    operators = sum(token in OPERATORS for token in tokens)
    literal_call = ("Call" in tokens and "Constant" in tokens and "Assign" not in tokens) or (
        ATTRIBUTE_TOKEN in tokens and LITERAL_TOKEN in tokens
    )
    if operators >= 2 or (operators == 1 and literal_call):
        return operators
    return 0


def calculation_distance(first, second, operators, other_operators):
    """One substitution, or an extra operation or conditional guard around an unchanged calculation."""
    delta = abs(len(first) - len(second))
    if not operators or not other_operators or delta > MAX_CALCULATION_EDITS:
        return None
    if delta <= 1:
        return sequence_similarity.edit_distance_within(first, second, 1)
    shorter, longer = (first, second) if len(first) < len(second) else (second, first)
    # '- 1' adds BinOp, Sub and Constant in Python, two tokens in TS. A ternary adds up to four.
    guard = "IfExp" if longer[0] == "arguments" else "?"
    operation = operators != other_operators and delta <= (3 if guard == "IfExp" else 2)
    if not operation and longer.count(guard) == shorter.count(guard):
        return None
    remaining = iter(longer)
    return delta if all(token in remaining for token in shorter) else None


def _calculation_operators(function):
    if function.path.endswith((".py", ".ts", ".tsx")):
        return calculation_operators(function.tokens)
    return 0


def is_comparable(function):
    return len(function.tokens) >= MIN_BODY_TOKENS


def function_key(function):
    return (function.path, function.first_line)


def pair_key(first, second):
    return frozenset([function_key(first), function_key(second)])


def _is_pairable(changed, other, seen, tests_pair):
    if same_place(changed, other) or pair_key(changed, other) in seen:
        return False
    if tests_pair:
        return True
    return not (source_paths.is_test_path(changed.path) and source_paths.is_test_path(other.path))


def _pairs_of(changed, by_length, seen, tests_pair):
    """The ShapePairs of one changed function; adds each pair's key to `seen`."""
    length = len(changed.tokens)
    limit = max(1, length // TOKENS_PER_EDIT) if is_comparable(changed) else 0
    operators = _calculation_operators(changed)
    radius = max(limit, MAX_CALCULATION_EDITS) if operators else limit
    pairs = []
    for other_length in range(length - radius, length + radius + 1):
        for other, other_operators in by_length.get(other_length, ()):
            if not _is_pairable(changed, other, seen, tests_pair):
                continue
            distance = None
            if limit and is_comparable(other) and abs(length - other_length) <= limit:
                distance = sequence_similarity.edit_distance_within(changed.tokens, other.tokens, limit)
            elif operators and other_operators:
                distance = calculation_distance(changed.tokens, other.tokens, operators, other_operators)
            if distance is None:
                continue
            seen.add(pair_key(changed, other))
            pairs.append(ShapePair(changed, other, distance))
    return pairs


def find_pairs(changed_functions, functions, tests_pair=False):
    """ShapePairs of each changed function against the repo's functions: same tokens, or within one token edit per
    TOKENS_PER_EDIT tokens, or one small calculation edit. Two test files pair only with `tests_pair`."""
    by_length = {}
    for function in functions:
        operators = _calculation_operators(function)
        if is_comparable(function) or operators:
            by_length.setdefault(len(function.tokens), []).append((function, operators))

    pairs = []
    seen = set()
    for changed in changed_functions:
        if is_comparable(changed) or _calculation_operators(changed):
            pairs.extend(_pairs_of(changed, by_length, seen, tests_pair))
    return sorted(
        pairs,
        key=lambda pair: (
            pair.distance,
            pair.changed.path,
            pair.changed.first_line,
            pair.other.path,
            pair.other.first_line,
        ),
    )


def existing_helpers(functions, added_keys):
    """The functions an added one could have reused."""
    return [function for function in functions if is_comparable(function) and function_key(function) not in added_keys]


def ngram_index(functions):
    return sequence_similarity.MultisetIndex(
        sequence_similarity.ngram_counts(function.tokens, NGRAM_SIZE) for function in functions
    )


class ChangeRead(NamedTuple):
    functions: list  # FunctionShape, every function in the repo
    changed: list  # the functions that overlap a changed line
    added: list  # the functions whose every line the change added
    notes: list  # strings: what was not read
    changed_lines: dict  # {path: the line numbers the change added}


def read_change(diff_files, untracked, root_dir):
    """The ChangeRead for the work tree at root_dir, or None when git cannot list the repo's files."""
    changed = changed_lines.changed_line_sets(diff_files, untracked)
    read = read_functions(root_dir)
    if read is None:
        return None
    changed_functions = []
    added_functions = []
    for function in read.shapes:
        if not changed_lines.range_touched(changed, function.path, function.first_line, function.last_line):
            continue
        changed_functions.append(function)
        if changed_lines.range_added(changed, function.path, function.first_line, function.last_line):
            added_functions.append(function)
    return ChangeRead(read.shapes, changed_functions, added_functions, read.notes, changed)
