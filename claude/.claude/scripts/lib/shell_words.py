"""How a shell is started: its options, its `-c` string, and whether it takes its script from its input."""

import posixpath
import re

from launched_command import SHELL_INTERPRETERS

SHELLS = frozenset(
    SHELL_INTERPRETERS
    | {"csh", "tcsh", "fish", "ash", "mksh", "lksh", "oksh", "pdksh", "rbash", "rksh", "yash", "posh", "hush", "pwsh"}
    | {"nu", "xonsh", "elvish"}
)
# A word that names what the command feeds in, not a file of its own: `-`, `/dev/stdin`, `/dev/fd/3`, `<(...)`.
INPUT_OPERAND = re.compile(r"-|<\(.*|(?:.*/)?(?:stdin|fd/+\d+)", re.DOTALL)


def shell_options(args):
    """(the option clusters a shell is started with, the index of its first operand). A cluster that ends
    in `o` or `O` (`-o`, `+O`, `-euo`) takes an option's name; `--rcfile`/`--init-file` take a path."""
    options = []
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--":
            return options, index + 1
        if word in ("-", "+") or not word.startswith(("-", "+")):
            return options, index
        options.append(word)
        takes_name = not word.startswith("--") and word[-1] in "oO"
        index += 2 if takes_name or word in ("--rcfile", "--init-file") else 1
    return options, index


def runs_command_string(args):
    """True when a shell started with `args` runs a `-c` string."""
    options, _start = shell_options(args)
    return any(_has_letter(word, "c") for word in options)


def _has_letter(word, letter):
    """True when the option word holds the flag `letter`. The rest of zsh's `-onoclobber` is an option's name."""
    return re.match(r"-(?!-|o\w{2})", word) is not None and letter in word[1:]


def is_input_operand(word):
    name = posixpath.normpath(word) if word.startswith("/") else word
    return INPUT_OPERAND.fullmatch(name) is not None


def reads_stdin_script(args):
    """True when a shell started with `args` reads its script from stdin: `-s`, no operand, `-`/`/dev/stdin`, or a
    process substitution `<(...)`."""
    options, start = shell_options(args)
    if any(_has_letter(word, "s") for word in options):
        return True
    if runs_command_string(args):
        return False
    return start >= len(args) or is_input_operand(args[start])


# Long options that leave `-n` in force.
LONG_OPTIONS_BESIDE_NOEXEC = frozenset({"--norc", "--noprofile", "--posix", "--login"})


def checks_syntax_only(args):
    """True when a shell reads its script and runs nothing: `-n` or `-o noexec`, and no option that may turn it off
    (`+n`, `-i`, zsh's `-o exec`, a long option this module does not know)."""
    options = [word for word in args[: shell_options(args)[1]] if word != "--"]
    # Letters no shell has as a plain flag (`pwsh -nologo`, zsh's `-onoclobber`) make a word something else.
    clusters = [word for word in options if re.fullmatch(r"-[abefhkmnpstuvxBCEHPT]+[oO]?|-[oO]", word)]
    strange = [word for word in options if re.match(r"-[^-]", word) and word not in clusters]
    names = [word.lower().replace("_", "") for word in options if not word.startswith(("-", "+"))]
    turned_off = (
        any(word.startswith("+") for word in options)
        or any(word.startswith("--") and word not in LONG_OPTIONS_BESIDE_NOEXEC for word in options)
        or bool(strange)
        or any(name != "noexec" and re.search("exec|interactive", name) for name in names)
    )
    return not turned_off and ("noexec" in names or any("n" in word for word in clusters))
