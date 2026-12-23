"""The Bash safety gate's rules, each judged on the calls `bash_calls.read_calls` finds.

A rule reads one call at a time (`scope="call"`) or the whole command (`scope="command"`). Rules run in `RULES` order;
the first that matches is the one a block names. `MOVED_RULES` names the rules that, under auto mode, log a shadow row
and pass (gate pilot build 2); `COMMAND_RULES` are the moved rules a `permissions.deny` entry stands in for.
"""

import posixpath
import re
from collections.abc import Callable
from typing import NamedTuple

from bash_call_operands import (
    anchored,
    operands,
    program_parts,
    read_files,
    search_parts,
    short_clusters,
    split_cluster,
    subcommand_after,
    values_of_options,
)
from bash_calls import (
    FIND_EXEC_ACTIONS,
    SHELLS,
    STDIN_OPERANDS,
    XARGS_VALUE_OPTIONS,
    command_name,
    first_operand_index,
    reads_stdin_script,
    runs_command_string,
    shell_options,
)
from bash_safety_git_rules import (
    git_config_alias,
    git_config_hooks_path,
    git_force_push,
    git_no_verify,
    git_push_main,
    git_read_files,
    git_reset_clean,
)
from bash_safety_network_rules import (
    curl_download_write,
    curl_upload,
    dns_exfiltration,
    download_then_execute,
    raw_network_tools_nc,
    rsync_remote,
    wget_download_write,
    wget_post,
)
from bash_safety_patterns import (
    ANTHROPIC_VARIABLE,
    AWKS,
    CONTAINER_RUNNERS,
    CREDENTIAL_CONTENT,
    CREDENTIAL_FILE,
    CREDENTIAL_FILE_EXAMPLE,
    DB_CLIENTS,
    DECLARATIONS,
    ENVIRON_READERS,
    FIND_DELETE_SAFE_NAMES,
    HISTORY_FILE,
    HISTORY_READERS,
    INLINE_DANGER,
    INLINE_SAFE,
    INTERPRETER,
    NETWORK_TOOLS,
    PROTECTED,
    READERS,
    RM_SAFE_NAMES,
    SAFE_FIND_EXEC,
    SAFE_RUNS,
    SCRATCH_ROOTS,
    SCRIPTED_WRITE,
    SEARCHERS,
    SEDS,
    SENSITIVE_VARIABLE,
    SOURCE_SAFE,
    SOURCE_TREE,
    SQL_DESTRUCTIVE,
)


class Rule(NamedTuple):
    rule_id: str
    message: str
    scope: str
    matches: Callable


# ---------------------------------------------------------------------------------------------------------------
# Rules


def indirect_shell(call, _reading):
    if call.name in SHELLS or call.name in ("$shell", "${shell}"):
        return any("c" in word or "s" in word for word in _shell_option_words(call.args))
    return False


def _shell_option_words(args):
    options, _start = shell_options(args)
    return [word[1:] for word in options if word.startswith("-") and not word.startswith("--")]


def exec_shell(call, _reading):
    return call.name == "exec" and (len(call.argv) > 1 or bool(call.redirects))


def source_dot(call, _reading):
    if call.name not in ("source", ".") or len(call.argv) < 2:
        return False
    return not SOURCE_SAFE.search(call.args[0])


def _interpreter_flags(call):
    """(has inline code, the code texts, has a module or script operand, asks only for version or help)."""
    name = call.name
    args = list(call.args)
    codes = []
    index = 0
    while index < len(args):
        word = args[index]
        if word == "--" or not word.startswith("-") or word == "-":
            break
        cluster = word[1:]
        if word.startswith(("--eval=", "--command=", "--print=")):
            return True, [word.split("=", 1)[1]], False, False
        if word in ("--eval", "--command", "--print", "-e", "-p", "-E") or _code_cluster(name, cluster):
            if index + 1 < len(args):
                codes.append(args[index + 1])
            return True, codes, False, False
        if name.startswith("python") and word == "-m":
            return False, codes, True, False
        if (name.startswith("python") and word in ("-W", "-X")) or (name == "node" and word in NODE_VALUE_OPTIONS):
            index += 2
            continue
        index += 1
    after = args[index:]
    if after[:1] == ["--"]:
        after = after[1:]
    info_options = INFO_OPTIONS["python" if name.startswith("python") else name]
    version_only = any(word in info_options for word in args[:index])
    has_operand = bool(after) and after[0] not in STDIN_OPERANDS and not after[0].startswith("<(")
    return False, codes, has_operand, version_only


