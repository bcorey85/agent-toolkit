"""Every program a Bash command runs, read through bash_ast.

`read_calls(text)` gives each simple command as a `Call`, plus each command a wrapper hands on (`timeout 5 git push`,
`env X=1 rm`, `sudo ls`, `xargs rm`, `find -exec rm {} ;`) and each command string a shell runs (`sh -c '...'`,
`eval ...`, `su -c`, `ssh host '...'`, a heredoc or here-string fed to a shell), each parsed in turn. Text inside
quotes, heredoc bodies and comments is never a call unless a shell runs it.
"""

import re
from typing import NamedTuple

import bash_ast
import bash_known_values
from bash_ast_file_writes import redirect_write_targets
from bash_ast_nodes import _offset_converter, _walk
from bash_ast_words import decode_ansi_c
from handed_words import (
    COMMAND_OPTION_RUNNERS,
    FIND_EXEC_ACTIONS,
    SSH_VALUE_OPTIONS,
    WATCH_VALUE_OPTIONS,
    command_name,
    env_split,
    first_operand_index,
    git_alias_scripts,
    option_value,
    prefixed_command,
    written_scripts,
    xargs_command,
    xargs_reads_a_file,
)
from shell_words import SHELLS, is_input_operand, reads_stdin_script, runs_command_string, shell_options

MAX_DEPTH = 4
UNREADABLE_DEPTH = "nested-too-deep"
UNREADABLE_SKIPPED = "call-not-read"
UNREADABLE_VARIABLE = "variable-not-read"
MAX_VARIANTS = 16
# With more functions than this, each body counts as fed.
MAX_FUNCTIONS = 40
# The tree nodes that run or assign something; each must come back from bash_ast as a statement.
CALL_NODE_KINDS = frozenset({"command", "declaration_command", "test_command", "unset_command", "variable_assignment"})
DECLARATION_NAMES = frozenset({"export", "local", "declare", "typeset", "readonly"})
# A backslash-newline inside a word: the shell drops both, joining the two halves into one word.
MIDWORD_CONTINUATION = re.compile(r"(?<=[^\s\\])\\\r?\n(?=\S)")


# tree-sitter-bash reads `cmd <<'EOF' 2>&1 | head` as a syntax error, though bash runs it; it reads the same command
# with the other redirects written before the heredoc operator.
HEREDOC_THEN_REDIRECTS = re.compile(
    r"(<<-?[ \t]*(?:'[^'\n]*'|\"[^\"\n]*\"|\\?[A-Za-z_]\w*))"
    r"((?:[ \t]+(?:\d+|&)?(?:>>|>&|&>|>)[ \t]*[^\s|;&<>]+)+)(?=[ \t]*(?:\||;|&&))"
)


def redirects_before_heredoc(text):
    """`text` with each heredoc operator that redirects follow, before a pipe, moved after those redirects. The
    whitespace before the redirects stays in front of them, so no redirect joins the word before the operator."""
    return HEREDOC_THEN_REDIRECTS.sub(_move_redirects, text)


def _move_redirects(match):
    operator, redirects = match.group(1), match.group(2)
    stripped = redirects.lstrip()
    leading = redirects[: len(redirects) - len(stripped)]
    return f"{leading}{stripped} {operator}"


# `$NAME` and `${NAME}`.
VARIABLE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")


# A variable not escaped with a backslash (`"\$D"` stays literal).
KNOWN_VARIABLE = re.compile(r"(?<!\\)" + VARIABLE.pattern)


class Call(NamedTuple):
    name: str
    argv: tuple
    raw: tuple
    redirects: tuple
    stdin_texts: tuple
    assignments: tuple
    piped_in: bool
    piped_out: bool
    substitution: str
    handed_by: str
    kind: str
    fed_texts: tuple = ()
    # True when text reaches the call's stdin from outside its statement: a function or substitution a pipe feeds, a
    # script whose shell is fed, a coprocess, a command `find -exec` runs, a shell whose own stdin `exec` moved.
    fed_from_outside: bool = False
    # The name of the function whose body holds the call, "" outside one.
    in_function: str = ""

    @property
    def args(self):
        return self.argv[1:]

    @property
    def input_texts(self):
        """Every text known to reach the call's stdin: its heredocs and here-strings, and literal piped output."""
        return self.stdin_texts + self.fed_texts

    @property
    def has_heredoc_input(self):
        return any(operator in ("<<", "<<-", "<<<") for operator, _target in self.redirects)

    @property
    def is_fed(self):
        """True when text the command itself writes or makes reaches the call's stdin. A plain `< file` is a file, like
        a script file."""
        if self.piped_in or self.fed_from_outside or self.input_texts:
            return True
        return any(_feeds_text(*pair) for pair in self.redirects)

    @property
    def reads_stdin_redirect(self):
        return any(operator == "<" for operator, _target in self.redirects)


