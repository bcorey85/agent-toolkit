"""The Bash safety gate's rule on a shell that runs its input: a heredoc, a here-string, a pipe or `<(...)` as its
script. No gate reads that text, so the rule refuses it in every permission mode."""

import fnmatch
import itertools
import posixpath
import re
import shlex

import bash_calls
from bash_safety_patterns import CONTAINER_RUNNERS, INTERPRETER, READERS, SEARCHERS
from command_words import word_set
from docker_command import unwrap_docker
from handed_words import SSH_VALUE_OPTIONS, command_name, first_operand_index, option_value
from shell_words import (
    SHELLS,
    checks_syntax_only,
    is_input_operand,
    reads_stdin_script,
    runs_command_string,
    shell_options,
)

# Programs that hand their input to a shell when they are given no command of their own.
SHELL_STARTERS = word_set("at batch doas login newgrp nix-shell parallel runuser script sg ssh su wsl")
# `ssh -V`, `-G`, `-Q`: prints something here; `-N` and `-n`: runs nothing, or takes no input.
SSH_WITHOUT_A_SHELL = re.compile(r"-[A-Za-z0-9]*[VGQNn]")
AST_GREP_SUBCOMMANDS = word_set("completions help lsp new outline run scan test")
RUNUSER_USER_OPTION = re.compile(r"-[a-z]*u|--user")
RUNUSER_VALUE_OPTIONS = word_set("-u --user -g --group -G --supp-group -w --whitelist-environment")
# A word that stands for what a function is called with: all of it, all from the nth on, or the nth.
FUNCTION_ARGUMENT = re.compile(r"\$[@*]|\$\{[@*](?::(?P<first>[1-9]))?\}|\$\{?(?P<one>[1-9])\}?")
MAX_CALLERS = 40
MAX_CALLER_DEPTH = 1
MAX_SHIFTED_WORDS = 5
# The option that opens a shell when the program is given no command.
SHELL_OPTION = {
    "sudo": re.compile(r"-[A-Za-z]*[si][A-Za-z]*|--shell|--login"),
    "systemd-run": re.compile(r"-[A-Za-z]*S|--shell"),
}
# Programs that run the command after their own words, and most of them a shell when there is none: the options that
# take a separate value, and how many operands come before the command.
LAUNCHERS = {
    "arch-chroot": ({"-u"}, 1),
    "autossh": ({"-M", "-p", "-o", "-i", "-l", "-F", "-J", "-L", "-R", "-D"}, 1),
    "aws-vault": ((), 2),
    "chroot": ((), 1),
    "dbus-run-session": ({"--config-file", "--dbus-daemon"}, 0),
    # `gosu USER command`.
    "gosu": ((), 1),
    "distrobox-enter": ({"-n", "--name"}, 1),
    "faketime": ((), 1),
    "fakeroot": ({"-l", "--lib", "--faked", "-s", "-i", "-b"}, 0),
    "firejail": ((), 0),
    "lima": ((), 0),
    "ltrace": ({"-e", "-o", "-p", "-s", "-u", "-a", "-l", "-n", "-A", "-D", "-F", "-w", "-x"}, 0),
    "lxc-attach": ({"-n", "--name", "-P", "--lxcpath"}, 0),
    "mosh": ({"-p", "--port"}, 1),
    "numactl": ({"-C", "-N", "-m", "-i", "-p", "-w"}, 0),
    "nsenter": ({"-t", "--target", "-S", "--setuid", "-G", "--setgid"}, 0),
    "pkexec": ({"--user"}, 0),
    "prlimit": ((), 0),
    "proot": ({"-r", "-b", "-w", "-q", "-v", "-k"}, 0),
    "run0": ({"-u", "--user", "-g", "--group", "-D", "--chdir"}, 0),
    "rsh": ({"-l"}, 1),
    "schroot": ({"-c", "--chroot", "-u", "--user", "-d", "--directory"}, 0),
    "setarch": ((), 1),
    "setpriv": ((), 0),
    "su-exec": ((), 1),
    "sshpass": ({"-d", "-f", "-p", "-P"}, 0),
    "strace": ({"-e", "-o", "-p", "-s", "-u", "-E", "-a", "-b", "-I", "-O", "-P", "-S", "-X"}, 0),
    "systemd-nspawn": ({"-D", "--directory", "-M", "--machine", "-i", "--image", "-u", "--user"}, 0),
    "unshare": ({"-S", "--setuid", "-G", "--setgid", "-R", "--root", "-w", "--wd"}, 0),
    "xvfb-run": ({"-n", "--server-num", "-s", "--server-args", "-e", "--error-file", "-f", "-p", "-w"}, 0),
}
# The subcommands that open a shell, as the words after the program's own options (`gcloud compute ssh`).
OPENING_WORDS = {
    "adb": ("shell",),
    "apptainer": ("shell",),
    "aws": ("ssm start-session", "ec2-instance-connect ssh"),
    "az": ("ssh vm", "containerapp exec"),
    "coder": ("ssh",),
    "colima": ("ssh",),
    "ddev": ("ssh",),
    "devbox": ("shell",),
    "devenv": ("shell",),
    "distrobox": ("enter",),
    "docker": ("attach", "container attach", "debug", "machine ssh"),
    "doctl": ("compute ssh",),
    "fly": ("ssh console",),
    "flyctl": ("ssh console",),
    "gcloud": ("compute ssh", "cloud-shell ssh", "alpha compute ssh", "beta compute ssh", "workstations ssh"),
    "gh": ("codespace ssh", "cs ssh"),
    "hatch": ("shell",),
    "heroku": ("ps:exec",),
    "incus": ("shell",),
    "kubectl": ("attach", "debug"),
    "kitten": ("ssh",),
    "limactl": ("shell",),
    "lxc": ("shell",),
    "machinectl": ("login", "shell"),
    "minikube": ("ssh",),
    "multipass": ("shell",),
    "nix": ("develop", "shell"),
    "oc": ("attach", "debug", "rsh"),
    "pipenv": ("shell",),
    "podman": ("attach", "container attach", "machine ssh", "unshare"),
    "poetry": ("shell",),
    "railway": ("shell", "ssh"),
    "singularity": ("shell",),
    "tailscale": ("ssh",),
    "toolbox": ("enter",),
    "tsh": ("ssh",),
    "vagrant": ("ssh",),
}
# The options of these programs, before the subcommand, that take the next word.
OPENER_VALUE_OPTIONS = word_set(
    "-n --namespace -c --container --context --kubeconfig --cluster -H --host --profile --region --project --account "
    "--configuration -C --directory --config --option -s -t -P -L"
)
# The openers whose `-c` or `-C` names a container, a codespace or a folder, not a command.
OPENERS_WITH_A_NAME_OPTION = word_set("docker gh kubectl oc podman poetry toolbox")
# The openers that take a command without `--`, and how many operands come before it (`tailscale ssh HOST uptime`).
OPERANDS_BEFORE_COMMAND = {
    "adb": 0,
    "coder": 1,
    "colima": 0,
    "kitten": 1,
    "limactl": 1,
    "minikube": 0,
    "oc": 1,
    "tailscale": 1,
    "tsh": 1,
}
OPENING_VERBS = word_set("attach debug rsh shell ssh")
OPENED_SHELL_VALUE_OPTIONS = SSH_VALUE_OPTIONS | word_set("-n --node --profile --workdir --container")
# Programs whose words are data, so a shell's name among them starts no shell (`ps | grep zsh`).
DATA_WORD_PROGRAMS = (
    SEARCHERS
    | READERS
    | word_set(
        "[ [[ agy apt apt-get basename brew cd chmod claude column command cp csvcut csvgrep diff dirname dnf echo "
        "file find fzf hash jp jq jshon ldd ln ls make mapfile mkdir mv pacman paru peco pgrep pkill prettier printf "
        "ps psql read readarray readlink realpath rga rm rsync sd sk sort stat tar tee test touch type ugrep "
        "update-alternatives which yay yq zgrep zip"
    )
)
# Their words are data too, but for `pnpm exec bash`.
PACKAGE_RUNNERS = word_set("npm pnpm yarn")
# The words of a git call that runs a command (`git submodule foreach`, `git rebase -x`); any other holds data.
GIT_COMMAND_WORDS = word_set("foreach -x --exec bisect")
# The options whose value may be a shell's name (`shellcheck -s bash`, `gh issue create --label bash`). After any other
# option the name is a command (`numactl --localalloc bash`).
NAME_OPTION = re.compile(
    r"-(?:[A-Za-z]{0,3}[lst]|ln|k|L|S)|"
    r"--(?:.*-)?(?:dialect|format|label|lang|language|lexer|ln|name|query|shell|syntax|theme|title|type)"
)
# The words a program's command follows, and the options whose value is a command. `-x` takes one word, the others
# may take the rest.
COMMAND_WORDS = word_set("exec foreach run")
COMMAND_OPTIONS = ("-c", "-C", "-e", "-x", "--command", "--entrypoint", "--exec", "--run")
KUBECTL_VALUE_OPTIONS = word_set("-n --namespace -c --container --context --kubeconfig --cluster")
# A longer command in the words of a fed program is not read.
MAX_COMMAND_TEXT = 10000
# More words than this that name a shell are not read one by one.
MAX_SHELL_NAMES = 8
# A shell's startup file, read before its script.
STARTUP_FILE = re.compile(r"(?:BASH_)?ENV=(.*)", re.DOTALL)
# A word that may turn into no word at all: nothing but expansions.
WHOLE_EXPANSION = re.compile(r"(?:\$\w+|\$[@*]|\$\{[^}]*\}|\$\(.*\)|`.*`|\"\$(?:@|\{\w+\[@\]\})\")+", re.DOTALL)
VARIABLE = re.compile(r"\$\{?(\w+)\}?")
VARIABLE_WORD = re.compile(r"\$(?:\w+|[@*]|\{\w+\})")
EXPANSION = re.compile(r"\$\w+|\$\{[^}]*\}|\$\([^)]*\)|`[^`]*`")
BRACES = re.compile(r"(?<!\$)\{[^}]*\}")
STDIN_NAMES = ("/dev/stdin", "/dev/fd/0", "/dev/fd/3", "/proc/self/fd/0")


