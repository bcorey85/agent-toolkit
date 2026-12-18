"""Reading a call's operands the way the program reads them: which words are options, option values, patterns,
programs and files, for searchers, awk, sed, jq and git."""

import re

from bash_calls import first_operand_index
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
        "--color",
        "--colour",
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
        "-S",
        "--gpg-sign",
    }
)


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
    patterns, files, rest = [], [], []
    index = 0
    ended = False
    while index < len(args):
        word = args[index]
        if ended or not word.startswith("-") or word == "-":
            rest.append(word)
        elif word == "--":
            ended = True
        elif word in PATTERN_OPTIONS and index + 1 < len(args):
            patterns.append(args[index + 1])
            index += 1
        elif word in PATTERN_FILE_OPTIONS and index + 1 < len(args):
            files.append(args[index + 1])
            index += 1
        elif word.startswith("--regexp="):
            patterns.append(word.split("=", 1)[1])
        elif word.startswith("--file="):
            files.append(word.split("=", 1)[1])
        elif word in SEARCH_VALUE_OPTIONS or word in SEARCHER_VALUE_OPTIONS.get(call.name, ()):
            index += 1
        index += 1
    lists_files = "--files" in args
    if patterns or files or lists_files:
        return patterns, files + rest
    return rest[:1], files + rest[1:]


def program_parts(call):
    """(program texts, files) of an awk, sed or jq call: the first operand is the program unless `-f` or `-e` give
    it."""
    args = list(call.args)
    if call.name in SEDS:
        scripts = values_of_options(args, ("-e", "--expression"))
        value_options = ("-e", "--expression", "-f", "--file", "-l", "--line-length")
    elif call.name in AWKS:
        scripts = []
        value_options = ("-v", "-F", "-f", "--assign", "--field-separator", "--file")
    else:
        scripts = []
        value_options = ("-f", "--from-file", "--indent", "-L")
    has_file_program = bool(values_of_options(args, ("-f", "--file", "--from-file")))
    rest = []
    index = 0
    while index < len(args):
        word = args[index]
        if word in ("--arg", "--argjson", "--slurpfile", "--rawfile") and call.name == "jq":
            index += 3
            continue
        if word in value_options:
            index += 2
            continue
        if word == "--":
            rest.extend(args[index + 1 :])
            break
        if not word.startswith("-") or word == "-":
            rest.append(word)
        index += 1
    if scripts or has_file_program:
        return scripts, rest
    return rest[:1], rest[1:]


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