def _feeds_text(operator, target):
    if operator == "<&":
        # `<&-` closes stdin.
        return target != "-"
    if operator.startswith("<<"):
        return True
    return operator.startswith("<") and is_input_operand(target)


class Reading(NamedTuple):
    calls: tuple
    write_targets: tuple
    unreadable: str
    # (name, value) as written, for each word a `for` loop gives its variable; the value is "" for a loop over "$@".
    loop_values: tuple = ()

    def values_of(self, name):
        """Every value the command gives the variable `name`, as written."""
        return [value for given, value in (*_assigned_values(self.calls), *self.loop_values) if given == name]


def read_calls(text, outer_fed=False):
    """Every call `text` runs, the target of every write redirect, and why it cannot be read ("" when it can).

    A word split by a backslash-newline is read both ways. Each plain value the command assigns a variable is read
    too: the text is read again with the variable replaced by that value, and once more with every variable replaced
    by its last value, and each call that differs from every call of the first reading is added as handed on by `$`.
    A value only adds calls, so a variable never makes a command read safer than it reads unexpanded. The command is
    unreadable when a variant cannot be read, when there are too many to read, or when a program's name comes from a
    variable the command gives no plain value.

    Where lines were split, the grammar's own reading adds its calls too, so splitting never lets a command through.
    `outer_fed` is True for a text whose shell gets input from the command around it."""
    reading = _read_one_way(text, outer_fed)
    if not bash_ast.lines_were_split():
        return reading
    with bash_ast.lines_unsplit():
        unsplit = _read_one_way(text, outer_fed)
    calls = reading.calls + tuple(call for call in unsplit.calls if call not in reading.calls)
    targets = reading.write_targets
    targets += tuple(target for target in unsplit.write_targets if target not in targets)
    return Reading(calls, targets, reading.unreadable or unsplit.unreadable, reading.loop_values)


def _read_one_way(text, outer_fed):
    text = bash_known_values.arrays_written_out(bash_ast.read_command(text))
    reader = _CallReader()
    reader.read_text(text, depth=0, handed_by="", outer_fed=outer_fed)
    joined = MIDWORD_CONTINUATION.sub("", text)
    if joined != text:
        reader.read_text(joined, depth=0, handed_by="", outer_fed=outer_fed)
    if not reader.unreadable:
        _add_expanded_readings(reader, text, outer_fed)
    if not reader.unreadable and any(_unresolved_program(call, reader.calls) for call in reader.calls):
        reader.unreadable = UNREADABLE_VARIABLE
    return Reading(tuple(reader.calls), tuple(reader.write_targets), reader.unreadable, tuple(reader.loop_values))


def _add_expanded_readings(reader, text, outer_fed):
    seen = {_call_key(call) for call in reader.calls}
    variants = _variable_variants(text, reader.calls)
    if len(variants) > MAX_VARIANTS:
        reader.unreadable = UNREADABLE_VARIABLE
        return
    for variant in variants:
        extra = _CallReader()
        extra.read_text(variant, depth=0, handed_by="", outer_fed=outer_fed)
        if extra.unreadable:
            reader.unreadable = UNREADABLE_VARIABLE
            return
        for call in extra.calls:
            if _call_key(call) not in seen:
                seen.add(_call_key(call))
                reader.calls.append(call._replace(handed_by="$"))
        reader.write_targets.extend(target for target in extra.write_targets if target not in reader.write_targets)


def _call_key(call):
    return call.argv, call.redirects, call.input_texts


def _variable_variants(text, calls):
    """`text` with one variable replaced by one of the plain values the calls assign it, for each such pair the text
    uses (`$NAME`, `${NAME}`, zsh's `${=NAME}`), then with every variable replaced by its last value at once."""
    variants = []
    pairs = _assigned_values(calls)
    for name, value in pairs:
        if _is_plain(value):
            _add_variant(variants, text, {name: value})
    _add_variant(variants, text, _last_values(pairs))
    return variants


