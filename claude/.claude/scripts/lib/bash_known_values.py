"""The variables whose value is certain wherever a Bash command uses them, so a path built from one can count as
scratch: the rest stay unexpanded, and a path holding `$` never counts as scratch."""

import re

import bash_ast

# Commands that can bind or unbind a variable by a name the text does not spell out (`unset $'\x44'`, `printf -vD`).
NAME_BINDERS = frozenset(
    {"unset", "read", "mapfile", "readarray", "getopts", "vared", "eval", "source", ".", "declare", "typeset", "let"}
)
# mktemp with no template makes its file or folder under $TMPDIR or /tmp; a template places it elsewhere.
MKTEMP = re.compile(r"^\$\(\s*mktemp(\s+-[dqu]+)*\s*\)$")


def known_values(parsed):
    """{name: (value, first offset, end offset)} for each variable whose value is certain where the text uses it
    between those offsets, so a path built from it can count as scratch. The text assigns it a plain value once, in a
    statement that runs once in the shell itself, and names it nowhere else but as `$NAME` or `${NAME}` after that
    statement. An assignment after `&&` holds only to the end of its `&&` chain. Any other binding (`read`, `unset`,
    `printf -v`, `((NAME=1))`, `${NAME:=x}`, `for NAME`) leaves the name unknown."""
    if any(_binds_names(statement) for statement in parsed.statements):
        return {}
    top = [statement for statement in parsed.statements if not statement.compound]
    known = {}
    for position, statement in enumerate(top):
        if not _runs_once(parsed, statement):
            continue
        for name, value in _plain_assignments(statement, "TMPDIR" in parsed.text):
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
        is_use = before.endswith("$") or (before == "${" and after == "}")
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


def _is_top_level(parsed, statement, depth):
    """True when the statement runs once, in the shell itself, in the order it is written."""
    if depth or statement.compound or statement.background or statement.negated:
        return False
    if statement.operator in ("||", "|", "|&"):
        return False
    return bash_ast.next_in_pipeline(parsed, statement.index) is None


def _runs_once(parsed, statement):
    """True when the statement runs once, in the shell itself, in the order it is written."""
    if statement.compound or statement.background or statement.negated:
        return False
    if statement.operator in ("||", "|", "|&"):
        return False
    return bash_ast.next_in_pipeline(parsed, statement.index) is None
