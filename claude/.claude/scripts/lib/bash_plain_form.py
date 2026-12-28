"""The command written without the forms no rule can read through, for the gates to judge beside the command itself:
zsh expansion flags and glob qualifiers dropped, bare `==` words blanked, each word part that can be empty left out,
and each call of a function that runs its arguments replaced by that function's body, its positional parameters filled
with the call's own words.

A function is filled in only when what it runs can be told from the text alone. Anything else leaves the command as it
is, and its `"$@"` stays a program the gate cannot name."""

import functools
import re

import bash_ast
from bash_ast_forms import FLAG, GLOB_QUALIFIER, equals_blanked
from bash_ast_nodes import _offset_converter, _walk

TEXT_FLAGS = FLAG.decode()
QUALIFIER = GLOB_QUALIFIER.decode()
PLAIN_FORMS = (
    (re.compile(r"(?<!\\)\$\{\((?:" + TEXT_FLAGS + r")+\)([A-Za-z_]\w*)\}"), r"${\2}"),
    (re.compile(r"(?<![\\$])\$\{[=^]([A-Za-z_]\w*)\}"), r"${\1}"),
    (re.compile(r"(?<![\\$])\$[=^]([A-Za-z_]\w*)"), r"${\1}"),
    (re.compile(r"(\*[\w./*?-]*)\(" + QUALIFIER + r"\)(?=[\s;|&)<>]|\Z)"), r"\1"),
)
# A glob with `N` leaves no word at all when nothing matches, so the word after it can be the program.
NULL_GLOB = re.compile(r"[^\s;|&()<>]*\*[\w./*?-]*\((?=/*N)" + QUALIFIER + r"\)(?=[\s;|&)<>]|\Z)")
# What can leave no word, or nothing of one: such a glob, and an empty value under a form the gates read only now.
VANISHING = re.compile(
    r'"\$\{\([^)]*@[^)]*\)[A-Za-z_]\w*\}"|\$\{(?:\([^)]*\)|\^)[A-Za-z_]\w*\}|(?<![\\$])\$[=^][A-Za-z_]\w*|'
    + NULL_GLOB.pattern
)
# The grammar rejects `for x in ; do`, which a removed list word leaves.
EMPTIED_LIST = re.compile(r"(\bfor[ \t]+[A-Za-z_]\w*[ \t]+in)[ \t]*(?=[;\n])")
# The forms no command could be read with until now; `${=x}` was read before, so it is not one.
NEW_FORMS = re.compile(r"\$\{?\^|\$=|\$\{\(")
# A wrapper function is run from a place the text does not show, or its name is bound again.
REBINDERS = frozenset(
    {"alias", "unalias", "autoload", "unfunction", "disable", "enable", "hash", "trap", "eval", "source", "."}
)
REBINDING_TEXT = re.compile(
    r"\b(?:argv|IFS|functions|aliases|command_not_found_handler?|preexec|precmd|chpwd|periodic|zshexit|TRAP\w+)\b"
    r"|\bunset\s+-\w*f"
)
POSITIONAL = re.compile(r"\$(?:[@*]|\d|\{(?:[@*]|\d+)\})\Z")
# Any expansion of a positional parameter, the forms this module cannot fill included.
ANY_POSITIONAL = re.compile(r"\$(?:[@*\d]|\{[#!]?(?:[@*]|\d))")
# Text the shell passes on as one word however it expands the parameter that holds it.
PLAIN_WORD = re.compile(r"[\w./:@%+,=-]+\Z")
# A call word that is one word, and the same word, wherever it is written.
ONE_WORD = re.compile(r"""(?:[\w./:@%+,=~^-]+|'[^']*'|"(?:[^"$`\\]|\\.)*")\Z""")
DATA_PROGRAMS = frozenset({"echo", "printf"})
NUMBERED_POSITIONAL = re.compile(r"\$\{?\d")
MAX_FILLS = 40
MAX_LENGTH = 40000


class _UnfilledError(Exception):
    """The function's call cannot be written as the commands it runs."""


def plain_forms(text):
    for pattern, replacement in PLAIN_FORMS:
        text = pattern.sub(replacement, text)
    return text


def _spans(text, node):
    char = _offset_converter(text)
    return char(node.start), char(node.end)


