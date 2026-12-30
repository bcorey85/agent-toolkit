"""The words of the command a wrapper, a launcher or a shell-starting option runs, read from the wrapper's own words."""

import os
import re

# A shell's version, written into its name.
SHELL_VERSION = re.compile(r"(?<=sh)-?\d[\d.]*$")


def command_name(word):
    """The program a command word names: its basename, lower-cased, without `.exe` or a shell's
    version (`bash-5.2`, `ksh93`). zsh runs `=name` as the path of
    `name`."""
    word = word.lstrip("=") or word
    name = os.path.basename(word.rstrip("/")) or word
    name = name.lower()
    name = name.removesuffix(".exe")
    return SHELL_VERSION.sub("", name)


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


def env_split(args):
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
    # GNU timeout as Homebrew names it.
    "gtimeout": ({"-s", "--signal", "-k", "--kill-after"}, 1),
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
    "busybox": ((), 0),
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
# What stands for the words xargs fills in from its input: a variable nobody assigned.
XARGS_INPUT = "${XARGS_INPUT}"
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


def prefixed_command(name, args):
    """The command a prefix program (`timeout 5`, `env X=1`, `command`, `uv run`) runs, or () when it runs none."""
    if name == "command":
        start = first_operand_index(args)
        if any(word != "--" and ("v" in word or "V" in word) for word in args[:start]):
            return ()
        return args[start:]
    if name == "env":
        command, _strings = env_split(args)
        return command
    if name == "uv" and args[:1] == ("run",):
        rest = args[1:]
        return rest[first_operand_index(rest, UV_RUN_VALUE_OPTIONS) :]
    if name not in PREFIX_RUNNERS:
        return ()
    if name in COMMAND_OPTION_RUNNERS and option_value(args, ("-c", "--command")):
        return ()
    value_options, operands_before = PREFIX_RUNNERS[name]
    return args[first_operand_index(args, value_options) + operands_before :]


def xargs_command(args):
    """The words of the command xargs runs, XARGS_INPUT in the place its input goes, so a program or script that is
    only that input cannot be read; () when it runs none."""
    start = first_operand_index(args, XARGS_VALUE_OPTIONS)
    command = args[start:]
    if not command:
        return ()
    mark = _xargs_replace_mark(args[:start])
    if not mark:
        return (*command, XARGS_INPUT)
    return tuple(word.replace(mark, XARGS_INPUT) for word in command)


def xargs_reads_a_file(args):
    """True when xargs takes its words from a file (`-a FILE`), so the command it runs keeps xargs's own input."""
    return bool(option_value(args[: first_operand_index(args, XARGS_VALUE_OPTIONS)], ("-a", "--arg-file")))


def _xargs_replace_mark(options):
    """The mark `-I MARK`, `-IMARK`, `-i[MARK]` or `--replace[=MARK]` sets; "" when xargs adds its input at the end."""
    mark = ""
    for index, word in enumerate(options):
        if word == "-I":
            mark = options[index + 1] if index + 1 < len(options) else ""
        elif word.startswith("-I"):
            mark = word[2:]
        elif word.startswith("-i"):
            mark = word[2:] or "{}"
        elif word == "--replace" or word.startswith("--replace="):
            mark = word.partition("=")[2] or "{}"
    return mark


def git_alias_scripts(args):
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


def written_scripts(name, args):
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


def option_value(args, options):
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