NODE_VALUE_OPTIONS = frozenset(
    {
        "-r",
        "--require",
        "--input-type",
        "--import",
        "--loader",
        "--experimental-loader",
        "-C",
        "--conditions",
        "--title",
        "--env-file",
    }
)
# The options with which an interpreter prints help or its version and exits, reading no code (`python -v` is verbose
# and `ruby -v` is verbose; both still run their script).
INFO_OPTIONS = {
    "python": frozenset(
        {"-V", "-VV", "--version", "-h", "-?", "--help", "--help-env", "--help-xoptions", "--help-all"}
    ),
    "node": frozenset({"-v", "--version", "-h", "--help"}),
    "perl": frozenset({"-v", "-V", "-h", "--version", "--help"}),
    "ruby": frozenset({"--version", "-h", "--help"}),
    "php": frozenset({"-v", "--version", "-h", "--help", "-i", "-m"}),
}


def _code_cluster(name, cluster):
    if cluster.startswith("-"):
        return False
    if name.startswith("python"):
        return "c" in cluster
    if name in ("perl", "ruby"):
        return "e" in cluster or "E" in cluster
    if name == "php":
        return "r" in cluster
    if name == "node":
        return cluster in ("e", "p", "pe")
    return False


def interpreter_inline(call, _reading):
    if not INTERPRETER.match(call.name):
        return False
    inline, _codes, _operand, _version = _interpreter_flags(call)
    text = " ".join(call.args)
    return inline and (not INLINE_SAFE.search(text) or bool(INLINE_DANGER.search(text)))


def interpreter_stdin(call, _reading):
    if not INTERPRETER.match(call.name):
        return False
    inline, _codes, has_operand, version_only = _interpreter_flags(call)
    return not inline and not has_operand and not version_only


def cat_creds(call, _reading):
    if call.name == "git":
        paths = git_read_files(call)
    elif not call.argv:
        # zsh prints a file redirected into no command at all (`< file`).
        paths = _read_redirects(call)
    elif call.name in READERS:
        paths = read_files(call)
    else:
        return False
    return any(CREDENTIAL_FILE.search(path) and not CREDENTIAL_FILE_EXAMPLE.search(path) for path in paths)


def _read_redirects(call):
    return [target for operator, target in call.redirects if operator == "<"]


def shell_history_read(call, _reading):
    return call.name in HISTORY_READERS and any(HISTORY_FILE.search(path) for path in read_files(call))


def grep_cred_patterns(call, _reading):
    if call.name not in SEARCHERS:
        return False
    recursive = any(re.search(r"[rRl]", cluster) for cluster in short_clusters(call.args)) or any(
        word in ("--recursive", "--files-with-matches") for word in call.args
    )
    if not recursive:
        return False
    patterns, files = search_parts(call)
    if not any(CREDENTIAL_CONTENT.search(pattern) for pattern in patterns):
        return False
    return not any(SOURCE_TREE.search(path) for path in files)


def rm_recursive_force(call, _reading):
    if call.name != "rm":
        return False
    recursive = any("r" in cluster.lower() for cluster in short_clusters(call.args)) or any(
        re.match(r"^--r(e(c(u(r(s(i(ve?)?)?)?)?)?)?)?$", word) for word in call.args
    )
    if not recursive:
        return False
    paths = operands(call.args)
    return not paths or not all(_is_disposable_path(path, RM_SAFE_NAMES) for path in paths)


