"""Reading a call's operands the way the program reads them: which words are options, option values, patterns,
programs and files, for searchers, awk, sed, jq and git."""

import re

from bash_calls import first_operand_index, split_cluster
from bash_safety_patterns import AWKS, FLAGS, SEARCHERS, SEDS

SEARCH_VALUE_OPTIONS = frozenset(
    [
        "-m",
        "-A",
        "-B",
        "-C",
        "--include",
        "--exclude",
        "--exclude-dir",
        "--exclude-from",
        "--label",
        "--max-count",
        "--context",
        "--after-context",
        "--before-context",
        "--binary-files",
        "--devices",
        "--directories",
        "--group-separator",
        "--ignore-dir",
    ]
)
# Short options that take a value in one searcher and are flags in another (`grep -r` recurses, `rg -r` replaces).
SEARCHER_VALUE_OPTIONS = {
    "rg": frozenset(
        [
            "-g",
            "-t",
            "-T",
            "-M",
            "-j",
            "-E",
            "-r",
            "--glob",
            "--iglob",
            "--type",
            "--type-not",
            "--type-add",
            "--type-clear",
            "--max-columns",
            "--threads",
            "--encoding",
            "--replace",
            "--max-depth",
            "--maxdepth",
            "--sort",
            "--sortr",
            "--colors",
            "--color",
            "--path-separator",
            "--pre",
            "--pre-glob",
            "--context-separator",
            "--max-filesize",
            "--engine",
            "--ignore-file",
            "--dfa-size-limit",
            "--regex-size-limit",
            "--hostname-bin",
        ]
    ),
    "grep": frozenset({"-d", "-D"}),
    "egrep": frozenset({"-d", "-D"}),
    "fgrep": frozenset({"-d", "-D"}),
}
PATTERN_OPTIONS = frozenset({"-e", "--regexp"})
PATTERN_FILE_OPTIONS = frozenset({"-f", "--file"})
GIT_VALUE_OPTIONS = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env", "--exec-path"}
)
COMMIT_VALUE_OPTIONS = frozenset(
    {
        "-m",
        "--message",
        "-F",
        "--file",
        "-C",
        "--reuse-message",
        "-c",
        "--reedit-message",
        "--author",
        "--date",
        "-t",
        "--template",
        "--cleanup",
        "--fixup",
        "--squash",
        "--trailer",
    }
)
# Value-taking short letters of a commit; `-S` takes its key only in the same word.
COMMIT_VALUE_LETTERS = "mFCct"


def operands(args):
    """Every word of `args` that is not an option, with everything after `--` an operand."""
    found = []
    ended = False
    for word in args:
        if not ended and word == "--":
            ended = True
            continue
        if ended or not word.startswith("-") or word == "-":
            found.append(word)
    return found


def short_clusters(args):
    """Every single-dash option word before `--` (`-rf`, `-n`), without its dash."""
    found = []
    for word in args:
        if word == "--":
            break
        if word.startswith("-") and not word.startswith("--") and len(word) > 1:
            found.append(word[1:])
    return found


def values_of_options(args, options):
    """The value of each option in `options`: the next word, or the part after `=` for a long option."""
    values = []
    for index, word in enumerate(args):
        if word in options and index + 1 < len(args):
            values.append(args[index + 1])
        for option in options:
            if option.startswith("--") and word.startswith(option + "="):
                values.append(word.split("=", 1)[1])
    return values


def search_parts(call):
    """(patterns, files) of a grep, rg, ack or ag call."""
    args = list(call.args)
    value_options = SEARCH_VALUE_OPTIONS | SEARCHER_VALUE_OPTIONS.get(call.name, frozenset())
    value_letters = "ef" + "".join(option[1] for option in value_options if len(option) == 2)
    patterns, files, rest = [], [], []
    index = 0
    ended = False
    while index < len(args):
        word = args[index]
        following = args[index + 1] if index + 1 < len(args) else ""
        if ended or not word.startswith("-") or word == "-":
            rest.append(word)
        elif word == "--":
            ended = True
        else:
            kind, value, takes_next = _search_option(word, following, value_options, value_letters)
            index += takes_next
            if kind == "pattern":
                patterns.append(value)
            elif kind == "file":
                files.append(value)
        index += 1
    lists_files = "--files" in args
    if patterns or files or lists_files:
        return patterns, files + rest
    return rest[:1], files + rest[1:]