def shell_runs_its_input(call, reading):
    """True when a shell takes its script from text the command feeds in. A shell given a script file or a `-c` string
    reads its input as data."""
    if _reads_startup_file_from_input(call):
        return True
    if call.name in ("source", "."):
        operands = [index for index, word in enumerate(call.argv) if index and word != "--"]
        return bool(operands) and _operand_is_input(call, operands[0], reading)
    if not call.is_fed:
        return False
    if call.name in ("{", "}") or re.search(r"[*?]|\[.+\]", call.name):
        # `time { bash; } <<E`: the grammar takes the braces for words, so what the group runs is not known. No more is
        # what a pattern names (`/bin/ba?h`).
        return True
    if call.name in SHELLS:
        return _shell_runs_its_input(call, reading)
    if bash_calls.names_own_command(call):
        # A command the words name is a call of its own, judged there.
        return False
    return any(_opens_a_shell(called) for called in _as_called(call, reading))


def _opens_a_shell(call):
    """True when a fed program that is no shell itself starts one that reads its script from that input."""
    if call.name == "ssh" and any(SSH_WITHOUT_A_SHELL.fullmatch(word) for word in call.args):
        return False
    if call.name in SHELL_OPTION:
        return any(SHELL_OPTION[call.name].fullmatch(word) for word in call.args)
    if call.name in LAUNCHERS:
        value_options, operands_before = LAUNCHERS[call.name]
        command = call.args[first_operand_index(call.args, value_options) + operands_before :]
        if command[:1] == ("--",):
            # `aws-vault exec PROFILE -- bash`.
            command = command[1:]
        if not command:
            # `strace -p 123` watches a program that runs already.
            return call.name not in ("ltrace", "strace")
        return _command_opens_a_shell(command, _quoted_words(call))
    if call.name in CONTAINER_RUNNERS or call.name in ("docker-compose", "nerdctl", "oc"):
        command = _container_command(call)
        if command:
            return _command_opens_a_shell(command, _quoted_words(call))
    if call.name in SHELL_STARTERS:
        return _starter_opens_a_shell(call)
    return _names_a_shell_that_reads(call)