def _add_variant(variants, text, values):
    variant = text
    for name, value in values.items():
        variant = _variable_pattern(name).sub(lambda _match, value=value: value, variant)
    if variant != text and variant not in variants:
        variants.append(variant)


def _variable_pattern(name):
    return re.compile(rf"\$(?:\{{=?{name}\}}|{name}(?![A-Za-z0-9_]))")


def _is_plain(value):
    return "$" not in value and "`" not in value


def _last_values(pairs):
    """{name: value} with each name's last assigned value, a value built from other variables (`b=$a`) resolved."""
    values = dict(pairs)
    for _round in range(4):
        for name, value in values.items():
            for other, other_value in values.items():
                if other != name and _is_plain(other_value):
                    value = _variable_pattern(other).sub(lambda _match, v=other_value: v, value)
            values[name] = value
    return {name: value for name, value in values.items() if _is_plain(value)}


def _assigned_values(calls):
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


def _unresolved_program(call, calls):
    """True when the program a call runs comes from a variable the command gives no plain value (`$EDITOR`, `$1`,
    `${c:-x}`, a `for` or `read` variable), so no reading shows what it runs."""
    if call.handed_by == "$" or not call.argv or not re.search(r"[$`]", call.argv[0]):
        return False
    assigned = {name for name, value in _assigned_values(calls)}
    words = re.fullmatch(r"(?:\$(?:\{=?([A-Za-z_]\w*)\}|([A-Za-z_]\w*)))+", call.argv[0])
    if words is None:
        return True
    names = re.findall(r"\$\{?=?([A-Za-z_]\w*)", call.argv[0])
    return any(name not in assigned for name in names)


class _CallReader:
    def __init__(self):
        self.calls = []
        self.write_targets = []
        self.loop_values = []
        self.stdin_moved = False
        self.unreadable = ""

    def read_text(self, text, depth, handed_by, outer_fed):
        if depth > MAX_DEPTH:
            self.unreadable = self.unreadable or UNREADABLE_DEPTH
            return
        parsed = bash_ast.read_command(text)
        if parsed.unreadable_reason == bash_ast.UNREADABLE_SYNTAX:
            parsed = bash_ast.read_command(redirects_before_heredoc(text))
        if not parsed.readable:
            self.unreadable = self.unreadable or parsed.unreadable_reason
            return
        unread_scripts, unreadable = _unread_parts(parsed)
        if unreadable:
            self.unreadable = self.unreadable or UNREADABLE_SKIPPED
            return
        self.read_statements(parsed, depth, handed_by, outer_fed)
        self.write_targets.extend(redirect_write_targets(parsed.root))
        self.loop_values.extend(_loop_values(parsed.root))
        for script in unread_scripts:
            self.read_text(script, depth + 1, handed_by="", outer_fed=outer_fed)

    def read_statements(self, parsed, depth, handed_by, outer_fed):
        known = {} if depth or handed_by else bash_known_values.known_values(parsed)
        calls = {}
        for statement in parsed.statements:
            call = _statement_call(parsed, statement, handed_by)
            if call is not None:
                calls[statement.index] = _expanded(call, _known_at(known, statement.span.start))
        fed = _fed_statements(parsed)
        produced = _process_substitution_texts(parsed, calls)
        self.stdin_moved = self.stdin_moved or any(_moves_own_stdin(call) for call in calls.values())
        with_input = {index: _with_input(call, fed.get(index)) for index, call in calls.items()}
        functions = _functions(parsed)
        fed_places = _fed_places(parsed, with_input, functions, every_function=depth > 0 or outer_fed)
        for index, call in with_input.items():
            call = call._replace(
                fed_texts=call.fed_texts + tuple(produced.get(index, ())),
                fed_from_outside=outer_fed or self.stdin_moved or index in fed_places,
                in_function=_function_around(parsed, index, functions),
            )
            self.add(call, depth)
            output = _literal_output(call)
            following = bash_ast.next_in_pipeline(parsed, index)
            if following is None or not output:
                continue
            for receiver in (following.index, *_group_members(parsed, following.index)):
                produced[receiver] = produced.get(receiver, ()) + output

    def add(self, call, depth):
        self.calls.append(call)
        for inner in _handed_calls(call):
            self.add(inner, depth)
        for script in _shell_scripts(call):
            self.read_text(script, depth + 1, call.name, outer_fed=call.is_fed or call.name == "coproc")