# Per program family: {short letter: what its value is}, the letters whose value only ever sits in the same word
# (`sed -i.bak`), and {long option: what its value is}. A value is a "script", a program "file", or a plain "value".
PROGRAM_OPTIONS = {
    "sed": (
        {"e": "script", "f": "file", "l": "value"},
        "i",
        {"--expression": "script", "--file": "file", "--line-length": "value"},
    ),
    "awk": (
        {"v": "value", "F": "value", "f": "file"},
        "",
        {"--assign": "value", "--field-separator": "value", "--file": "file"},
    ),
    "jq": ({"f": "file", "L": "value"}, "", {"--from-file": "file", "--indent": "value"}),
}
JQ_NAMED_VALUES = {"--arg": "value", "--argjson": "value", "--slurpfile": "file", "--rawfile": "file"}


def _search_option(word, following, value_options, value_letters):
    """(what the option's value is: "pattern", "file" or "", the value, 1 when it takes the next word) of one option
    word of a searcher."""
    if word in PATTERN_OPTIONS:
        return "pattern", following, 1
    if word in PATTERN_FILE_OPTIONS:
        return "file", following, 1
    if word.startswith("--regexp="):
        return "pattern", word.split("=", 1)[1], 0
    if word.startswith("--file="):
        return "file", word.split("=", 1)[1], 0
    if word.startswith("--"):
        return "", "", int(word in value_options)
    _flags, letter, value = split_cluster(word, value_letters)
    takes_next = int(bool(letter) and not value)
    value = value or (following if takes_next else "")
    kind = {"e": "pattern", "f": "file"}.get(letter, "")
    return kind, value, takes_next


def program_parts(call):
    """(program texts, files read) of an awk, sed or jq call: the first operand is the program unless `-e` or `-f`
    give it. A program file and a jq `--rawfile`/`--slurpfile` file count as files read."""
    family = "sed" if call.name in SEDS else "awk" if call.name in AWKS else "jq"
    short, attached_only, long = PROGRAM_OPTIONS[family]
    args = list(call.args)
    scripts, program_files, rest = [], [], []
    has_program_file = False
    index = 0
    while index < len(args):
        word = args[index]
        following = args[index + 1] if index + 1 < len(args) else ""
        if family == "jq" and word in JQ_NAMED_VALUES:
            if JQ_NAMED_VALUES[word] == "file" and index + 2 < len(args):
                program_files.append(args[index + 2])
            index += 3
            continue
        if word == "--":
            rest.extend(args[index + 1 :])
            break
        kind, value = "", ""
        if word.startswith("-") and word != "-":
            kind, value, takes_next = _program_option(word, following, short, attached_only, long)
            index += takes_next
        else:
            rest.append(word)
        if kind == "script":
            scripts.append(value)
        elif kind == "file":
            program_files.append(value)
            has_program_file = True
        index += 1
    if scripts or has_program_file:
        return scripts, program_files + rest
    return rest[:1], program_files + rest[1:]


def _program_option(word, following, short, attached_only, long):
    """(what the option's value is: "script", "file", "value" or "", the value, 1 when it takes the next word)."""
    if word.startswith("--"):
        name, equals, attached = word.partition("=")
        kind = long.get(name, "")
        takes_next = int(bool(kind) and not equals)
        return kind, following if takes_next else attached, takes_next
    _flags, letter, value = split_cluster(word, "".join(short) + attached_only)
    kind = short.get(letter, "")
    takes_next = int(bool(kind) and not value)
    return kind, following if takes_next else value, takes_next


def read_files(call):
    """The files a reading program opens: its file operands and its `<` redirect targets."""
    if call.name in SEARCHERS:
        _patterns, files = search_parts(call)
    elif call.name in AWKS or call.name in SEDS or call.name == "jq":
        _programs, files = program_parts(call)
    else:
        files = operands(call.args)
    return list(files) + [target for operator, target in call.redirects if operator == "<"]


def git_parts(call):
    """(subcommand, its arguments, the `-c` values) of a git call; ("", (), []) when no subcommand is named."""
    args = list(call.args)
    configs = []
    index = 0
    while index < len(args):
        word = args[index]
        if word == "-c" and index + 1 < len(args):
            configs.append(args[index + 1])
        if word in GIT_VALUE_OPTIONS:
            index += 2
            continue
        if word.startswith("-"):
            index += 1
            continue
        return word, tuple(args[index + 1 :]), configs
    return "", (), configs


def is_git(call, *subcommands):
    if call.name != "git":
        return False
    subcommand, _args, _configs = git_parts(call)
    return subcommand in subcommands


def call_text(call):
    """The call as one line of unquoted words, its program name first: what an anchored pattern reads."""
    return " ".join((call.name, *call.args))


def anchored(pattern):
    compiled = re.compile(pattern, FLAGS)
    return lambda call, _reading: bool(compiled.match(call_text(call)))


def subcommand_after(args, value_options):
    rest = args[first_operand_index(args, value_options) :]
    return rest[0] if rest else ""