def _is_disposable_path(path, safe_names):
    """True when `path` lies below /tmp/ or names a build or cache folder (or a file inside one) by an exact part. A
    path the shell still expands (`$X`, a substitution, `{a,..}`) is never scratch: it may climb out."""
    if re.search(r"[$`{]", path):
        return False
    normalized = posixpath.normpath(path)
    if any(normalized.startswith(root) for root in SCRATCH_ROOTS):
        return True
    return any(part in safe_names for part in normalized.split("/"))


def _is_shell(call):
    return call.name in SHELLS


def _checks_syntax_only(call):
    """True when the shell's last noexec option (`-n` on, `+n` off) leaves it reading without running."""
    options, _start = shell_options(call.args)
    noexec = False
    for word in options:
        if not word.startswith("--") and "n" in word[1:]:
            noexec = word.startswith("-")
    return noexec


def pipe_shell(call, _reading):
    if not _is_shell(call) or not call.piped_in or _checks_syntax_only(call):
        return False
    return reads_stdin_script(call.args) or runs_command_string(call.args)


def _chmod_parts(call):
    paths = operands(call.args)
    if not paths:
        return "", []
    return paths[0], paths[1:]


def chmod_world_writable(call, _reading):
    if call.name != "chmod":
        return False
    mode, _paths = _chmod_parts(call)
    octal = re.fullmatch(r"0*([0-7]{1,4})", mode)
    if octal:
        digits = octal.group(1).rjust(4, "0")
        return bool(int(digits[-1]) & 2) or bool(int(digits[0]) & 6)
    return any(
        re.match(r"(a|[ugo]*o[ugo]*)[+=][rwxXt]*w|(a|o)[+=]|[ugoa]*[+=][rwxXt]*s", clause) for clause in mode.split(",")
    )


def chmod_protected_paths(call, _reading):
    if call.name != "chmod":
        return False
    mode, paths = _chmod_parts(call)
    if not (re.search(r"[+=][rwXst]*x", mode) or re.fullmatch(r"[0-7]*[1357]", mode)):
        return False
    return any(PROTECTED.search(path) for path in paths)


def db_drop_truncate(call, _reading):
    runs_a_client = call.name in DB_CLIENTS or (
        call.name in CONTAINER_RUNNERS and any(command_name(word) in DB_CLIENTS for word in call.args)
    )
    if not runs_a_client:
        return False
    return any(SQL_DESTRUCTIVE.search(text) for text in (*call.args, *call.input_texts))


def anthropic_env(call, _reading):
    names = [name for name, _value in call.assignments]
    if call.name in DECLARATIONS or call.name == "env":
        names.extend(word.split("=", 1)[0] for word in call.args if "=" in word)
    return any(ANTHROPIC_VARIABLE.match(name) for name in names)


def _dumps_environment(call):
    """True for `env`, `printenv` or `set` that names no variable and runs no command: it prints every variable."""
    if call.name == "set":
        return len(call.argv) == 1
    return call.name in ("env", "printenv") and all(word in ("-0", "--null", "--") for word in call.args)


def env_dump(call, _reading):
    return _dumps_environment(call) and not call.piped_out


def env_dump_piped(call, _reading):
    return _dumps_environment(call) and call.piped_out


def printenv_sensitive(call, _reading):
    return call.name == "printenv" and any(SENSITIVE_VARIABLE.search(word) for word in call.args)


def proc_environ(call, _reading):
    if call.name not in ENVIRON_READERS:
        return False
    return any(re.search(r"/proc/(self|\$\$|[0-9]+)/environ", path) for path in read_files(call))