def _loop_values(root):
    for node in _walk(root):
        if node.kind != "for_statement":
            continue
        name = next((child.text for child in node.children if child.field == "variable"), "")
        values = [child.text for child in node.children if child.field == "value"]
        yield from ((name, value) for value in values or [""])


def _moves_own_stdin(call):
    """True for an `exec` with redirects alone that feeds text to every command after it. A digit is the descriptor in
    `exec 0<<<text`."""
    words = [word for word in call.argv if not word.isdigit()]
    return words[-1:] == ["exec"] and set(words) <= {"exec", "command", "builtin"} and call.is_fed


def _fed_places(parsed, calls, functions, every_function):
    """The index of each statement in a substitution whose holder is fed, or in the body of a function that a fed call
    names. With `every_function`, a function's caller may stand outside this text, so each body counts as fed."""
    every_function = every_function or len(functions) > MAX_FUNCTIONS
    fed = {index for index, call in calls.items() if call.is_fed}
    places = set()
    statements_in = {}
    for statement in parsed.statements:
        for number in {entry[2] for entry in statement.compound}:
            statements_in.setdefault(number, set()).add(statement.index)
    while True:
        fed_words = [word for index in fed | places if index in calls for word in calls[index].argv]
        # `eval 'f now'` names the function inside a word.
        words = {part for word in fed_words for part in word.split()}
        found = set()
        for number, compound in enumerate(parsed.compounds):
            if compound.kind == "function_definition":
                name, holds_input = functions.get(compound.span.start, ("", True))
                is_fed = every_function or holds_input or name in words
            elif compound.kind in ("command_substitution", "process_substitution") and compound.first >= 0:
                is_fed = _owner_of(parsed, compound.span, compound.first) in fed | places
            else:
                continue
            if is_fed:
                found |= statements_in.get(number, set())
        if found <= places:
            return places
        places |= found


def _functions(parsed):
    """{offset: (name, True when the definition holds its input)} of each function the text defines."""
    char = _offset_converter(parsed.text)
    functions = {}
    for node in _walk(parsed.root):
        if node.kind != "function_definition":
            continue
        holds_input = any(child.field == "redirect" and child.text.startswith("<") for child in node.children)
        name = next((child.text for child in node.children if child.field == "name"), "")
        functions[char(node.start)] = (name, holds_input or not name)
    return functions


def _function_around(parsed, index, functions):
    """The name of the innermost function whose body holds the statement at `index`, "" outside one."""
    for kind, _part, number in reversed(parsed.statements[index].compound):
        if kind == "function_definition":
            return functions.get(parsed.compounds[number].span.start, ("", True))[0]
    return ""


def _expanded(call, known):
    """`call` with each known variable replaced by its value in every word that holds no single quote."""
    if not known or len(call.raw) != len(call.argv):
        return call
    argv = tuple(
        word if "'" in raw else _expand_known(word, known) for word, raw in zip(call.argv, call.raw, strict=True)
    )
    if argv == call.argv:
        return call
    return call._replace(name=command_name(argv[0]), argv=argv)


def _known_at(known, offset):
    return {name: value for name, (value, start, end) in known.items() if start <= offset < end}


def _expand_known(word, known):
    return KNOWN_VARIABLE.sub(lambda match: known.get(match.group(1) or match.group(2), match.group(0)), word)


def _unread_parts(parsed):
    """(texts to read on their own, True when a call is left that cannot be read) for the calls and assignments
    bash_ast gave no statement: each assignment of an assignment list (`a=1 b=$(cmd)`) or of a C-style `for` header,
    a group or subshell given to a command (`time (cmd) <<EOF`, read with the command's redirects) and a substitution
    bash_ast did not walk (`(( n = $(cmd) ))`) is read as its own text. Any other makes the command unreadable: the
    gate cannot judge what it does not read."""
    scripts = []
    for node, ancestors in _walk_with_ancestors(parsed.root, ()):
        if node.kind not in CALL_NODE_KINDS or (node.start, node.end) in parsed.node_statements:
            continue
        parent = ancestors[-1].kind if ancestors else ""
        if node.kind == "variable_assignment" and parent in ("command", "declaration_command"):
            continue
        script = _readable_holder(node, ancestors)
        if script is None:
            return [], True
        if script not in scripts:
            scripts.append(script)
    return scripts, False