def _starter_opens_a_shell(call):
    """True for a program of SHELL_STARTERS, unless its words give it a command that is no shell."""
    if call.name == "nix-shell" and (command := option_value(call.args, ("--run", "--command"))):
        return _text_opens_a_shell(command[0])
    if call.name == "sg":
        return _group_opens_a_shell(call.args)
    if call.name == "runuser":
        command = call.args[first_operand_index(call.args, RUNUSER_VALUE_OPTIONS) :]
        own_options = call.args[: len(call.args) - len(command)]
        if any(RUNUSER_USER_OPTION.match(word) for word in own_options):
            return not command or _command_opens_a_shell(command, _quoted_words(call))
        text = option_value(call.args, ("-c", "--command"))
        return not text or _text_opens_a_shell(text[0])
    return True


def _group_opens_a_shell(args):
    """True when `sg GROUP` opens a shell in that group. ast-grep is installed as `sg` too: it starts with a subcommand
    or an option."""
    words = args[1:] if args[:1] == ("-",) else args
    if words and (words[0].startswith("-") or words[0] in AST_GREP_SUBCOMMANDS):
        return False
    command = words[2:3] if words[1:2] in (("-c",), ("--",)) else words[1:2]
    return not command or _text_opens_a_shell(command[0])


def _reads_startup_file_from_input(call):
    assigned = [f"{name}={value}" for name, value in call.assignments]
    files = [match[1] for word in (*assigned, *call.argv) if (match := STARTUP_FILE.fullmatch(word))]
    return any(is_input_operand(file) for file in files)


