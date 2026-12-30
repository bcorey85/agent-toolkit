"""The variables whose value is certain wherever a Bash command uses them, so a path built from one can count as
scratch: the rest stay unexpanded, and a path holding `$` never counts as scratch."""

import re

import bash_ast
from bash_ast_nodes import _offset_converter
from command_words import word_set

# Commands that can bind or unbind a variable by a name the text does not spell out (`unset $'\x44'`, `printf -vD`).
NAME_BINDERS = frozenset(
    {"unset", "read", "mapfile", "readarray", "getopts", "vared", "eval", "source", ".", "declare", "typeset", "let"}
)
# mktemp with no template makes its file or folder under $TMPDIR or /tmp; a template places it elsewhere.
MKTEMP = re.compile(r"^\$\(\s*mktemp(\s+-[dqu]+)*\s*\)$")


# `"${NAME[@]}"` as a whole word, and what an array may hold to be written out in its place. Without the quotes, IFS can
# split a word of it.
ARRAY_USE = re.compile(r'"\$\{(?P<name>[A-Za-z_]\w*)\[@\]\}"')
PLAIN_ARRAY = re.compile(r"\(\s*[\w@%+=:,./-]+(?:\s+[\w@%+=:,./-]+)*\s*\)")
# Programs that cannot change a variable of the shell. Many builtins can, by a name the text does not show
# (`export ca''p=git`, `printf -v "$n" git`), so an array is certain only in a command that runs these alone.
PROGRAMS_THAT_SET_NOTHING = word_set(
    "[ [[ : awk bash bun cargo cat cd chmod cp curl cut date df diff docker du echo env exit false find free gh git go "
    "grep head hcom jq ls make mkdir mktemp mv nice node npm npx pnpm ps pwd python3 pytest rg rm ruff sed sh sleep "
    "sort stat systemd-run tail tee test timeout touch tr true uniq uv wc xargs"
)


def arrays_written_out(parsed):
    """The command text with each word `"${NAME[@]}"` as the words of that array, for each array whose value is
    certain there: `cap=(timeout 5); "${cap[@]}" ls` runs `timeout 5 ls`. A gate that reads the text sees the command
    the array starts. The text itself when there is none."""
    if "[@]}" not in parsed.text or not parsed.readable:
        return parsed.text
    arrays = _certain_values(parsed, _plain_arrays)
    if not all(_sets_nothing(value.split()[0]) for value, _start, _end in arrays.values()):
        return parsed.text
    if not _only_runs_programs_that_set_nothing(parsed, arrays):
        return parsed.text
    source = bash_ast.encode_source(parsed.text)
    char = _offset_converter(parsed.text)
    pieces = []
    cursor = 0
    words = {node.start: node for statement in parsed.statements for node in statement.word_nodes}
    for start, node in sorted(words.items()):
        use = ARRAY_USE.fullmatch(node.text)
        value, first, end = arrays.get(use["name"], ("", 0, 0)) if use else ("", 0, 0)
        if first <= char(start) < end and start >= cursor:
            pieces += [source[cursor:start], value.encode()]
            cursor = node.end
    if not pieces:
        return parsed.text
    return b"".join([*pieces, source[cursor:]]).decode("utf-8", errors="replace")


def _only_runs_programs_that_set_nothing(parsed, arrays):
    if ":=" in parsed.text or any(compound.kind == "function_definition" for compound in parsed.compounds):
        return False
    for statement in parsed.statements:
        use = ARRAY_USE.fullmatch(statement.raw_words[0]) if statement.words else None
        if use and use["name"] in arrays:
            continue
        if statement.words and not _sets_nothing(statement.words[0]):
            return False
    return True


def _sets_nothing(program):
    return program in PROGRAMS_THAT_SET_NOTHING or re.fullmatch(r"[\w@.~-]*/[\w@./-]+", program) is not None


def _plain_arrays(statement):
    if statement.words:
        return []
    return [(a.name, " ".join(a.value[1:-1].split())) for a in statement.assignments if PLAIN_ARRAY.fullmatch(a.value)]


def known_values(parsed):
    """{name: (value, first offset, end offset)} for each variable whose value is certain where the text uses it
    between those offsets, so a path built from it can count as scratch. The text assigns it a plain value once, in a
    statement that runs once in the shell itself, and names it nowhere else but as `$NAME` or `${NAME}` after that
    statement. An assignment after `&&` holds only to the end of its `&&` chain. Any other binding (`read`, `unset`,
    `printf -v`, `((NAME=1))`, `${NAME:=x}`, `for NAME`) leaves the name unknown."""
    tmpdir_set = "TMPDIR" in parsed.text
    return _certain_values(parsed, lambda statement: _plain_assignments(statement, tmpdir_set))


def _certain_values(parsed, assignments_of):
    if any(_binds_names(statement) for statement in parsed.statements):
        return {}
    top = [statement for statement in parsed.statements if not statement.compound]
    known = {}
    for position, statement in enumerate(top):
        if not _runs_once(parsed, statement):
            continue
        for name, value in assignments_of(statement):
            if _used_only_after(parsed, statement, name):
                end = _chain_end(parsed, top, position) if statement.operator == "&&" else len(parsed.text)
                known[name] = (value, statement.span.end, end)
    return known


def _plain_assignments(statement, tmpdir_set):
    pairs = []
    if not statement.words:
        pairs = [(a.name, a.value) for a in statement.assignments]
    elif statement.words[0] in ("export", "readonly", "local"):
        args = statement.words[1:]
        if any(word.startswith("-") for word in args):
            return []
        pairs = [tuple(word.split("=", 1)) for word in args if "=" in word]
    plain = []
    for name, value in pairs:
        if MKTEMP.match(value) and not tmpdir_set:
            value = "/tmp/mktemp"
        if not re.search(r"[$`\s*?\[\]{}'\"\\]", value):
            plain.append((name, value))
    return plain


def _binds_names(statement):
    """True when the statement may bind a variable whose name the reader cannot see."""
    words = statement.words
    if not words:
        return False
    name = words[0]
    if name in NAME_BINDERS:
        return True
    if name in ("local", "export", "readonly") and any(word.startswith("-") for word in words[1:]):
        return True
    return name == "printf" and any(word.startswith("-v") for word in words[1:])


def _used_only_after(parsed, assignment, name):
    for found in re.finditer(rf"(?<![\w./-]){re.escape(name)}(?![\w./-])", parsed.text):
        start, end = found.span()
        before, after = parsed.text[max(0, start - 2) : start], parsed.text[end : end + 1]
        if parsed.text[end : end + 1] == "=" and assignment.span.start <= start < assignment.span.end:
            continue
        is_array_use = before == "${" and parsed.text.startswith("[@]}", end)
        is_use = before.endswith("$") or (before == "${" and after == "}") or is_array_use
        if not is_use or start < assignment.span.end:
            return False
    return True


def _chain_end(parsed, top, position):
    """The end offset of the `&&` chain top[position] sits in: the last top-level statement joined to it by `&&`
    alone, with nothing else between (`a=1 && (( x )) && cmd` breaks the chain the reader can see)."""
    end = top[position].span.end
    for statement in top[position + 1 :]:
        if not re.fullmatch(r"\s*&&\s*", parsed.text[end : statement.span.start]):
            break
        end = statement.span.end
    return end


def _runs_once(parsed, statement):
    """True when the statement runs once, in the shell itself, in the order it is written."""
    if statement.compound or statement.background or statement.negated:
        return False
    if statement.operator in ("||", "|", "|&"):
        return False
    return bash_ast.next_in_pipeline(parsed, statement.index) is None