def persistence_mechanisms(call, _reading):
    args = call.args
    if call.name == "crontab":
        reads_stdin = call.piped_in or call.reads_stdin_redirect or bool(call.input_texts)
        lists_or_removes = any(word in ("-l", "-r", "-i") for word in args)
        return "-e" in args or bool(operands(args)) or (reads_stdin and not lists_or_removes)
    if call.name in ("at", "batch"):
        return not any(word in ("-l", "-r", "-d", "-c", "-V") for word in args)
    if call.name == "launchctl":
        return subcommand_after(args, ()) == "load"
    if call.name == "systemctl":
        return subcommand_after(args, ("-H", "--host", "-M", "--machine", "-p", "--property", "-t", "--type")) in (
            "enable",
            "start",
        )
    return False


def cmd_sub_network_dollar(call, _reading):
    return call.name in NETWORK_TOOLS and call.substitution == "$("


def cmd_sub_network_backtick(call, _reading):
    return call.name in NETWORK_TOOLS and call.substitution == "`"


def sed_inplace_protected(call, _reading):
    if call.name not in SEDS:
        return False
    in_place = any(word.startswith("--in-place") for word in call.args) or any(
        split_cluster(word, "efli")[1] == "i"
        for word in call.args
        if word.startswith("-") and not word.startswith("--")
    )
    if not in_place:
        return False
    _scripts, files = program_parts(call)
    return any(PROTECTED.search(path) for path in files)


def tee_redirect_protected(_call, reading):
    if any(PROTECTED.search(target) for target in reading.write_targets):
        return True
    return any(
        call.name == "tee" and any(PROTECTED.search(path) for path in operands(call.args)) for call in reading.calls
    )


def scripted_write_protected(call, _reading):
    if call.name not in ("python", "python3", "node", "perl") and not re.match(r"^python3", call.name):
        return False
    inline, _codes, _operand, _version = _interpreter_flags(call)
    if not inline:
        return False
    text = " ".join(call.args)
    return bool(SCRIPTED_WRITE.search(text)) and bool(PROTECTED.search(text))


KUBECTL_VALUE_OPTIONS = (
    "-n",
    "--namespace",
    "--context",
    "--kubeconfig",
    "--cluster",
    "--user",
    "-s",
    "--server",
    "--request-timeout",
    "--as",
    "--as-group",
    "--as-uid",
    "--token",
    "--certificate-authority",
    "--client-certificate",
    "--client-key",
    "--tls-server-name",
    "-v",
    "--v",
    "--log-file",
    "--cache-dir",
    "--profile",
    "--username",
    "--password",
)


def kubectl_destructive(call, _reading):
    if call.name != "kubectl":
        return False
    return subcommand_after(call.args, KUBECTL_VALUE_OPTIONS) in ("delete", "drain", "replace")


def helm_destructive(call, _reading):
    if call.name != "helm":
        return False
    value_options = ("-n", "--namespace", "--kube-context", "--kubeconfig")
    return subcommand_after(call.args, value_options) in ("uninstall", "delete", "rollback")


def disk_format(call, _reading):
    if re.match(r"^(mkfs(\.[a-z0-9]+)?|fdisk|gdisk|parted)$", call.name):
        return True
    return (
        call.name == "diskutil"
        and bool(call.args)
        and call.args[0].lower()
        in (
            "erasedisk",
            "partitiondisk",
            "erasevolume",
        )
    )


def xargs_exec(call, _reading):
    if call.name != "xargs":
        return False
    rest = call.args[first_operand_index(call.args, XARGS_VALUE_OPTIONS) :]
    return bool(rest) and command_name(rest[0]) not in SAFE_RUNS


def _find_start_paths(args):
    paths = []
    for word in args:
        if word.startswith("-") or word in ("(", "!", "\\("):
            break
        paths.append(word)
    return paths


def find_delete(call, _reading):
    if call.name != "find" or "-delete" not in call.args:
        return False
    paths = _find_start_paths(call.args)
    return not paths or not all(_is_disposable_path(path, FIND_DELETE_SAFE_NAMES) for path in paths)


def find_exec(call, _reading):
    if call.name != "find":
        return False
    args = call.args
    for index, word in enumerate(args):
        if word in FIND_EXEC_ACTIONS and index + 1 < len(args) and command_name(args[index + 1]) not in SAFE_FIND_EXEC:
            return True
    return False


