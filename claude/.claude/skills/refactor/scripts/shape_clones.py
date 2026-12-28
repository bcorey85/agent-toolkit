"""Shape clones for /refactor branch-prep: compare function bodies with names, attribute names and literals
stripped, which jscpd's token runs miss.

Two lists for the smell-reviewer, and one list of pairs to open (`work_tree_leads`) for a builder, no model call.
The reviewer's lists:
- candidate pairs: a function the branch changed against every function in the repo. The same normalized body is a
  renamed copy; a body a few tokens away (`<` against `<=`, one extra guard) is a near match.
- a catalog: for each function the branch added, the nearest other functions. The smell-reviewer judges whether
  one already does the job or the added function is a generic operation under a domain name.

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
import python_calls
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
MAX_SHAPE_PAIRS = 30
MAX_CATALOG_FUNCTIONS = 12
BRANCH_CATALOG_HEADING = "Nearest other functions for each function this branch added:"
MAX_NEIGHBOURS = 3
NEIGHBOUR_FLOOR = 0.65
NGRAM_SIZE = 2
# The builder's list (`helpers`): a neighbour is worth opening only when close and not a tiny accessor.
MAX_LEADS = 30
MAX_LEAD_SITES = 8
LEAD_ALIKE_FLOOR = 0.8
LEAD_ALIKE_MIN_TOKENS = 30
LEAD_SAME_NAME_FLOOR = 0.5
# Names a framework or an object literal hands out: sharing one says nothing. An arrow under an Effect `try:` or
# `catch:` key is not a function of its own at all.
EFFECT_KEYS = ("try", "catch")
STOCK_NAMES = frozenset([*EFFECT_KEYS, "run", "main", "render", "setUp", "tearDown", "handler", "loader"])
ASSERT_PREFIXES = ("expect(", "await expect(", "assert", "self.assert")
SHAPE_WIDTH = 12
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


class CatalogListing(NamedTuple):
    added: FunctionShape
    neighbours: list  # (FunctionShape, similarity), closest first


class ShapeResult(NamedTuple):
    pairs: list  # ShapePair
    listings: list  # CatalogListing
    notes: list  # strings: what was not read
    skipped: str = ""  # why the whole pass did not run
    uncataloged: int = 0  # added functions past MAX_CATALOG_FUNCTIONS that got no nearest-helper listing


class FunctionsRead(NamedTuple):
    shapes: list  # FunctionShape
    notes: list  # strings: what was not read


def skipped_result(reason):
    return ShapeResult([], [], [], reason)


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
        signature = f"{node.name}({ast.unparse(node.args)})"
        shapes.append(
            FunctionShape(
                path,
                node.name,
                signature,
                node.lineno,
                node.end_lineno,
                python_body_tokens(node),
                frozenset(
                    name
                    for statement in node.body
                    for call in ast.walk(statement)
                    if isinstance(call, ast.Call) and (name := python_calls.called_name(call))
                ),
            )
        )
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


def ts_calls(element):
    for call in element.iter("call_expression"):
        callee = tree_sitter_xml.field_child(call, "function")
        if callee is not None and callee.tag == "member_expression":
            callee = tree_sitter_xml.field_child(callee, "property")
        if callee is not None and callee.tag in ("identifier", "property_identifier") and callee.text:
            yield callee.text


def ts_functions(path, source_element, lines):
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
        signature = ts_signature(name, element, lines)
        first_line = int(element.get("srow")) + 1
        last_line = int(element.get("erow")) + 1
        shapes.append(
            FunctionShape(
                path, name, signature, first_line, last_line, ts_body_tokens(element), frozenset(ts_calls(element))
            )
        )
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
            lines = (Path(root_dir) / path).read_bytes().split(b"\n")
            shapes.extend(ts_functions(path, source, lines))
    return shapes, []


# --------------------------------------------------------------- the repo


def read_python_files(root_dir, paths):
    """(shapes, notes); a file that is unreadable or does not parse is counted in a note."""
    shapes = []
    skipped = []
    for path in paths:
        try:
            source_bytes = (Path(root_dir) / path).read_bytes()
            shapes.extend(python_functions(path, source_bytes))
        except (OSError, SyntaxError, ValueError):
            skipped.append(path)
    if not skipped:
        return shapes, []
    return shapes, [f"{len(skipped)} Python file(s) not read (unreadable or not valid Python), first: {skipped[0]}"]


def read_text_shapes(root_dir, paths, extractor, language_label):
    """(shapes, notes) for text files read with `extractor(path, text)`."""
    shapes = []
    skipped = []
    for path in paths:
        try:
            source_text = (Path(root_dir) / path).read_bytes().decode("utf-8", errors="replace")
            shapes.extend(extractor(path, source_text))
        except OSError:
            skipped.append(path)
    if not skipped:
        return shapes, []
    return shapes, [f"{len(skipped)} {language_label} file(s) not read (unreadable), first: {skipped[0]}"]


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


def neighbour_priority(added, neighbour):
    """Keep the shape score for display and admission. Rank stronger evidence of shared work first."""
    other, score = neighbour
    shared = len(added.operations & other.operations)
    if shared < 2:
        return score
    # Discount tiny sets: two shared calls in a wrapper are weaker than six in a calculation.
    return score + 2 * shared / (len(added.operations) + len(other.operations) + 6)


def nearest_helpers(added, catalog, index):
    """Admit neighbours by shape, then rank them by shared operations and shape."""
    counts = sequence_similarity.ngram_counts(added.tokens, NGRAM_SIZE)
    scored = [
        (other, score)
        for other, score in zip(catalog, index.scores(counts), strict=True)
        if score >= NEIGHBOUR_FLOOR and not same_place(added, other)
    ]
    scored.sort(key=lambda entry: (-neighbour_priority(added, entry), function_key(entry[0])))
    return scored[:MAX_NEIGHBOURS]


def existing_helpers(functions, added_keys):
    """The functions an added one could have reused."""
    return [function for function in functions if is_comparable(function) and function_key(function) not in added_keys]


def catalog_listings(added_functions, functions, branch_added_keys):
    """Rank every eligible addition against pre-existing helpers before limiting the report."""
    if not added_functions:
        return []
    existing = existing_helpers(functions, branch_added_keys)
    catalog = [function for function in existing if not source_paths.is_test_path(function.path)]
    index = sequence_similarity.MultisetIndex(
        sequence_similarity.ngram_counts(function.tokens, NGRAM_SIZE) for function in catalog
    )

    listings = []
    for added in added_functions:
        neighbours = nearest_helpers(added, catalog, index)
        if neighbours:
            listings.append(CatalogListing(added, neighbours))
    return sorted(
        listings, key=lambda row: (-neighbour_priority(row.added, row.neighbours[0]), function_key(row.added))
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


def unlisted_result(root_dir):
    return skipped_result(f"git could not list the files in {root_dir}")


def result_of(change, pairs):
    """The ShapeResult of a ChangeRead: `pairs`, and the catalog neighbours of each added function."""
    added_keys = {function_key(function) for function in change.added}
    listable = [
        function
        for function in change.added
        if is_comparable(function) and not source_paths.is_test_path(function.path)
    ]
    listings = catalog_listings(listable, change.functions, added_keys)
    uncataloged = max(0, len(listings) - MAX_CATALOG_FUNCTIONS)
    return ShapeResult(pairs, listings[:MAX_CATALOG_FUNCTIONS], change.notes, uncataloged=uncataloged)


def branch_shapes(diff_files, untracked, root_dir):
    """The ShapeResult for the work tree at root_dir: pairs for each function that overlaps a changed line, and the
    catalog neighbours of each function whose every line the branch added."""
    change = read_change(diff_files, untracked, root_dir)
    if change is None:
        return unlisted_result(root_dir)
    return result_of(change, find_pairs(change.changed, change.functions))


# ------------------------------------------------------------------ output


def shape_text(function):
    words = list(function.tokens[:SHAPE_WIDTH])
    if len(function.tokens) > SHAPE_WIDTH:
        words.append("...")
    return " ".join(words)


def site_text(function):
    return f"{function.path}:{function.first_line}-{function.last_line} {function.signature}"


def uncataloged_text(count):
    return (
        f"{count} added function(s) past the first {MAX_CATALOG_FUNCTIONS} not cataloged "
        "(ranked by best match; all eligible functions searched)"
    )


def shape_summary_line(result):
    """The one summary line for the branch-prep header."""
    if result.skipped:
        return f"- shape clones: {result.skipped}"
    notes = "".join(f"; {note}" for note in result.notes)
    if result.uncataloged:
        notes += f"; {uncataloged_text(result.uncataloged)}"
    if not result.pairs and not result.listings:
        return f"- no renamed-copy or near-match pair on changed functions{notes}"
    renamed = sum(1 for pair in result.pairs if pair.distance == 0)
    near = len(result.pairs) - renamed
    listed = len(result.pairs[:MAX_SHAPE_PAIRS])
    return (
        f"- {renamed} renamed-copy and {near} near-match pair(s) on changed functions ({listed} listed), "
        f"{len(result.listings)} added function(s) with nearest other functions, "
        f"in the dispatch prompt below{notes}"
    )


def pair_section(pairs, title, kind_text):
    lines = [title]
    for pair in pairs:
        lines.append(f"- {site_text(pair.changed)} ~ {site_text(pair.other)}{kind_text(pair)}")
    return lines


def catalog_lines(result, heading):
    """The lines that list the nearest other functions of each added function, under `heading`; empty when there
    are none."""
    lines = []
    if result.listings:
        lines.append(heading)
        lines.append("Ranked by shape similarity and shared operations; scores show shape similarity only.")
    for listing in result.listings:
        lines.append(f"- {site_text(listing.added)} shape: {shape_text(listing.added)}")
        for neighbour, score in listing.neighbours:
            lines.append(f"    - {site_text(neighbour)} [similarity {score:.2f}] shape: {shape_text(neighbour)}")
    if result.uncataloged:
        lines.append(uncataloged_text(result.uncataloged))
    return lines


def print_candidates(result):
    """Print the pair lists and the catalog neighbours; nothing when there is nothing to judge."""
    if not result.pairs and not result.listings:
        return
    listed = result.pairs[:MAX_SHAPE_PAIRS]
    renamed = [pair for pair in listed if pair.distance == 0]
    near = [pair for pair in listed if pair.distance > 0]
    lines = ["Candidate shape clones (function bodies compared with names, attribute names and literals stripped):"]
    lines.append("Compare boundaries, defaults and guards before reuse; matching shapes can behave differently.")
    if renamed:
        lines += pair_section(renamed, "Renamed copy (same normalized body):", lambda pair: "")
    if near:
        lines += pair_section(near, "Near match (token edits apart):", lambda pair: f" [{pair.distance} edit(s)]")
    if len(result.pairs) > len(listed):
        lines.append(f"{len(result.pairs) - len(listed)} more pair(s) not listed")
    lines += catalog_lines(result, BRANCH_CATALOG_HEADING)
    print("\n".join(lines))


# ------------------------------------------------------------------ leads


class Lead(NamedTuple):
    rank: int  # lower is stronger
    new: object  # a FunctionShape, or a jscpd site, which has no name
    other: object
    why: str


def lead_site(site):
    return f"{site.path}:{site.first_line} {getattr(site, 'name', '')}".rstrip()


def is_fixture(root_dir, function):
    lines = (Path(root_dir) / function.path).read_text(errors="replace").split("\n")
    for line in reversed(lines[: function.first_line - 1]):
        text = line.strip()
        if not text or text.startswith(("def ", "async def ", "class ")):
            return False
        if text.startswith("@") and "fixture" in text:
            return True
    return False


def is_lead_function(root_dir, function):
    """Not a test itself, whose body repeats by design (a helper or a fixture in a test file is not one), and not a
    quoted or computed object key, which is no name."""
    if function.name in EFFECT_KEYS or function.name[0] in "'\"`[":
        return False
    if not (function.name.startswith("test_") and source_paths.is_test_path(function.path)):
        return True
    return is_fixture(root_dir, function)


def body_similarity(first, second):
    return sequence_similarity.multiset_similarity(
        sequence_similarity.ngram_counts(first.tokens, NGRAM_SIZE),
        sequence_similarity.ngram_counts(second.tokens, NGRAM_SIZE),
    )


def same_body_lead(new, other):
    if new.name == other.name:
        return Lead(0, new, other, "same name and body")
    return Lead(1, new, other, "same body")


def pair_leads(changed_functions, functions):
    for pair in find_pairs(changed_functions, functions, tests_pair=True):
        if pair.distance:
            yield Lead(4, pair.changed, pair.other, f"{pair.distance} edit(s) apart")
        else:
            yield same_body_lead(pair.changed, pair.other)


def same_name_leads(added_functions, functions):
    by_name = {}
    for function in functions:
        by_name.setdefault(function.name, []).append(function)
    for added in added_functions:
        if added.name in STOCK_NAMES or added.name.startswith("__"):
            continue
        for other in by_name[added.name]:
            if same_place(added, other) or body_similarity(added, other) < LEAD_SAME_NAME_FLOOR:
                continue
            # Source code never reuses a test's helper.
            if source_paths.is_test_path(other.path) and not source_paths.is_test_path(added.path):
                continue
            if added.tokens == other.tokens:
                yield same_body_lead(added, other)
            else:
                yield Lead(2, added, other, "same name")


def alike_leads(added_functions, functions, added_keys):
    """Every existing function close to an added one, by shape score alone. A test helper is compared with tests and
    source, source code with source alone."""
    existing = existing_helpers(functions, added_keys)
    source = [function for function in existing if not source_paths.is_test_path(function.path)]
    for in_tests, catalog in ((False, source), (True, existing)):
        wanted = [
            function
            for function in added_functions
            if len(function.tokens) >= LEAD_ALIKE_MIN_TOKENS and source_paths.is_test_path(function.path) == in_tests
        ]
        if not wanted:
            continue
        index = sequence_similarity.MultisetIndex(
            sequence_similarity.ngram_counts(function.tokens, NGRAM_SIZE) for function in catalog
        )
        for added in wanted:
            scores = index.scores(sequence_similarity.ngram_counts(added.tokens, NGRAM_SIZE))
            for other, score in zip(catalog, scores, strict=True):
                if score >= LEAD_ALIKE_FLOOR and not same_place(added, other):
                    yield Lead(5, added, other, f"{score:.2f} alike")


def is_mostly_asserts(root_dir, site):
    lines = (Path(root_dir) / site.path).read_text(errors="replace").split("\n")
    body = [line.strip() for line in lines[site.first_line - 1 : site.last_line] if line.strip()]
    asserts = sum(line.startswith(ASSERT_PREFIXES) for line in body)
    return asserts * 2 > len(body)


def is_inside(inner, outer):
    return inner.path == outer.path and outer.first_line <= inner.first_line and inner.last_line <= outer.last_line


def block_leads(blocks, changed, root_dir, function_leads):
    """Leads from jscpd's repeated blocks. Left out: a block of one test's asserts repeated in another, and a block
    that lies inside an already listed pair of functions."""
    for block in sorted(blocks, key=lambda block: block.sites[0].first_line - block.sites[0].last_line):
        first, second = block.sites
        if not changed_lines.range_touched(changed, first.path, first.first_line, first.last_line):
            first, second = second, first
        both_tests = source_paths.is_test_path(first.path) and source_paths.is_test_path(second.path)
        if both_tests and is_mostly_asserts(root_dir, first):
            continue
        if any(
            is_inside(one, lead.new) and is_inside(two, lead.other)
            for lead in function_leads
            for one, two in ((first, second), (second, first))
        ):
            continue
        lines = first.last_line - first.first_line + 1
        yield Lead(3, first, second, f"same block, {lines} lines")


def work_tree_leads(diff_files, untracked, root_dir, blocks):
    """(leads, notes): one Lead for each pair of places, the strongest first. None when git cannot list the files."""
    change = read_change(diff_files, untracked, root_dir)
    if change is None:
        return None
    functions, changed_functions, added_functions = (
        [function for function in found if is_lead_function(root_dir, function)]
        for found in (change.functions, change.changed, change.added)
    )
    added_keys = {function_key(function) for function in change.added}
    leads = [
        *pair_leads(changed_functions, functions),
        *same_name_leads(added_functions, functions),
        *alike_leads(added_functions, functions, added_keys),
    ]
    leads += block_leads(blocks, change.changed_lines, root_dir, leads)
    strongest = {}
    for lead in sorted(leads, key=lambda lead: lead.rank):
        # Two new places that repeat each other are one pair.
        key = frozenset((site.path, site.first_line) for site in (lead.new, lead.other))
        strongest.setdefault(key, lead)
    return list(strongest.values()), change.notes


def lead_lines(leads):
    """One line for each new place, naming the places it may repeat."""
    groups = {}
    for lead in leads:
        groups.setdefault(lead_site(lead.new), []).append(lead)
    lines = []
    for new_site, found in groups.items():
        others = ", ".join(f"{lead_site(lead.other)} ({lead.why})" for lead in found[:MAX_LEAD_SITES])
        more = f", and {len(found) - MAX_LEAD_SITES} more not named" if len(found) > MAX_LEAD_SITES else ""
        lines.append(f"- {new_site} ~ {others}{more}")
    listed = lines[:MAX_LEADS]
    if len(lines) > len(listed):
        listed.append(f"{len(lines) - len(listed)} weaker place(s) not listed")
    return listed
