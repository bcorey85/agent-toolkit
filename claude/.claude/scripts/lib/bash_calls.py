"""Every program a Bash command runs, read through bash_ast.

`read_calls(text)` gives each simple command as a `Call`, plus each command a wrapper hands on (`timeout 5 git push`,
`env X=1 rm`, `sudo ls`, `xargs rm`, `find -exec rm {} ;`) and each command string a shell runs (`sh -c '...'`,
`eval ...`, `su -c`, `ssh host '...'`, a heredoc or here-string fed to a shell), each parsed in turn. Text inside
quotes, heredoc bodies and comments is never a call unless a shell runs it.
"""

import os
import re
from typing import NamedTuple

import bash_ast
import bash_known_values
from bash_ast_nodes import _offset_converter, _walk
from bash_ast_words import decode_ansi_c
from command_words import redirection_writes_file
from launched_command import SHELL_INTERPRETERS

SHELLS = frozenset(SHELL_INTERPRETERS | {"csh", "tcsh", "fish"})
STDIN_OPERANDS = frozenset({"-", "/dev/stdin", "/dev/fd/0", "/proc/self/fd/0"})
MAX_DEPTH = 4
UNREADABLE_DEPTH = "nested-too-deep"
UNREADABLE_SKIPPED = "call-not-read"
UNREADABLE_VARIABLE = "variable-not-read"
MAX_VARIANTS = 16
# The tree nodes that run or assign something; each must come back from bash_ast as a statement.
CALL_NODE_KINDS = frozenset({"command", "declaration_command", "test_command", "unset_command", "variable_assignment"})
DECLARATION_NAMES = frozenset({"export", "local", "declare", "typeset", "readonly"})
# A backslash-newline inside a word: the shell drops both, joining the two halves into one word.
MIDWORD_CONTINUATION = re.compile(r"(?<=[^\s\\])\\\r?\n(?=\S)")

REDIRECT_OPERATOR = re.compile(r"^\s*(?:\d+|&)?(<<<|<<-?|&>>|&>|>>|>\||>&|<&|<>|<|>)")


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
    def reads_stdin_redirect(self):
        return any(operator == "<" for operator, _target in self.redirects)


class Reading(NamedTuple):
    calls: tuple
    write_targets: tuple
    unreadable: str


def command_name(word):
    """The program a command word names: its basename, lower-cased, without `.exe`. zsh runs `=name` as the path of
    `name`."""
    word = word.lstrip("=") or word
    name = os.path.basename(word.rstrip("/")) or word
    name = name.lower()
    return name[:-4] if name.endswith(".exe") else name


def read_calls(text):
    """Every call `text` runs, the target of every write redirect, and why it cannot be read ("" when it can).

    A word split by a backslash-newline is read both ways. Each plain value the command assigns a variable is read
    too: the text is read again with the variable replaced by that value, and once more with every variable replaced
    by its last value, and each call that differs from every call of the first reading is added as handed on by `$`.
    A value only adds calls, so a variable never makes a command read safer than it reads unexpanded. The command is
    unreadable when a variant cannot be read, when there are too many to read, or when a program's name comes from a
    variable the command gives no plain value."""
    reader = _CallReader()
    reader.read_text(text, depth=0, handed_by="")
    joined = MIDWORD_CONTINUATION.sub("", text)
    if joined != text:
        reader.read_text(joined, depth=0, handed_by="")
    if not reader.unreadable:
        _add_expanded_readings(reader, text)
    if not reader.unreadable and any(_unresolved_program(call, reader.calls) for call in reader.calls):
        reader.unreadable = UNREADABLE_VARIABLE
    return Reading(tuple(reader.calls), tuple(reader.write_targets), reader.unreadable)