def _names_a_file(value):
    """True when a word is sure to be a file of its own once the shell has filled in its variables: it holds text
    beside them (`$S/run.sh`), and its globs cannot match a name of stdin (`/dev/std?n`)."""
    pattern = BRACES.sub("*", EXPANSION.sub("", value.strip("\"'")))
    if pattern in ("", "*") or is_input_operand(value.strip("\"'")):
        return False
    return not any(fnmatch.fnmatchcase(name, pattern) for name in STDIN_NAMES)


def _operand_is_input(call, index, reading):
    word = call.argv[index]
    if is_input_operand(word):
        return True
    if not call.is_fed:
        return False
    if word.isdigit():
        # `bash 0<<<text`: the grammar reads the descriptor as a word of its own.
        return True
    raw = call.raw[index] if len(call.raw) == len(call.argv) and re.search(r"[$`*?{[]", word) else word
    name = VARIABLE.fullmatch(raw)
    if name is not None:
        values = reading.values_of(name[1])
        return not values or not all(_names_a_file(value) for value in values)
    if WHOLE_EXPANSION.fullmatch(raw) is not None:
        return True
    return raw[:1] not in "'\"" and re.search(r"[*?\[{]", EXPANSION.sub("", raw)) is not None and not _names_a_file(raw)


def _shell_runs_its_input(call, reading):
    start = shell_options(call.args)[1]
    options = call.args[:start]
    reads_only = call.name not in ("nu", "pwsh") and checks_syntax_only(call.args)
    if {"--version", "--help"} & set(options) or reads_only:
        return False
    if any(is_input_operand(word) for word in options):
        return True
    if runs_command_string(call.args):
        return False
    return reads_stdin_script(call.args) or _operand_is_input(call, start + 1, reading)


def _container_command(call):
    """The words a container runs: those after `--`, or after the container of `docker exec`, `docker run` and
    `kubectl exec`, with the shell `--entrypoint` names before them."""
    if call.name in ("kubectl", "oc"):
        if "--" in call.args:
            return call.args[call.args.index("--") + 1 :]
        start = first_operand_index(call.args, KUBECTL_VALUE_OPTIONS)
        if call.args[start : start + 1] != ("exec",):
            return ()
        rest = call.args[start + 1 :]
        rest = rest[first_operand_index(rest, KUBECTL_VALUE_OPTIONS) + 1 :]
        # `kubectl exec pod -c app bash`: options may follow the pod too.
        return rest[first_operand_index(rest, KUBECTL_VALUE_OPTIONS) :]
    # docker_command reads the words of docker and its compose launcher; podman and nerdctl take the same.
    program = call.name if call.name == "docker-compose" else "docker"
    command = tuple(unwrap_docker([program, *call.args]) or ())
    return (*option_value(call.args, ("--entrypoint",)), *command)


