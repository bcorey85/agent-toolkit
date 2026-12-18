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

SHELLS = frozenset({"bash", "sh", "dash", "zsh", "ksh", "csh", "tcsh", "fish"})
STDIN_OPERANDS = frozenset({"-", "/dev/stdin", "/dev/fd/0"})
MAX_DEPTH = 4
UNREADABLE_DEPTH = "nested-too-deep"

WRITE_REDIRECT = re.compile(r"^\s*(?:\d+|&)?(>>|>\||>(?!&)|&>>|&>)|^\s*(?:\d+)?(>&)\s*(?!\d+\s*$|-\s*$)")
REDIRECT_OPERATOR = re.compile(r"^\s*(?:\d+|&)?(<<<|<<-?|&>>|&>|>>|>\||>&|<&|<>|<|>)")


# tree-sitter-bash reads `cmd <<'EOF' 2>&1 | head` as a syntax error, though bash runs it; it reads the same command
# with the other redirects written before the heredoc operator.
HEREDOC_THEN_REDIRECTS = re.compile(
    r"(<<-?[ \t]*(?:'[^'\n]*'|\"[^\"\n]*\"|\\?[A-Za-z_]\w*))"
    r"((?:[ \t]+(?:\d+|&)?(?:>>|>&|&>|>)[ \t]*[^\s|;&<>]+)+)(?=[ \t]*\|)"
)


def redirects_before_heredoc(text):
    """`text` with each heredoc operator that redirects follow, before a pipe, moved after those redirects. The text
    keeps its length, so every span still points at the same characters of the heredoc bodies."""
    return HEREDOC_THEN_REDIRECTS.sub(lambda match: match.group(2).lstrip() + " " + match.group(1), text)


VARIABLE = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
# mktemp with no template makes its file or folder under $TMPDIR or /tmp; a template places it elsewhere.
MKTEMP = re.compile(r"^\$\(\s*mktemp(\s+-[dqu]+)*\s*\)$")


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

    @property
    def args(self):
        return self.argv[1:]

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
    variables: dict

    def expand(self, word):
        """`word` with each `$NAME` or `${NAME}` the command assigns a plain value replaced by that value."""
        return VARIABLE.sub(lambda match: self.variables.get(match.group(1) or match.group(2), match.group(0)), word)


def command_name(word):
    """The program a command word names: its basename, lower-cased, without `.exe`."""
    name = os.path.basename(word.rstrip("/")) or word
    name = name.lower()
    return name[:-4] if name.endswith(".exe") else name


def read_calls(text):
    """Every call `text` runs, the target of every write redirect, and why it cannot be read ("" when it can)."""
    reader = _CallReader()
    reader.read_text(text, depth=0, handed_by="")
    return Reading(tuple(reader.calls), tuple(reader.write_targets), reader.unreadable, assigned_values(reader.calls))


def assigned_values(calls):
    """{name: value} for each variable the command assigns a plain value; a `$(mktemp ...)` reads as a path under
    /tmp/. A name assigned twice keeps no value."""
    values = {}
    seen = set()
    for call in calls:
        pairs = list(call.assignments)
        if call.name in ("export", "local", "declare", "typeset", "readonly"):
            pairs.extend(tuple(word.split("=", 1)) for word in call.args if "=" in word)
        for name, value in pairs:
            if name in seen:
                values.pop(name, None)
                continue
            seen.add(name)
            if MKTEMP.match(value):
                values[name] = "/tmp/mktemp"
            elif "$(" not in value and "`" not in value:
                values[name] = value
    return values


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
        self.write_targets.extend(_write_targets(parsed.root))
        for statement in parsed.statements:
            call = _statement_call(parsed, statement, handed_by)
            if call is not None:
                self.add(call, depth)

    def add(self, call, depth):
        self.calls.append(call)
        for inner in _handed_calls(call):
            self.add(inner, depth)
        for script in _shell_scripts(call):
            self.read_text(script, depth + 1, handed_by=call.name)