def _add_expanded_readings(reader, text):
    seen = {_call_key(call) for call in reader.calls}
    variants = _variable_variants(text, reader.calls)
    if len(variants) > MAX_VARIANTS:
        reader.unreadable = UNREADABLE_VARIABLE
        return
    for variant in variants:
        extra = _CallReader()
        extra.read_text(variant, depth=0, handed_by="")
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
        self.unreadable = ""

    def read_text(self, text, depth, handed_by):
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
        self.read_statements(parsed, depth, handed_by)
        self.write_targets.extend(_write_targets(parsed.root))
        for script in unread_scripts:
            self.read_text(script, depth + 1, handed_by="")

    def read_statements(self, parsed, depth, handed_by):
        known = {} if depth or handed_by else bash_known_values.known_values(parsed)
        calls = {}
        for statement in parsed.statements:
            call = _statement_call(parsed, statement, handed_by)
            if call is not None:
                calls[statement.index] = _expanded(call, _known_at(known, statement.span.start))
        fed = _fed_statements(parsed)
        produced = _process_substitution_texts(parsed, calls)
        for index, call in calls.items():
            call = _with_input(call, fed.get(index), produced.get(index, ()))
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
            self.read_text(script, depth + 1, handed_by=call.name)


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
        if child.field != "redirect":
            continue
        if child.kind == "heredoc":
            texts.extend(part.text for part in child.children if part.kind == "heredoc_body")
            continue
        destination = next((part for part in child.children if part.field == "destination"), None)
        if destination is None:
            continue
        operator = child.text[: len(child.text) - len(destination.text)].strip()
        target = bash_ast.unquote_word(destination)
        if operator.endswith("<<<"):
            texts.append(target)
        elif operator.endswith("<") and not operator.endswith("<<"):
            redirects.append(("<", target))
    return tuple(redirects), tuple(texts)


def _with_input(call, fed, produced):
    """`call` with the input its group gets (`fed`) and the literal text piped or substituted into it (`produced`)."""
    if fed is None and not produced:
        return call
    redirects, texts, piped = fed or ((), (), False)
    return call._replace(
        redirects=call.redirects + redirects,
        stdin_texts=call.stdin_texts + texts,
        fed_texts=call.fed_texts + tuple(produced),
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


def _write_targets(root):
    """The destination of every write redirect in the tree, on any statement or compound, unquoted."""
    targets = []
    for node in bash_ast._walk(root):
        if node.kind not in ("redirect", "file_redirect"):
            continue
        destination = next((child for child in node.children if child.field == "destination"), None)
        if destination is None:
            continue
        prefix = node.text[: max(0, len(node.text) - len(destination.text))]
        redirect = REDIRECT_OPERATOR.match(prefix + destination.text)
        if redirect is None or prefix.rstrip().endswith("<"):
            continue
        if redirection_writes_file(redirect.group(1), destination.text):
            targets.append(bash_ast.unquote_word(destination))
    return targets


def _inner(call, argv, handed_by=None, keep_stdin=True):
    """A call that `call` hands on: same pipes and redirects, the given argv."""
    if not argv:
        return None
    raw = call.raw[len(call.raw) - len(argv) :] if len(call.raw) == len(call.argv) else tuple(argv)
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
    )


def split_cluster(word, value_letters):
    """(the flag letters of short option word `word` before its first value-taking letter, that letter or "", the
    value written after it in the same word). `-vs9` gives ("v", "s", "9") when `s` takes a value."""
    letters = word[1:]
    for index, letter in enumerate(letters):
        if letter in value_letters:
            return letters[:index], letter, letters[index + 1 :]
    return letters, "", ""


def short_value_letters(value_options):
    return "".join(option[1] for option in value_options if len(option) == 2 and option[0] == "-")


def first_operand_index(args, value_options=()):
    """The index in `args` of the first operand: past every option and the value each option in `value_options` takes
    (`-n 5`, `--signal TERM`, `-vs 9`; `-n5` and `--signal=TERM` carry their own). A `--` ends the options."""
    letters = short_value_letters(value_options)
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--":
            return index + 1
        if not word.startswith("-") or word == "-":
            return index
        if word in value_options:
            index += 2
            continue
        if not word.startswith("--") and letters:
            _flags, letter, value = split_cluster(word, letters)
            if letter and not value:
                index += 2
                continue
        index += 1
    return index


ENV_VALUE_LETTERS = "SuC"


def _env_split(args):
    """The command `env [options] [NAME=value...] cmd` runs, and the strings an `env -S` splits."""
    index = 0
    while index < len(args):
        word = args[index]
        following = args[index + 1 :]
        if word in ("--unset", "--chdir"):
            index += 2
        elif word == "--split-string":
            return (), (" ".join(following),)
        elif word.startswith("--split-string="):
            return (), (" ".join([word.split("=", 1)[1], *following]),)
        elif word.startswith("-") and not word.startswith("--"):
            _flags, letter, value = split_cluster(word, ENV_VALUE_LETTERS)
            if letter == "S":
                return (), (" ".join([value, *following] if value else following),)
            index += 2 if letter and not value else 1
        elif word.startswith("-") or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", word):
            index += 1
        else:
            return args[index:], ()
    return (), ()