def awk_system(call, _reading):
    if call.name not in AWKS:
        return False
    programs, _files = program_parts(call)
    return any(re.search(r"\bsystem\s*\(|\|&?\s*getline\b", program) for program in programs)


# A sed command starts a script, or follows `;`, a newline or a brace, after an optional address or address range.
SED_ADDRESS = r"(?:[0-9]+|\$|/(?:\\.|[^/\n])*/)"
SED_COMMAND_START = rf"(?:^|[;\n{{}}])\s*(?:{SED_ADDRESS}(?:\s*,\s*{SED_ADDRESS})?\s*!?\s*)?"
SED_SUBSTITUTE = re.compile(SED_COMMAND_START + r"s([^\\\n])(?:\\.|(?!\1).)*\1(?:\\.|(?!\1).)*\1([a-zA-Z0-9]*)")
SED_EXECUTE_COMMAND = re.compile(SED_COMMAND_START + r"e(?:\s|;|$)")


def sed_execute(call, _reading):
    if call.name not in SEDS:
        return False
    scripts, _files = program_parts(call)
    for script in scripts:
        if any("e" in flags for _delimiter, flags in SED_SUBSTITUTE.findall(script)):
            return True
        if SED_EXECUTE_COMMAND.search(script):
            return True
    return False


def here_string_shell(call, _reading):
    if not _is_shell(call) or not call.stdin_texts or _checks_syntax_only(call):
        return False
    return reads_stdin_script(call.args) and not runs_command_string(call.args)


MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def gh_api_mutate(call, _reading):
    """True for a `gh api` call that sends a mutating method: named with `-X`/`--method`, or implied by `--input` or
    by a field (`-f`, `-F`, `--field`, `--raw-field`), which makes gh POST when no method is named."""
    if call.name != "gh" or call.args[:1] != ("api",):
        return False
    args = call.args[1:]
    methods = values_of_options(args, ("-X", "--method"))
    methods.extend(word[2:] for word in args if word.startswith("-X") and len(word) > 2)
    if any(method.upper() in MUTATING_METHODS for method in methods):
        return True
    if any(word == "--input" or word.startswith("--input=") for word in args):
        return True
    if methods:
        return False
    return any(
        word in ("-f", "-F", "--field", "--raw-field") or word.startswith(("--field=", "--raw-field=", "-f", "-F"))
        for word in args
    )


def _named(*names):
    wanted = frozenset(names)
    return lambda call, _reading: call.name in wanted


# Options a CLI takes before its subcommand, each with or without a value word (`npm --workspace demo publish`).
GLOBAL_OPTIONS = r"(?:-\S+\s+(?:[^-\s]\S*\s+)?)*"


def _call(rule_id, threat, message, matches):
    return Rule(rule_id, f"[{rule_id}] [threat:{threat}] {message}", "call", matches)


def _command(rule_id, threat, message, matches):
    return Rule(rule_id, f"[{rule_id}] [threat:{threat}] {message}", "command", matches)