def _definitions(parsed):
    """(name, the node to cut out, its body node, True when at the top level) per function definition."""
    found = []

    def visit(node, ancestors):
        if node.kind == "function_definition":
            name = next((c.text for c in node.children if c.field == "name"), "")
            body = next((c for c in node.children if c.field == "body"), None)
            outer = node
            above = ancestors
            if above and above[-1].kind == "redirected_statement":
                outer, above = above[-1], above[:-1]
            found.append((name, outer, body, [a.kind for a in above] == ["program"]))
        for child in node.children:
            visit(child, (*ancestors, node))

    visit(parsed.root, ())
    return found


def _inside(statement, span):
    return span[0] <= statement.span.start and statement.span.end <= span[1]


def _runs_arguments(statement, prefixed_command, command_name):
    """True when the statement's program is `"$@"`, behind any programs that run the command written after them."""
    words = statement.words
    while words and words[0] != "$@":
        words = prefixed_command(command_name(words[0]), words[1:])
    if not words:
        return False
    raw = statement.raw_words[len(statement.words) - len(words)]
    return raw in ('"$@"', "$@", '"${@}"')


def _shifts(parsed, body, statements):
    """(offset, count) for each `shift` the body runs once, in order. A `shift` anywhere else, or a change of the
    positional parameters by `set`, leaves their values unknown."""
    found = []
    for statement in statements:
        words = statement.words
        if not words:
            if any(a.name.isdigit() for a in statement.assignments):
                raise _UnfilledError
            continue
        if words[0] == "set" and not all(re.match(r"[-+][A-Za-z]+\Z|pipefail\Z", word) for word in words[1:]):
            raise _UnfilledError
        if words[0] != "shift":
            if "shift" in words:
                raise _UnfilledError
            continue
        direct = any(statement.span.start == _spans(parsed.text, child)[0] for child in body.children)
        plain = statement.operator in ("", ";", "\n") and not statement.background
        plain = plain and bash_ast.next_in_pipeline(parsed, statement.index) is None
        count = words[1] if len(words) == 2 else "1"
        if not (direct and plain and len(words) <= 2 and count.isdigit()):
            raise _UnfilledError
        found.append((statement.span.start, int(count)))
    return found


class _Filling:
    def __init__(self, parsed, body, words):
        statements = [s for s in parsed.statements if _inside(s, _spans(parsed.text, body))]
        self.text = parsed.text
        self.words = words
        self.shifts = _shifts(parsed, body, statements)
        self.data = [(s.span.start, s.span.end) for s in statements if s.words and s.words[0] in DATA_PROGRAMS]
        if sum(count for _at, count in self.shifts) > len(words):
            raise _UnfilledError
        by_place = self.shifts or NUMBERED_POSITIONAL.search(parsed.text[slice(*_spans(parsed.text, body))])
        if by_place and not all(ONE_WORD.match(word) for word in words):
            raise _UnfilledError
        # A call word is expanded before the body runs, so a value the body assigns is not the one it holds.
        assigned = [a.name for s in statements for a in s.assignments]
        assigned += [word.split("=", 1)[0] for s in statements for word in s.words[1:] if "=" in word]
        if any(re.search(rf"\$\{{?[=^]?{re.escape(name)}(?!\w)", word) for name in assigned for word in words):
            raise _UnfilledError

    def rest(self, offset):
        return self.words[sum(count for at, count in self.shifts if at < offset) :]

    def one(self, offset, token):
        number = token.strip("${}")
        rest = self.rest(offset)
        if number in ("@", "*"):
            return rest
        if number == "0" or (len(number) > 1 and not token.startswith("${")):
            raise _UnfilledError
        return rest[int(number) - 1 : int(number)]

    def kept(self, offset):
        """Leave a positional parameter as it is, which only an argument of `echo` or `printf` may do."""
        if not any(start <= offset < end for start, end in self.data):
            raise _UnfilledError

    def edits(self, node, quoted):
        """(start, end, replacement) for each positional parameter under `node`."""
        start, end = _spans(self.text, node)
        if node.kind == "heredoc":
            raise _UnfilledError
        if node.kind == "string" and re.fullmatch(r'"\$(?:@|\d|\{(?:@|\d+)\})"', node.text):
            values = self.one(start, node.text[1:-1])
            yield start, end, " ".join(values) or ("" if "@" in node.text else "''")
            return
        if node.kind in ("simple_expansion", "expansion") and POSITIONAL.match(node.text):
            values = self.one(start, node.text)
            plain = all(PLAIN_WORD.match(value) for value in values)
            # Unquoted, the shell splits the value again, so every word of the call must survive that unchanged.
            if not quoted and not all(PLAIN_WORD.match(word) for word in self.words):
                raise _UnfilledError
            if plain:
                yield start, end, " ".join(values)
            else:
                self.kept(start)
            return
        if node.kind in ("expansion", "simple_expansion") and ANY_POSITIONAL.match(node.text):
            raise _UnfilledError
        quoted = node.kind == "string" or (quoted and node.kind != "command_substitution")
        for child in node.children:
            yield from self.edits(child, quoted)