# Each program that runs the command written after its own options: the options that take a separate value, and how
# many operands come before the command (timeout's duration, chrt's priority, taskset's mask, flock's file).
PREFIX_RUNNERS = {
    "timeout": ({"-s", "--signal", "-k", "--kill-after"}, 1),
    "nice": ({"-n", "--adjustment"}, 0),
    "nohup": ((), 0),
    "time": ({"-f", "--format", "-o", "--output"}, 0),
    "builtin": ((), 0),
    "noglob": ((), 0),
    "exec": ({"-a"}, 0),
    "stdbuf": ({"-i", "-o", "-e", "--input", "--output", "--error"}, 0),
    "setsid": ((), 0),
    "ionice": ({"-c", "-n", "-p", "-P", "-u", "--class", "--classdata"}, 0),
    "chrt": ({"-T", "-P", "-D"}, 1),
    "taskset": ((), 1),
    "doas": ({"-u", "-C"}, 0),
    "sudo": (
        {
            "-u",
            "-g",
            "-h",
            "-p",
            "-r",
            "-t",
            "-C",
            "-D",
            "-R",
            "-T",
            "-U",
            "--user",
            "--group",
            "--host",
            "--prompt",
            "--role",
            "--type",
            "--close-from",
            "--chdir",
            "--chroot",
            "--command-timeout",
            "--other-user",
        },
        0,
    ),
    "flock": ({"-w", "--timeout", "-E", "--conflict-exit-code"}, 1),
    "systemd-run": (
        {
            "-p",
            "--property",
            "-E",
            "--setenv",
            "-u",
            "--unit",
            "--slice",
            "-M",
            "--machine",
            "-H",
            "--host",
            "--description",
            "--uid",
            "--gid",
            "--nice",
            "--working-directory",
            "-D",
            "--on-active",
            "--on-calendar",
            "--timer-property",
            "--path-property",
            "--socket-property",
        },
        0,
    ),
    "unbuffer": ((), 0),
    "caffeinate": ({"-t", "-w"}, 0),
    # zsh precommand modifiers, and `repeat N cmd`.
    "nocorrect": ((), 0),
    "-": ((), 0),
    "repeat": ((), 1),
}

# `watch -d` and `--differences` take an optional value written in the same word.
WATCH_VALUE_OPTIONS = {"-n", "--interval", "-q", "--equexit"}
COMMAND_OPTION_RUNNERS = frozenset({"su", "flock", "script"})
UV_RUN_VALUE_OPTIONS = {
    "--with",
    "--python",
    "-p",
    "--project",
    "--directory",
    "--env-file",
    "--group",
    "--extra",
    "--package",
    "--index",
    "--from",
}
# GNU xargs `-i`, `-e` and `-l` take an optional value written in the same word.
XARGS_VALUE_OPTIONS = {
    "-I",
    "-n",
    "-P",
    "-L",
    "-s",
    "-d",
    "-E",
    "-a",
    "--arg-file",
    "--delimiter",
    "--eof",
    "--replace",
    "--max-lines",
    "--max-args",
    "--max-procs",
    "--max-chars",
    "--process-slot-var",
}
FIND_EXEC_ACTIONS = frozenset({"-exec", "-execdir", "-ok", "-okdir"})
PARALLEL_VALUE_OPTIONS = {
    "-j",
    "-P",
    "--jobs",
    "-S",
    "--sshlogin",
    "--sshloginfile",
    "--slf",
    "-a",
    "--arg-file",
    "-d",
    "--delimiter",
    "-E",
    "-I",
    "-N",
    "-n",
    "-L",
    "-C",
    "--colsep",
    "--joblog",
    "--results",
    "--tmpdir",
    "--workdir",
    "--env",
    "--timeout",
    "--delay",
    "--retries",
    "--tagstring",
}
SSH_VALUE_OPTIONS = {
    "-b",
    "-B",
    "-c",
    "-D",
    "-E",
    "-e",
    "-F",
    "-I",
    "-i",
    "-J",
    "-L",
    "-l",
    "-m",
    "-O",
    "-o",
    "-p",
    "-Q",
    "-R",
    "-S",
    "-W",
    "-w",
}


def _handed_calls(call):
    """The calls a wrapper, xargs or find -exec runs on `call`'s behalf."""
    if call.kind == "declaration" or not call.argv:
        return []
    if call.name == "find":
        return _find_exec_calls(call)
    if call.name == "xargs":
        command = call.args[first_operand_index(call.args, XARGS_VALUE_OPTIONS) :]
        return [_inner(call, command, keep_stdin=False)] if command else []
    command = _prefixed_command(call.name, call.args)
    return [_inner(call, command)] if command else []