def _names_a_shell_that_reads(call):
    """True when a program this module cannot see through is fed, and its words open a shell with no script
    (`nix-shell --run 'bash -s'`, `vagrant ssh`)."""
    if call.name in PACKAGE_RUNNERS and "exec" not in call.args:
        return False
    if call.name in DATA_WORD_PROGRAMS or INTERPRETER.fullmatch(call.name):
        return False
    if call.name == "git" and not GIT_COMMAND_WORDS & {word.partition("=")[0] for word in call.args}:
        return False
    after_dashes = call.args[call.args.index("--") + 1 :] if "--" in call.args else ()
    if _has_opening_words(call):
        # `vagrant ssh -- -T ls`: options of ssh may stand before the command.
        command = after_dashes[first_operand_index(after_dashes, SSH_VALUE_OPTIONS) :]
        if call.name in OPERANDS_BEFORE_COMMAND and not command:
            opener = next(index for index, word in enumerate(call.args) if word in OPENING_VERBS)
            rest = call.args[opener + 1 :]
            before_command = first_operand_index(rest, OPENED_SHELL_VALUE_OPTIONS) + OPERANDS_BEFORE_COMMAND[call.name]
            command = rest[before_command:]
        if call.name == "nix":
            at = next((index for index, word in enumerate(call.args) if word in ("-c", "--command")), len(call.args))
            command = call.args[at + 1 :]
        options = ("--command",) if call.name in OPENERS_WITH_A_NAME_OPTION else COMMAND_OPTIONS
        text = " ".join(command) or "".join(option_value(call.args, options))
        return not text or _text_opens_a_shell(text)
    if after_dashes:
        return _text_opens_a_shell(shlex.join(after_dashes))
    if call.name in ("bwrap", "heroku"):
        # `heroku run bash -a app`: the words after the shell are heroku's. An option of bwrap may take two words.
        return any(command_name(word) in SHELLS for word in call.args)
    texts = list(itertools.islice(_command_texts(call.args), MAX_SHELL_NAMES + 1))
    return len(texts) > MAX_SHELL_NAMES or any(_text_opens_a_shell(text) for text in texts)


def _has_opening_words(call):
    start = first_operand_index(call.args, OPENER_VALUE_OPTIONS)
    if "--help" in call.args:
        return False
    words = " ".join(call.args[start : start + 3])
    return any(f"{words} ".startswith(f"{opening} ") for opening in OPENING_WORDS.get(call.name, ()))


def _command_texts(args):
    """Each text among `args` that may be a command: the value of a command option, and the words from a shell's name
    on. Any other word with blanks is prose (`--title "Port the helpers to zsh"`)."""
    for index, word in enumerate(args):
        before = args[index - 1] if index else ""
        option, _equals, value = word.partition("=")
        if option in COMMAND_OPTIONS and value:
            yield value
        elif before in COMMAND_OPTIONS and (
            re.search(r"\s", word) or (before == "-x" and not re.search(r"[*?\[]", word))
        ):
            yield word
        elif _stands_as_a_command(args, index):
            yield shlex.join(args[index:])