def _readable_holder(node, ancestors):
    chain = (*ancestors, node)
    if node.kind == "variable_assignment" and any(a.kind == "c_style_for_statement" for a in ancestors):
        return node.text
    for index in range(len(chain) - 2, -1, -1):
        holder = chain[index]
        if holder.kind == "variable_assignments":
            return chain[index + 1].text
        if holder.kind in ("subshell", "compound_statement") and index and chain[index - 1].kind == "command":
            return _with_outer_redirects(holder.text, chain[: index - 1])
        if holder.kind in ("command_substitution", "process_substitution"):
            return _substitution_inner_text(holder.text)
    return None


def _with_outer_redirects(text, outer):
    """`text` followed by the redirects of the statement that holds it, so the group read alone keeps its input."""
    if not outer or outer[-1].kind != "redirected_statement":
        return text
    redirects = [child.text for child in outer[-1].children if child.field == "redirect"]
    return " ".join([text, *redirects])


def _substitution_inner_text(text):
    """The command text inside `$(...)`, `` `...` ``, `<(...)` or `>(...)`."""
    if text.startswith("`"):
        return text[1:-1]
    return text[2:-1]


def _walk_with_ancestors(node, ancestors):
    yield node, ancestors
    for child in node.children:
        yield from _walk_with_ancestors(child, (*ancestors, node))


def _group_members(parsed, first):
    """The other statements of a group or subshell whose first statement `first` a pipe feeds: each may read the
    piped input."""
    for compound in parsed.compounds:
        kind, _span, _values, start, last = compound[0], compound[1], compound[2], compound[3], compound[4]
        if kind not in ("command_substitution", "process_substitution") and start == first:
            return tuple(range(first + 1, last + 1))
    return ()


def _process_substitution_texts(parsed, calls):
    """{statement index: texts} that literal output reaches through a process substitution: from `<(printf ...)`
    to the command that holds it, and from a command into its `>(...)`."""
    texts = {}
    for compound in parsed.compounds:
        kind, span, first, last = compound[0], compound[1], compound[3], compound[4]
        if kind != "process_substitution" or first < 0:
            continue
        owner = _owner_of(parsed, span, first)
        if owner is None or owner not in calls:
            continue
        if parsed.text[span.start : span.start + 1] == "<":
            inner = tuple(
                text for index in range(first, last + 1) if index in calls for text in _literal_output(calls[index])
            )
            texts[owner] = texts.get(owner, ()) + inner
        else:
            texts[first] = texts.get(first, ()) + _literal_output(calls[owner])
    return texts


def _owner_of(parsed, span, first):
    owners = [
        statement
        for statement in parsed.statements[:first]
        if statement.span.start <= span.start and span.end <= statement.span.end
    ]
    return max(owners, key=lambda statement: statement.span.start).index if owners else None


def _fed_statements(parsed):
    """{statement index: (redirects, stdin texts, piped in)} for each statement inside a pipeline, group or subshell
    that a redirect or a pipe feeds as a whole: `echo hi | cat < .env`, `(bash) <<EOF`, `printf x | ( :; bash )`."""
    char = _offset_converter(parsed.text)
    fed = {}

    def feed(indexes, redirects=(), texts=(), piped=False):
        for index in indexes:
            old = fed.get(index, ((), (), False))
            fed[index] = (old[0] + redirects, old[1] + texts, old[2] or piped)

    for body, redirects, texts in _redirected_groups(parsed.root):
        low, high = char(body.start), char(body.end)
        inside = [s.index for s in parsed.statements if low <= s.span.start and s.span.end <= high]
        feed(inside, redirects, texts)
    for body in _piped_bodies(parsed.root):
        low, high = char(body.start), char(body.end)
        feed([s.index for s in parsed.statements if low <= s.span.start and s.span.end <= high], piped=True)
    for statement in parsed.statements:
        if bash_ast.is_piped(statement):
            feed(_group_members(parsed, statement.index), piped=True)
    return fed