def _prefixed_command(name, args):
    """The command a prefix program (`timeout 5`, `env X=1`, `command`, `uv run`) runs, or () when it runs none."""
    if name == "command":
        start = first_operand_index(args)
        if any(word != "--" and ("v" in word or "V" in word) for word in args[:start]):
            return ()
        return args[start:]
    if name == "env":
        command, _strings = _env_split(args)
        return command
    if name == "uv" and args[:1] == ("run",):
        rest = args[1:]
        return rest[first_operand_index(rest, UV_RUN_VALUE_OPTIONS) :]
    if name not in PREFIX_RUNNERS:
        return ()
    if name in COMMAND_OPTION_RUNNERS and _option_value(args, ("-c", "--command")):
        return ()
    value_options, operands_before = PREFIX_RUNNERS[name]
    return args[first_operand_index(args, value_options) + operands_before :]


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
        return _option_value(args, ("-c", "--command"))
    if name == "env":
        return list(_env_split(args)[1])
    if name in ("coproc", "alias", "parallel"):
        return _written_scripts(name, args)
    if name == "git":
        return _git_alias_scripts(args)
    if name in ("eval", "watch"):
        rest = args[first_operand_index(args, WATCH_VALUE_OPTIONS) :] if name == "watch" else args
        return [" ".join(rest)] if rest else []
    if name == "ssh":
        remote = args[first_operand_index(args, SSH_VALUE_OPTIONS) + 1 :]
        return [" ".join(remote)] if remote else list(call.input_texts)
    return []


def _git_alias_scripts(args):
    """The shell command a `git -c alias.NAME='!cmd' NAME` runs."""
    configs = []
    index = 0
    while index < len(args) and args[index].startswith("-"):
        word = args[index]
        if word == "-c" and index + 1 < len(args):
            configs.append(args[index + 1])
            index += 1
        elif word.startswith("-c"):
            configs.append(word[2:])
        index += 1
    if index >= len(args):
        return []
    subcommand, rest = args[index], args[index + 1 :]
    for config in configs:
        key, _equals, value = config.partition("=")
        if key.lower() == f"alias.{subcommand}".lower() and value.startswith("!"):
            return [" ".join([value[1:], *rest])]
    return []


def _written_scripts(name, args):
    """The command text a `coproc`, an `alias` definition or a GNU `parallel` template holds."""
    if name == "coproc":
        # `coproc NAME { cmd; }` names the coprocess before its command.
        return [" ".join(args), " ".join(args[1:])] if len(args) > 1 else [" ".join(args)]
    if name == "alias":
        return [word.split("=", 1)[1] for word in args if "=" in word]
    rest = args[first_operand_index(args, PARALLEL_VALUE_OPTIONS) :]
    command = []
    for word in rest:
        if word.startswith(":::"):
            break
        command.append(word)
    return [" ".join(command)] if command else []


def _option_value(args, options):
    """The value of the first of `options` in `args`: the next word, the part after `=`, or for a short option the
    rest of its cluster (`-mc 'cmd'`, `-ccmd`)."""
    letters = short_value_letters(options)
    for index, word in enumerate(args):
        following = [args[index + 1]] if index + 1 < len(args) else []
        if word in options:
            return following
        for option in options:
            if option.startswith("--") and word.startswith(option + "="):
                return [word.split("=", 1)[1]]
        if word.startswith("-") and not word.startswith("--") and letters:
            _flags, letter, value = split_cluster(word, letters)
            if letter:
                return [value] if value else following
    return []


def shell_options(args):
    """(the option clusters a shell is started with, the index of its first operand). `-o name`, `+o name`, and
    bash's `-O name` and `+O name` take a value; `--rcfile`/`--init-file` take a path."""
    options = []
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--":
            return options, index + 1
        if word in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
            index += 2
            continue
        if (word.startswith("-") or word.startswith("+")) and len(word) > 1:
            options.append(word)
            index += 1
            continue
        return options, index
    return options, index


def runs_command_string(args):
    """True when a shell started with `args` runs a `-c` string."""
    options, _start = shell_options(args)
    return any(not word.startswith("--") and word.startswith("-") and "c" in word[1:] for word in options)


def reads_stdin_script(args):
    """True when a shell started with `args` reads its script from stdin: `-s`, no operand, `-`/`/dev/stdin`, or a
    process substitution `<(...)`."""
    options, start = shell_options(args)
    if any(not word.startswith("--") and word.startswith("-") and "s" in word[1:] for word in options):
        return True
    if runs_command_string(args):
        return False
    return start >= len(args) or args[start] in STDIN_OPERANDS or args[start].startswith("<(")


def _shell_strings(call):
    args = call.args
    if runs_command_string(args):
        _options, start = shell_options(args)
        return [args[start]] if start < len(args) else []
    if reads_stdin_script(args):
        return list(call.input_texts)
    return []
