"""What the variables a command sets hold, for `bash_calls`: the command with each plain value written in, and
whether a program named by a variable can be told from the text."""

import re

import bash_ast

DECLARATION_NAMES = frozenset({"export", "local", "declare", "typeset", "readonly"})


# A variable as a whole word or part of one: `$NAME`, `${NAME}`, zsh's `${=NAME}`.
NAMED_VARIABLE = re.compile(r"\$(?:\{=?([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")


def assigned_values(calls):
    """(name, value) for every value any call assigns, at any depth, in order; an array `(a b)` reads as `a b`."""
    pairs = []
    for call in calls:
        assigned = list(call.assignments)
        if call.name in DECLARATION_NAMES:
            assigned.extend(tuple(word.split("=", 1)) for word in call.args if "=" in word)
        for name, value in assigned:
            if value.startswith("(") and value.endswith(")"):
                value = value[1:-1]
            if re.match(r"^[A-Za-z_]\w*$", name) and (name, value) not in pairs:
                pairs.append((name, value))
    return pairs


def last_values(pairs):
    """{name: value} with each name's last assigned value, a value built from other variables (`b=$a`) resolved."""
    values = dict(pairs)
    for _round in range(4):
        for name, value in values.items():
            for other, other_value in values.items():
                if other != name and is_plain(other_value):
                    value = _variable_pattern(other).sub(lambda _match, v=other_value: v, value)
            values[name] = value
    return {name: value for name, value in values.items() if is_plain(value)}


def is_plain(value):
    return "$" not in value and "`" not in value


def _variable_pattern(name):
    return re.compile(rf"\$(?:\{{=?{name}\}}|{name}(?![A-Za-z0-9_]))")


def variable_variants(text, calls):
    """`text` with one variable replaced by one of the plain values the calls assign it, for each such pair the text
    uses (`$NAME`, `${NAME}`, zsh's `${=NAME}`), then with every variable replaced by its last value at once."""
    variants = []
    pairs = assigned_values(calls)
    for name, value in pairs:
        if is_plain(value):
            add_variant(variants, text, {name: value})
    add_variant(variants, text, last_values(pairs))
    return variants


def add_variant(variants, text, values):
    variant = text
    for name, value in values.items():
        variant = _variable_pattern(name).sub(lambda _match, value=value: value, variant)
    if variant != text and variant not in variants:
        variants.append(variant)


def judged_program_variables(call, pairs, last, judged):
    """The variables in a call's program word, when `judged` matches the word, a value they hold or a later word."""
    if not call.raw or "$" not in call.raw[0]:
        return set()
    # Every name in the word, so each zsh spelling counts (`$=P`, `${(f)P}`).
    names = set(re.findall(r"[A-Za-z_]\w*", call.raw[0]))
    held = [value for name, value in pairs if name in names]
    held += [last[name] for name in names if name in last]
    words = " ".join((*held, *call.raw))
    return names if judged.search(words) else set()


def unresolved_program(call, calls, text, strict):
    """True when the program a call runs comes from a variable the command gives no plain value (`$EDITOR`, `$1`,
    `${c:-x}`, a `for` or `read` variable), so no reading shows what it runs. A word made of variables alone passes
    when the command assigns each of them. One with other text must end in a literal file name, and then, as in any
    word under `strict`, each value assigned must be plain and no loop or `read` may set the name."""
    if call.handed_by == "$" or not call.argv or not re.search(r"[$`]", call.argv[0]):
        return False
    word = call.argv[0]
    rest = NAMED_VARIABLE.sub("", word)
    basename_is_literal = "$" not in word.rsplit("/", 1)[-1]
    if re.search(r"[$`]", rest) or (rest and not basename_is_literal):
        return True
    names = [braced or bare for braced, bare in NAMED_VARIABLE.findall(word)]
    pairs = assigned_values(calls)
    if any(all(name != assigned for assigned, _value in pairs) for name in names):
        return True
    if not rest and not strict:
        return False
    if any(not is_plain(value) for name, value in pairs if name in names) or _set_elsewhere(text, names):
        return True
    return strict and not all(_set_before_use(text, name) and _bound_by_assignment_alone(text, name) for name in names)


def _set_before_use(text, name):
    """True when a step the shell itself runs, in no subshell, loop or condition, assigns `name` before the text first
    uses it."""
    used = re.search(rf"\$(?:\{{(?:\([^)]*\))?[=^]?|[=^])?{name}(?!\w)", text)
    parsed = bash_ast.read_command(text)
    if used is None or not parsed.readable:
        return False
    return any(
        statement.span.end <= used.start()
        and statement.operator not in ("||", "|")
        and not statement.background
        and bash_ast.next_in_pipeline(parsed, statement.index) is None
        and all(kind == "compound_statement" for kind, _part, _number in statement.compound)
        and any(word.startswith(name + "=") for word in statement.all_words)
        for statement in parsed.statements
    )


def _bound_by_assignment_alone(text, name):
    """True when `name` stands only in `name=` and in plain uses, so no `name+=`, `${name:=…}` or builtin that takes a
    variable's name can give it another value."""
    rest = re.sub(rf"\$(?:\{{(?:\([^)]*\))?[=^]?|[=^])?{name}(?![\w:=])", " ", text)
    rest = re.sub(rf"(?<![\w$\{{]){name}=", " ", rest)
    return not re.search(rf"(?<![\w-]){name}(?!\w)", rest)


def _set_elsewhere(text, names):
    """True when a loop, `read`, `getopts` or `printf -v` may give one of `names` a value the command does not show."""
    binder = r"\b(?:for|select|read|getopts|mapfile|readarray|printf\s+-v)\b[^;\n|&]*?(?<![$\w{])"
    return any(re.search(binder + name + r"(?!\w)", text) for name in names)