def _piped_bodies(root):
    """Each group, loop or other compound a pipe feeds whole."""
    for node in _walk(root):
        if node.kind != "pipeline":
            continue
        for child in node.children[1:]:
            if child.kind not in CALL_NODE_KINDS and child.kind != "comment":
                yield child


def _redirected_groups(root):
    """(body, `<` redirects, stdin texts) for each group, subshell or pipeline a redirect feeds as a whole."""
    for node in _walk(root):
        if node.kind != "redirected_statement":
            continue
        body = next((child for child in node.children if child.field == "body"), None)
        if body is None or body.kind in CALL_NODE_KINDS or body.kind == "list":
            continue
        redirects, texts = _input_redirects(node)
        if redirects or texts:
            yield body, redirects, texts


def _input_redirects(node):
    """(the `<` redirects, the heredoc and here-string texts) a redirected statement gives its body."""
    redirects = []
    texts = []
    for child in node.children:
        if child.kind not in ("redirect", "heredoc"):
            continue
        if child.kind == "heredoc":
            texts.extend(part.text for part in child.children if part.kind == "heredoc_body")
            continue
        if not child.children:
            continue
        # After a compound, a here-string's word carries no field.
        destination = next((part for part in child.children if part.field == "destination"), child.children[-1])
        operator = child.text[: len(child.text) - len(destination.text)].strip()
        target = bash_ast.unquote_word(destination)
        if operator.endswith("<<<"):
            texts.append(target)
        elif operator.endswith("<") and not operator.endswith("<<"):
            redirects.append(("<", target))
    return tuple(redirects), tuple(texts)


def _with_input(call, fed):
    """`call` with the input its group gets."""
    if fed is None:
        return call
    redirects, texts, piped = fed
    return call._replace(
        redirects=call.redirects + redirects,
        stdin_texts=call.stdin_texts + texts,
        piped_in=call.piped_in or piped,
    )


def _literal_output(call):
    """What `call` writes when its words say it: an echo or printf (read both with and without backslash escapes, as
    zsh and bash differ), or a cat of its stdin."""
    if call.substitution in ("$(", "`"):
        return ()
    name, args = call.name, list(call.args)
    while name in ("command", "builtin") and args:
        name, args = command_name(args[0]), args[1:]
    if name == "echo":
        while args and re.match(r"^-[neE]+$", args[0]):
            args.pop(0)
        text = " ".join(args)
    elif name == "printf":
        if args[:1] == ["--"]:
            args.pop(0)
        if not args:
            return ()
        text = _render_printf(args[0], args[1:])
    elif name == "cat" and all(word.startswith("-") for word in args):
        return call.input_texts
    else:
        return ()
    decoded = decode_ansi_c(text)
    return (text,) if decoded == text else (text, decoded)


PRINTF_DIRECTIVE = re.compile(r"%[-+ #0-9.]*[sbdiouxXcfgeE]")


def _render_printf(form, values, rounds=16):
    """The text `printf form values...` prints: the form repeats until the values run out."""
    form = form.replace("%%", "\x00")
    if not PRINTF_DIRECTIVE.search(form):
        return form.replace("\x00", "%")
    remaining = list(values)
    pieces = []
    for _round in range(rounds):
        pieces.append(PRINTF_DIRECTIVE.sub(lambda _match: remaining.pop(0) if remaining else "", form))
        if not remaining:
            break
    return "".join(pieces).replace("\x00", "%")


def _statement_call(parsed, statement, handed_by):
    words = statement.words
    if not words and not statement.assignments and not statement.redirects:
        return None
    pipeline_next = bash_ast.next_in_pipeline(parsed, statement.index) if words else None
    stdin_texts = tuple(h.body for h in statement.heredocs) + tuple(
        target for operator, target in statement.redirect_pairs if operator == "<<<"
    )
    process_input = any(word.startswith("<(") for word in words[1:]) or any(
        operator == "<" and target.startswith("<(") for operator, target in statement.redirect_pairs
    )
    return Call(
        name=command_name(words[0]) if words else "",
        argv=tuple(words),
        raw=tuple(statement.raw_words),
        redirects=tuple(statement.redirect_pairs),
        stdin_texts=stdin_texts,
        assignments=tuple((a.name, a.value) for a in statement.assignments),
        piped_in=bash_ast.is_piped(statement) or process_input or _substitution_kind(parsed, statement) == ">(",
        piped_out=pipeline_next is not None,
        substitution=_substitution_kind(parsed, statement),
        handed_by=handed_by,
        kind=statement.kind,
    )