def _check_programs(parsed, body, filling, forwards):
    """Refuse a call whose word that `"$@"` runs as the program is not written out: a variable, a substitution,
    a pattern or a word that starts with `=`."""
    for statement in parsed.statements:
        if not _inside(statement, _spans(parsed.text, body)) or not forwards(statement):
            continue
        rest = filling.rest(statement.span.start)
        # `env` takes `=x` as an assignment and runs the word after it.
        if rest and re.search(r"[$`*?\[{]|^['\"]?=", rest[0]):
            raise _UnfilledError


def _filled_body(parsed, body, words, forwards):
    """The body of a `{ ...; }` function with its positional parameters filled from the call's `words`."""
    filling = _Filling(parsed, body, words)
    _check_programs(parsed, body, filling, forwards)
    edits = list(filling.edits(body, False))
    edits.extend((*_spans(parsed.text, node), "") for node in _walk(body) if node.kind == "comment")
    start, end = _spans(parsed.text, body)
    inner = parsed.text[start:end]
    for low, high, replacement in sorted(edits, reverse=True):
        inner = inner[: low - start] + replacement + inner[high - start :]
    return inner[1:-1].strip()


def _call_words(statement):
    """The call's argument words as written. A word the shell could split, drop or rebuild into another count of
    words is refused."""
    words = list(statement.raw_words[1:])
    for word in words:
        if re.search(r"(?<!\\)[{}]|\$[@*\d]", word):
            raise _UnfilledError
    return words


def _replaced(parsed, name, body, statement, direct, forwards):
    """The text with the call `statement` of the wrapper replaced by the wrapper's body, or under `direct` by the
    words its `"$@"` runs, so a pipe or substitution around the call reads them as it would with no wrapper."""
    if statement.raw_words[0] != name or statement.assignments or statement.kind != "command":
        raise _UnfilledError
    text = parsed.text
    char = _offset_converter(text)
    start = statement.name_start
    end = char(statement.word_nodes[-1].end)
    if any(r.span.start < end for r in statement.redirects):
        raise _UnfilledError
    words = _call_words(statement)
    inner = _filled_body(parsed, body, words, forwards)
    if direct:
        filling = _Filling(parsed, body, words)
        group = " ".join(filling.rest(_spans(text, body)[1]))
    elif statement.heredocs:
        if "\n" in inner:
            raise _UnfilledError
        group = "{ " + inner.rstrip(";") + "; }"
    else:
        group = "{ " + inner + "\n}"
    return text[:start] + group + text[end:]


def _wrappers(parsed, prefixed_command, command_name):
    """{name: (node to cut out, body)} for each function that runs its arguments."""
    definitions = _definitions(parsed)
    names = [name for name, *_rest in definitions]
    found = {}
    for name, outer, body, top_level in definitions:
        if body is None or body.kind != "compound_statement" or not body.text.startswith("{"):
            continue
        span = _spans(parsed.text, body)
        statements = [s for s in parsed.statements if _inside(s, span)]
        if not any(_runs_arguments(s, prefixed_command, command_name) for s in statements):
            continue
        if names.count(name) != 1 or not top_level or not re.fullmatch(r"[A-Za-z_][\w-]*", name):
            raise _UnfilledError
        if "<" in parsed.text[_spans(parsed.text, body)[1] : _spans(parsed.text, outer)[1]]:
            raise _UnfilledError
        # A positional kept as text is data only while these two are the builtins.
        if DATA_PROGRAMS.intersection(names):
            raise _UnfilledError
        found[name] = (outer, body)
    return found