def _stands_as_a_command(args, index):
    """True when `args[index]` is a shell's bare name or full path, and stands where a program's own command begins:
    behind its options, behind a word such as `run`, or behind a command option. Elsewhere it is data
    (`gh pr create --head fix/sh`)."""
    word = args[index]
    if not (word in SHELLS or (word.startswith("/") and posixpath.basename(word) in SHELLS)):
        return False
    before = args[index - 1] if index else ""
    if NAME_OPTION.fullmatch(before):
        return False
    if before in COMMAND_OPTIONS or before in COMMAND_WORDS:
        return True
    if "exec" in args[:index]:
        # `lxc exec CONTAINER bash`: one word of its own, beside options, may stand between.
        start = args.index("exec") + 1
        between = [at for at in range(start, index) if not args[at].startswith("-")]
        return sum(at == start or not args[at - 1].startswith("-") for at in between) <= 1
    # `micromamba run -n env bash`: options of its own may stand between.
    start = args.index("run") + 1 if "run" in args[:index] else 0
    return all(args[at].startswith("-") or (at > start and args[at - 1].startswith("-")) for at in range(start, index))


def _as_called(call, reading, depth=0):
    """`call` with the words each caller gives in place of its function's arguments: `d() { docker exec -i "$@"; }` runs
    what `d app psql` names. `call` alone when it takes none, or when its callers cannot be told."""
    if not any(FUNCTION_ARGUMENT.fullmatch(word) for word in call.args):
        return [call]
    callers = list({other.argv: other for other in reading.calls if other.name == call.in_function}.values())
    if not call.in_function or not callers or len(callers) > MAX_CALLERS or depth > MAX_CALLER_DEPTH:
        return [call]
    shifted = _words_shifted(call.in_function, reading)
    if shifted is None:
        return [call]
    called = []
    for caller in callers:
        for source in _as_called(caller, reading, depth + 1):
            # A `shift` may stand before or behind the call, so each count of words it may have dropped is read.
            called.extend(_with_arguments(call, source, dropped) for dropped in range(shifted + 1))
        if len(called) > MAX_CALLERS:
            return [call]
    return called


def _words_shifted(function, reading):
    """How many words the `shift`s of `function` may drop, None when that cannot be told."""
    shifts = [other for other in reading.calls if other.name == "shift" and other.in_function == function]
    counts = [shift.args or ("1",) for shift in shifts]
    if not all(len(args) == 1 and args[0].isdigit() for args in counts):
        return None
    total = sum(int(args[0]) for args in counts)
    return total if total <= MAX_SHIFTED_WORDS else None


def _with_arguments(call, caller, dropped):
    raw_words = call.raw if len(call.raw) == len(call.argv) else call.argv
    given = caller.args[dropped:]
    given_raw = (caller.raw if len(caller.raw) == len(caller.argv) else caller.argv)[1 + dropped :]
    argv, raw = [], []
    for word, raw_word in zip(call.argv, raw_words, strict=True):
        match = FUNCTION_ARGUMENT.fullmatch(word)
        if match is None:
            argv.append(word)
            raw.append(raw_word)
            continue
        number = match["one"] or match["first"]
        start = int(number) - 1 if number else 0
        end = start + 1 if match["one"] else None
        argv.extend(given[start:end])
        raw.extend(given_raw[start:end])
    return call._replace(argv=tuple(argv), raw=tuple(raw))


def _quoted_words(call):
    """The words of `call` in quotes. A quoted variable stays one word, so after a shell it names a script file."""
    if len(call.raw) != len(call.argv):
        return set()
    return {word for word, raw in zip(call.argv, call.raw, strict=True) if raw[:1] in ("'", '"') and word != "$@"}


def _command_opens_a_shell(words, quoted_words):
    """True when the words of a command run on fed text start a shell that reads it, or start what no one can read
    (`$SHELL`)."""
    if re.match(r"[$`]", words[0]) and re.search(r"[$`)}]", posixpath.basename(words[0])):
        return True
    if words[0].startswith("-"):
        # Options of the program an image starts by itself (`docker run IMAGE -s bash -`).
        return False
    # An expansion stays one, so that `bash $SCRIPT` is judged as in a command of its own.
    parts = [
        word if VARIABLE_WORD.fullmatch(word) and word not in quoted_words else shlex.quote(word) for word in words
    ]
    return _text_opens_a_shell(" ".join(parts))


def _text_opens_a_shell(text):
    if len(text) > MAX_COMMAND_TEXT:
        return True
    reading = bash_calls.read_calls(text, outer_fed=True)
    return any(shell_runs_its_input(call, reading) for call in reading.calls)