def _substitution_kind(parsed, statement):
    """`$(`, a backtick or `<(` for the innermost substitution the statement sits in; "" outside one."""
    for kind, _part, number in reversed(statement.compound):
        if kind == "command_substitution":
            start = parsed.compounds[number].span.start
            return "`" if parsed.text[start : start + 1] == "`" else "$("
        if kind == "process_substitution":
            start = parsed.compounds[number].span.start
            return ">(" if parsed.text[start : start + 1] == ">" else "<("
    return ""


def _inner(call, argv, handed_by=None, keep_stdin=True):
    """A call that `call` hands on: same pipes and redirects, the given argv without assignments before it."""
    while argv and re.match(r"[A-Za-z_]\w*=", argv[0]):
        argv = argv[1:]
    if not argv:
        return None
    is_tail = len(call.raw) == len(call.argv) and call.argv[-len(argv) :] == tuple(argv)
    raw = call.raw[-len(argv) :] if is_tail else argv
    gets_stdin = keep_stdin or call.name != "xargs"
    return call._replace(
        name=command_name(argv[0]),
        argv=tuple(argv),
        raw=tuple(raw),
        assignments=(),
        handed_by=handed_by or call.name,
        redirects=call.redirects if keep_stdin else (),
        stdin_texts=call.stdin_texts if keep_stdin else (),
        kind="command",
        fed_texts=call.fed_texts if keep_stdin else (),
        piped_in=call.piped_in and gets_stdin,
        fed_from_outside=call.is_fed and gets_stdin,
    )


def _handed_calls(call):
    """The calls a wrapper, xargs or find -exec runs on `call`'s behalf."""
    if call.kind == "declaration" or not call.argv:
        return []
    if call.name == "find":
        return _find_exec_calls(call)
    if call.name == "xargs":
        command = xargs_command(call.args)
        return [_inner(call, command, keep_stdin=xargs_reads_a_file(call.args))] if command else []
    inner = _inner(call, prefixed_command(call.name, call.args))
    return [inner] if inner else []


def _find_exec_calls(call):
    calls = []
    args = list(call.args)
    index = 0
    while index < len(args):
        if args[index] in FIND_EXEC_ACTIONS:
            end = index + 1
            while end < len(args) and args[end] not in (";", "+"):
                end += 1
            inner = _inner(call, args[index + 1 : end], keep_stdin=False)
            if inner is not None:
                calls.append(inner)
            index = end
        index += 1
    return calls


def _shell_scripts(call):
    """The command strings `call` hands to a shell: `sh -c`, `eval`, `su -c`, `env -S`, `watch`, `flock -c`,
    `ssh host cmd`, and a heredoc or here-string fed to a shell that reads no script file."""
    name = call.name
    args = call.args
    if call.kind == "declaration":
        return []
    if name in SHELLS:
        return _shell_strings(call)
    if name in COMMAND_OPTION_RUNNERS:
        return option_value(args, ("-c", "--command"))
    if name == "env":
        return list(env_split(args)[1])
    if name in ("coproc", "alias", "parallel"):
        return written_scripts(name, args)
    if name == "git":
        return git_alias_scripts(args)
    if name in ("eval", "watch"):
        rest = args[first_operand_index(args, WATCH_VALUE_OPTIONS) :] if name == "watch" else args
        return [" ".join(rest)] if rest else []
    if name == "ssh":
        remote = args[first_operand_index(args, SSH_VALUE_OPTIONS) + 1 :]
        # ssh reads options after the host too (`ssh host -T`).
        remote = remote[first_operand_index(remote, SSH_VALUE_OPTIONS) :]
        return [" ".join(remote)] if remote else list(call.input_texts)
    return []


def names_own_command(call):
    """True when the words of a wrapper or launcher name the command it runs, so its input is that command's."""
    unfed = call._replace(stdin_texts=(), fed_texts=())
    return bool(_handed_calls(unfed) or _shell_scripts(unfed))


def _shell_strings(call):
    args = call.args
    if runs_command_string(args):
        _options, start = shell_options(args)
        return [args[start]] if start < len(args) else []
    if reads_stdin_script(args):
        return list(call.input_texts)
    return []