def _check_bindings(parsed, wrappers, calls):
    if REBINDING_TEXT.search(parsed.text):
        raise _UnfilledError
    if any(call.name in REBINDERS for call in calls):
        raise _UnfilledError
    assigned = [a.value for statement in parsed.statements for a in statement.assignments]
    for name in wrappers:
        if any(re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", value) for value in assigned):
            raise _UnfilledError
        # A call that reaches the function through `time`, `command`, a string or another program is not filled.
        written = sum(1 for s in parsed.statements if s.words and s.words[0] == name)
        if sum(1 for call in calls if call.argv and call.argv[0] == name) > written:
            raise _UnfilledError


def _call_outside(parsed, wrappers):
    bodies = [_spans(parsed.text, body) for _outer, body in wrappers.values()]
    for statement in parsed.statements:
        if not statement.words or statement.words[0] not in wrappers:
            continue
        if not any(_inside(statement, span) for span in bodies):
            return statement
    return None


def _filled(text, calls, prefixed_command, command_name, direct):
    parsed = bash_ast.read_command(text)
    if not parsed.readable:
        raise _UnfilledError
    wrappers = _wrappers(parsed, prefixed_command, command_name)
    if not wrappers:
        return text
    _check_bindings(parsed, wrappers, calls)
    used = set()
    forwards = functools.partial(_runs_arguments, prefixed_command=prefixed_command, command_name=command_name)
    for _fill in range(MAX_FILLS):
        site = _call_outside(parsed, wrappers)
        if site is None:
            break
        name = site.words[0]
        outer, body = wrappers[name]
        if site.span.start < _spans(parsed.text, outer)[1]:
            raise _UnfilledError
        text = _replaced(parsed, name, body, site, direct, forwards)
        used.add(name)
        parsed = bash_ast.read_command(text)
        if len(text) > MAX_LENGTH or not parsed.readable:
            raise _UnfilledError
        wrappers = _wrappers(parsed, prefixed_command, command_name)
    else:
        raise _UnfilledError
    if not direct and used != set(wrappers):
        raise _UnfilledError
    for outer, _body in sorted(wrappers.values(), key=lambda entry: entry[0].start, reverse=True):
        start, end = _spans(text, outer)
        text = text[:start] + ":" + text[end:]
    return text


def _without_vanishing(text, keep_assigned):
    """`text` without each word part that can be empty. `keep_assigned` leaves an expansion whose name the text gives
    a value."""

    def gone(match):
        name = re.search(r"([A-Za-z_]\w*)\}?\"?\Z", match[0]) if "$" in match[0] else None
        assigned = name and re.search(rf"(?<![\w$]){name[1]}=[^\s;|&)]", text)
        return match[0] if keep_assigned and assigned else ""

    return EMPTIED_LIST.sub(r'\1 ""', VANISHING.sub(gone, text))


def plain_readings(text, calls, prefixed_command, command_name):
    """(the commands to judge beside `text`, True when a wrapper was filled in). `calls` are the calls the gate read in
    `text`; `prefixed_command` and `command_name` are the reader's own."""
    forms, filled = _readings_of(text, calls, prefixed_command, command_name)
    shorter = dict.fromkeys(_without_vanishing(text, keep_assigned) for keep_assigned in (False, True))
    for vanished in shorter:
        if vanished == text:
            continue
        others, others_filled = _readings_of(vanished, calls, prefixed_command, command_name)
        forms, filled = (*forms, *(others or (vanished,))), filled or others_filled
    return forms, filled


def _readings_of(text, calls, prefixed_command, command_name):
    # The grammar can read the text after a bare `==` as part of that word, on this line and the next.
    source = plain_forms(text).encode("utf-8", "surrogatepass")
    plain = equals_blanked(source).decode("utf-8", "surrogatepass")
    try:
        filled = _filled(plain, calls, prefixed_command, command_name, direct=False)
        if filled != plain:
            direct = _filled(plain, calls, prefixed_command, command_name, direct=True)
            return (filled, direct), True
    except _UnfilledError:
        pass
    return ((plain,) if plain != text else ()), False