def _statement_call(parsed, statement, handed_by):
    words = statement.words
    if not words and not statement.assignments:
        return None
    pipeline_next = bash_ast.next_in_pipeline(parsed, statement.index) if words else None
    stdin_texts = tuple(h.body for h in statement.heredocs) + tuple(
        target for operator, target in statement.redirect_pairs if operator == "<<<"
    )
    return Call(
        name=command_name(words[0]) if words else "",
        argv=tuple(words),
        raw=tuple(statement.raw_words),
        redirects=tuple(statement.redirect_pairs),
        stdin_texts=stdin_texts,
        assignments=tuple((a.name, a.value) for a in statement.assignments),
        piped_in=bash_ast.is_piped(statement),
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
            return "<("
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
        if WRITE_REDIRECT.match(prefix + destination.text) and not prefix.rstrip().endswith("<"):
            targets.append(bash_ast.unquote_word(destination))
    return targets


def _inner(call, argv, handed_by=None, keep_stdin=True):
    """A call that `call` hands on: same pipes and redirects, the given argv."""
    if not argv:
        return None
    return call._replace(
        name=command_name(argv[0]),
        argv=tuple(argv),
        raw=tuple(argv),
        assignments=(),
        handed_by=handed_by or call.name,
        redirects=call.redirects if keep_stdin else (),
        stdin_texts=call.stdin_texts if keep_stdin else (),
        kind="command",
    )


def first_operand_index(args, value_options=()):
    """The index in `args` of the first operand: past every option and the value each option in `value_options` takes
    (`-n 5`, `--signal TERM`; `-n5` and `--signal=TERM` carry their own). A `--` ends the options."""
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
        index += 1
    return index


def _env_split(args):
    """The command `env [options] [NAME=value...] cmd` runs, and the strings an `env -S` splits."""
    index = 0
    while index < len(args):
        word = args[index]
        if word in ("-u", "--unset", "-C", "--chdir"):
            index += 2
        elif word in ("-S", "--split-string"):
            return (), (" ".join(args[index + 1 :]),)
        elif word.startswith("--split-string=") or (word.startswith("-S") and len(word) > 2):
            rest = word.split("=", 1)[1] if word.startswith("--") else word[2:]
            return (), (" ".join([rest, *args[index + 1 :]]),)
        elif (word.startswith("-") and word != "-") or ("=" in word and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", word)):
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
}

WATCH_VALUE_OPTIONS = {"-n", "--interval", "-d", "--differences", "-q", "--equexit"}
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
XARGS_VALUE_OPTIONS = {
    "-I",
    "-i",
    "-n",
    "-P",
    "-L",
    "-l",
    "-s",
    "-d",
    "-E",
    "-e",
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
        if args[:1] in (("-v",), ("-V",)):
            return ()
        return args[first_operand_index(args) :]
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
    if name in ("eval", "watch"):
        rest = args[first_operand_index(args, WATCH_VALUE_OPTIONS) :] if name == "watch" else args
        return [" ".join(rest)] if rest else []
    if name == "ssh":
        remote = args[first_operand_index(args, SSH_VALUE_OPTIONS) + 1 :]
        return [" ".join(remote)] if remote else list(call.stdin_texts)
    return []


def _option_value(args, options):
    for index, word in enumerate(args):
        if word in options and index + 1 < len(args):
            return [args[index + 1]]
        for option in options:
            if option.startswith("--") and word.startswith(option + "="):
                return [word.split("=", 1)[1]]
    return []


def shell_options(args):
    """(the option clusters a shell is started with, the index of its first operand). `-o name` and `+o name` take a
    value; `--rcfile`/`--init-file` take a path."""
    options = []
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--":
            return options, index + 1
        if word in ("-o", "+o", "--rcfile", "--init-file"):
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
    """True when a shell started with `args` reads its script from stdin: `-s`, no operand, or `-`/`/dev/stdin`."""
    options, start = shell_options(args)
    if any(not word.startswith("--") and word.startswith("-") and "s" in word[1:] for word in options):
        return True
    if runs_command_string(args):
        return False
    return start >= len(args) or args[start] in STDIN_OPERANDS


def _shell_strings(call):
    args = call.args
    if runs_command_string(args):
        _options, start = shell_options(args)
        return [args[start]] if start < len(args) else []
    if reads_stdin_script(args):
        return list(call.stdin_texts)
    return []