RULES = (
    _call(
        "indirect_shell", 7, "Indirect shell execution (sh -c) is not allowed — prevents rule bypass", indirect_shell
    ),
    _call("eval", 7, "eval is not allowed — prevents rule bypass via dynamic command construction", _named("eval")),
    _call("exec_shell", 7, "exec replaces the current process and can bypass future hooks", exec_shell),
    _call("source_dot", 7, "source/dot-source is not allowed — prevents rule bypass via external scripts", source_dot),
    _call(
        "interpreter_inline",
        7,
        "Interpreter inline execution (python -c, node -e, perl -e) is not allowed — prevents rule bypass",
        interpreter_inline,
    ),
    _call(
        "interpreter_stdin",
        7,
        "Interpreter code from stdin or a heredoc (python3 - <<EOF, echo x | python3) is "
        "not allowed — prevents rule bypass",
        interpreter_stdin,
    ),
    _call(
        "ssh_scp_rsync",
        7,
        "SSH connections (ssh, scp, sftp) to remote hosts are not allowed",
        _named("ssh", "scp", "sftp"),
    ),
    _call("rsync_remote", 7, "rsync to a remote host is not allowed; a local-to-local rsync is fine", rsync_remote),
    _call(
        "ansible_vault_view",
        5,
        "ansible-vault view/decrypt is not allowed — use ansible-vault edit instead",
        anchored(r"ansible-vault\s+(view|decrypt)\b"),
    ),
    _call("cat_creds", 5, "Reading credential/secret files via shell is not allowed", cat_creds),
    _call(
        "shell_history_read",
        7,
        "Reading shell history files is not allowed — may contain credentials (MITRE T1552.003)",
        shell_history_read,
    ),
    _call(
        "grep_cred_patterns",
        7,
        "Searching for credential patterns across files is not allowed — potential credential harvesting",
        grep_cred_patterns,
    ),
    _call("git_force_push", 5, "Destructive git push (--force, --force-with-lease, -f) is not allowed", git_force_push),
    _call(
        "git_reset_clean",
        5,
        "Destructive git commands (reset --hard, clean -f, checkout -- .) are not allowed",
        git_reset_clean,
    ),
    _call("git_push_main", 5, "Pushing directly to main/master is not allowed", git_push_main),
    _call("git_no_verify", 5, "git --no-verify bypasses pre-commit security hooks and is not allowed", git_no_verify),
    _call(
        "rm_recursive_force",
        7,
        "rm -r or --recursive may delete untracked files — not git-recoverable",
        rm_recursive_force,
    ),
    _call("pipe_shell", 7, "Pipe-to-shell is not allowed — piping any command into a shell interpreter", pipe_shell),
    _command(
        "download_then_execute",
        7,
        "Downloading a script then executing it bypasses pipe-to-shell protection — not allowed",
        download_then_execute,
    ),
    _call("curl_upload", 5, "curl with data upload flags to external hosts may exfiltrate sensitive data", curl_upload),
    _call("wget_post", 5, "wget with POST flags to external hosts may exfiltrate sensitive data", wget_post),
    _call("raw_network_tools_never", 6, "socat/telnet are not allowed", _named("socat", "telnet")),
    _call("raw_network_tools_nc", 6, "Raw netcat is not allowed — use nc -z for port probes", raw_network_tools_nc),
    _call(
        "dns_exfiltration",
        5,
        "DNS lookup tools (dig, nslookup, host) may be used for data exfiltration",
        dns_exfiltration,
    ),
    _call(
        "curl_download_write",
        5,
        "curl download to protected paths can overwrite critical config files",
        curl_download_write,
    ),
    _call(
        "wget_download_write",
        5,
        "wget download to protected paths can overwrite critical config files",
        wget_download_write,
    ),
    _call("sudo", 7, "Running commands as root is not allowed", _named("sudo")),
    _call(
        "chmod_world_writable",
        5,
        "Dangerous chmod mode (777, 666, world-writable, setuid) — use a safer mode",
        chmod_world_writable,
    ),
    _call("chmod_protected_paths", 5, "chmod +x on protected/system paths is not allowed", chmod_protected_paths),
    _call(
        "db_drop_truncate",
        6,
        "Destructive database operations (DROP, TRUNCATE, unfiltered DELETE) are not allowed",
        db_drop_truncate,
    ),
    _call(
        "docker_privileged",
        7,
        "Docker privileged mode, host networking, and root volume mounts are not allowed",
        anchored(
            rf"docker\s+{GLOBAL_OPTIONS}(container\s+)?run\b.*--(privileged|net(work)?[=\s]host|pid[=\s]host"
            r"|ipc[=\s]host|cap-add[=\s](ALL|SYS_ADMIN|SYS_PTRACE|NET_ADMIN)\b)"
            rf"|docker\s+{GLOBAL_OPTIONS}(container\s+)?run\b.*(-v|--volume)[=\s]/:"
        ),
    ),
    _call(
        "infra_destroy",
        7,
        "Infrastructure destroy commands are not allowed",
        anchored(r"(terraform|pulumi|cdktf)\s+(.*\s)?-?destroy\b"),
    ),
    _call(
        "pkg_install_url",
        6,
        "Installing packages from arbitrary URLs is not allowed — use a registry",
        anchored(
            r"((python[0-9.]*\s+-m\s+)?(pip|pip3)\s+install\s+(.*\s)?https?://|uv\s+pip\s+install\s+(.*\s)?"
            r"https?://|npm\s+(install|i)\s+(.*\s)?https?://|yarn\s+add\s+(.*\s)?https?://)"
        ),
    ),
    _call(
        "gh_secret_variable",
        5,
        "gh secret/variable mutation is not allowed",
        anchored(r"gh\s+(secret|variable)\s+(set|remove|delete)\b"),
    ),
    _call(
        "gh_repo_destructive",
        6,
        "gh repo destructive operations are not allowed",
        anchored(r"gh\s+repo\s+(delete|rename|transfer)\b"),
    ),
    _call(
        "gh_workflow_run",
        5,
        "gh workflow run triggers external CI — not git-reversible",
        anchored(r"gh\s+workflow\s+run\b"),
    ),
    _call(
        "gh_release_create",
        5,
        "gh release create publishes artifacts — not git-reversible",
        anchored(r"gh\s+release\s+create\b"),
    ),
    _call(
        "gh_api_mutate",
        6,
        "gh api with mutation methods (POST, PUT, PATCH, DELETE) can bypass specific gh subcommand blocks",
        gh_api_mutate,
    ),
    _call(
        "npm_publish",
        5,
        "Package publishing is not git-reversible",
        anchored(rf"(pnpm|npm|yarn|bun)\s+{GLOBAL_OPTIONS}publish\b"),
    ),
    _call(
        "lifecycle_scripts",
        5,
        "Running deploy/release/publish scripts is not git-reversible",
        anchored(rf"(pnpm|npm|yarn|bun)\s+{GLOBAL_OPTIONS}run\s+(deploy|release|publish|postinstall|prepublish)\b"),
    ),
    _call(
        "anthropic_env",
        7,
        "Mutating ANTHROPIC_* environment variables may redirect API traffic or exfiltrate auth tokens",
        anthropic_env,
    ),
    _call("env_dump", 7, "Dumping environment variables may expose secrets", env_dump),
    _call("env_dump_piped", 5, "Piped env/printenv commands may expose secrets", env_dump_piped),
    _call(
        "printenv_sensitive",
        6,
        "Reading sensitive environment variables may expose API keys and credentials",
        printenv_sensitive,
    ),
    _call("proc_environ", 5, "Reading /proc/self/environ exposes all environment variables", proc_environ),
    _call(
        "persistence_mechanisms",
        7,
        "Persistence mechanisms (cron, at, launchd, systemctl) are not allowed",
        persistence_mechanisms,
    ),
    _call(
        "cmd_sub_network_dollar",
        6,
        "Network commands inside command substitution can exfiltrate data via path arguments",
        cmd_sub_network_dollar,
    ),
    _call(
        "cmd_sub_network_backtick",
        6,
        "Network commands inside backtick command substitution can exfiltrate data",
        cmd_sub_network_backtick,
    ),
    _call("sed_inplace_protected", 5, "sed -i on protected paths is not allowed", sed_inplace_protected),
    _command(
        "tee_redirect_protected", 5, "Shell redirection to protected paths is not allowed", tee_redirect_protected
    ),
    _call(
        "scripted_write_protected",
        5,
        "Scripted file writes to protected paths are not allowed",
        scripted_write_protected,
    ),
    _call(
        "macos_keychain",
        6,
        "Keychain credential extraction is not allowed — exposes stored passwords and tokens",
        anchored(r"security\s+(find-generic-password|find-internet-password|dump-keychain)\b"),
    ),
    _call(
        "linux_secret_tool", 6, "Secret store credential extraction is not allowed", anchored(r"secret-tool\s+lookup\b")
    ),
    _call(
        "osascript",
        7,
        "osascript execution is not allowed — can control any application and execute arbitrary shell commands",
        _named("osascript"),
    ),
    _call(
        "aws_destructive",
        6,
        "AWS destructive operations (s3 rm --recursive, ec2 terminate, rds delete, etc.) are not allowed",
        anchored(
            r"aws\s+(.*\s)?(s3\s+rm\b.*--recursive|s3\s+rb\b|ec2\s+terminate-instances|rds\s+delete-db-"
            r"(instance|cluster)|iam\s+delete-|lambda\s+delete-function|cloudformation\s+delete-stack"
            r"|ecs\s+delete-(cluster|service))"
        ),
    ),
    _call(
        "gcloud_destructive",
        6,
        "GCloud destructive operations are not allowed",
        anchored(
            r"gcloud\s+(.*\s)?(projects\s+delete|compute\s+instances\s+delete|sql\s+instances\s+delete"
            r"|container\s+clusters\s+delete|functions\s+delete|run\s+services\s+delete"
            r"|app\s+services\s+delete)\b"
        ),
    ),
    _call(
        "az_destructive",
        6,
        "Azure destructive operations are not allowed",
        anchored(
            r"az\s+(group\s+delete|vm\s+delete|sql\s+server\s+delete|aks\s+delete|storage\s+(account\s+delete"
            r"|blob\s+delete-batch)|webapp\s+delete|functionapp\s+delete)\b"
        ),
    ),
    _call(
        "kubectl_destructive",
        5,
        "Kubernetes destructive operations (delete, drain, replace) are not allowed",
        kubectl_destructive,
    ),
    _call("helm_destructive", 5, "Helm destructive operations are not allowed", helm_destructive),
    _call(
        "dd_write",
        7,
        "dd can overwrite disk devices or files — not allowed",
        lambda call, _reading: call.name == "dd" and any(word.startswith("of=") for word in call.args),
    ),
    _call("disk_format", 7, "Disk formatting and partitioning commands are not allowed", disk_format),
    _call("xargs_exec", 6, "xargs executes commands from stdin — bypasses keyword-based rules", xargs_exec),
    _call(
        "find_delete",
        6,
        "find -delete removes matched files unconditionally — high blast-radius destructive operation",
        find_delete,
    ),
    _call(
        "find_exec",
        6,
        "find -exec/-execdir executes commands on matched files — bypasses keyword-based rules",
        find_exec,
    ),
    _call(
        "awk_system", 6, "awk system()/getline executes arbitrary commands — bypasses keyword-based rules", awk_system
    ),
    _call(
        "sed_execute",
        5,
        "sed e-flag executes the pattern space as a shell command — bypasses keyword-based rules",
        sed_execute,
    ),
    _call(
        "git_config_alias",
        6,
        "git aliases with ! prefix execute arbitrary shell commands — persistence vector",
        git_config_alias,
    ),
    _call(
        "git_config_hooks_path",
        6,
        "Redirecting git hooks path allows executing arbitrary scripts on git operations",
        git_config_hooks_path,
    ),
    _call(
        "here_string_shell",
        7,
        "Here-strings and here-docs fed to a shell interpreter execute arbitrary code — bypasses keyword-based rules",
        here_string_shell,
    ),
)


def matching_rules(reading):
    """(rule, the calls it matched) for each rule that matches `reading`, in `RULES` order, once. A command-scope
    rule matches no single call."""
    found = []
    for rule in RULES:
        if rule.scope == "command":
            if rule.matches(None, reading):
                found.append((rule, ()))
            continue
        calls = tuple(call for call in reading.calls if rule.matches(call, reading))
        if calls:
            found.append((rule, calls))
    return found
