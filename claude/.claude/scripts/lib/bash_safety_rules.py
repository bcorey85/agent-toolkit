"""The Bash safety gate's rules, each judged on the calls `bash_calls.read_calls` finds.

A rule reads one call at a time (`scope="call"`) or the whole command (`scope="command"`). Rules run in `RULES` order;
the first that matches is the one a block names. `MOVED_RULES` names the rules that, under auto mode, log a shadow row
and pass (gate pilot build 2); `COMMAND_RULES` are the moved rules a `permissions.deny` entry stands in for.
"""

import re
from collections.abc import Callable
from typing import NamedTuple

from bash_call_operands import (
    COMMIT_VALUE_OPTIONS,
    anchored,
    git_parts,
    is_git,
    operands,
    program_parts,
    read_files,
    search_parts,
    short_clusters,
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
    FIND_DELETE_SAFE,
    HISTORY_FILE,
    HISTORY_READERS,
    INLINE_SAFE,
    INTERPRETER,
    LOCAL_URL,
    NETWORK_TOOLS,
    PROTECTED,
    PROTECTED_DOWNLOAD,
    READERS,
    RM_SAFE,
    RUNNERS_OF_HANDED_COMMANDS,
    SAFE_FIND_EXEC,
    SAFE_RUNS,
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
        if word in ("--eval", "--command", "--print", "-e", "-p", "-E") or _code_cluster(name, cluster):
            if index + 1 < len(args):
                codes.append(args[index + 1])
            return True, codes, False, False
        if name.startswith("python") and word == "-m":
            return False, codes, True, False
        if (name.startswith("python") and word in ("-W", "-X")) or (name == "node" and word in ("-r", "--require")):
            index += 2
            continue
        index += 1
    after = args[index:]
    if after[:1] == ["--"]:
        after = after[1:]
    version_only = any(word in ("-V", "--version", "-h", "--help", "-v") for word in args[:index])
    has_operand = bool(after) and after[0] not in STDIN_OPERANDS and not after[0].startswith("<(")
    return False, codes, has_operand, version_only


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
    return inline and not INLINE_SAFE.search(" ".join(call.args))


def interpreter_stdin(call, _reading):
    if not INTERPRETER.match(call.name):
        return False
    inline, _codes, has_operand, version_only = _interpreter_flags(call)
    return not inline and not has_operand and not version_only


def rsync_remote(call, _reading):
    if call.name != "rsync":
        return False
    for word in call.args:
        if "$" in word and ":" in word:
            return True
        if re.match(r"^[^-/:\s][^/:\s]*:", word):
            return True
        if re.match(r"^(--rsh|--del(ete[^\s]*)?($|=)|--remove-source-files)", word):
            return True
    return any("e" in cluster for cluster in short_clusters(call.args))


def cat_creds(call, _reading):
    if call.name not in READERS:
        return False
    return any(CREDENTIAL_FILE.search(path) and not CREDENTIAL_FILE_EXAMPLE.search(path) for path in read_files(call))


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


def git_force_push(call, _reading):
    if not is_git(call, "push"):
        return False
    _subcommand, args, _configs = git_parts(call)
    if any(word.startswith("--force") for word in args):
        return True
    if any("f" in cluster for cluster in short_clusters(args)):
        return True
    return any(word.startswith("+") for word in operands(args))


def git_reset_clean(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, _configs = git_parts(call)
    if subcommand == "reset":
        return "--hard" in args
    if subcommand == "clean":
        return "--force" in args or any("f" in cluster for cluster in short_clusters(args))
    if subcommand == "checkout":
        return "--" in args and "." in args[args.index("--") + 1 :]
    if subcommand == "restore":
        rest = [word for word in args if word not in ("--staged", "--worktree", "-S", "-W")]
        return rest == ["."]
    return False


def _pushed_refs(args):
    positional = operands(args)
    return positional[1:]


def git_push_main(call, _reading):
    if not is_git(call, "push"):
        return False
    _subcommand, args, _configs = git_parts(call)
    for refspec in _pushed_refs(args):
        destination = refspec.lstrip("+").split(":")[-1]
        destination = destination.removeprefix("refs/heads/")
        if destination.lower() in ("main", "master"):
            return True
    return False


def git_no_verify(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, _configs = git_parts(call)
    if subcommand not in ("commit", "push", "merge"):
        return False
    previous = ""
    for word in args:
        if word == "--no-verify" and previous not in COMMIT_VALUE_OPTIONS:
            return True
        previous = word
    if subcommand == "commit":
        return any("n" in cluster for cluster in _commit_clusters(args))
    return False


def _commit_clusters(args):
    """The short option clusters of a commit, cut where a value-taking letter (`-m`, `-F`, `-C`, `-c`, `-t`, `-S`)
    starts its value."""
    clusters = []
    skip = False
    for word in args:
        if skip:
            skip = False
            continue
        if word == "--":
            break
        if word.startswith("-") and not word.startswith("--") and len(word) > 1:
            cluster = re.split(r"[mFCctS]", word[1:], maxsplit=1)[0]
            clusters.append(cluster)
            skip = word[-1] in "mFCctS" and word[1:].find(word[-1]) == len(word) - 2
    return clusters


def rm_recursive_force(call, reading):
    if call.name != "rm":
        return False
    recursive = any("r" in cluster.lower() for cluster in short_clusters(call.args)) or any(
        re.match(r"^--r(e(c(u(r(s(i(ve?)?)?)?)?)?)?)?$", word) for word in call.args
    )
    if not recursive:
        return False
    paths = operands(call.args)
    return not paths or not all(RM_SAFE.search(f" /{reading.expand(path)}/ ") for path in paths)


def _is_shell(call):
    return call.name in SHELLS


def pipe_shell(call, _reading):
    if not _is_shell(call) or not call.piped_in:
        return False
    return reads_stdin_script(call.args) or runs_command_string(call.args)


def _curl_output(call):
    values = values_of_options(call.args, ("-o", "--output"))
    for index, word in enumerate(call.args):
        if re.match(r"^-[a-zA-Z]+o$", word) and index + 1 < len(call.args):
            values.append(call.args[index + 1])
    return values


def _wget_output(call):
    values = values_of_options(call.args, ("-O", "--output-document"))
    for index, word in enumerate(call.args):
        if re.match(r"^-[a-zA-Z]+O$", word) and index + 1 < len(call.args):
            values.append(call.args[index + 1])
        if re.match(r"^-O.+", word):
            values.append(word[2:])
    return values


def download_then_execute(_call, reading):
    downloads = any(
        (call.name == "curl" and _curl_output(call)) or (call.name == "wget" and _wget_output(call))
        for call in reading.calls
    )
    if not downloads:
        return False
    return any(call.name in ("bash", "sh", "dash", "zsh", "ksh") and call.args for call in reading.calls)


def _talks_to_local_host(call):
    return any(LOCAL_URL.search(word + " ") for word in call.args)


def curl_upload(call, _reading):
    if call.name != "curl":
        return False
    upload = any(
        re.match(r"^(--data|--upload-file|--form|-d|-F|-T)", word) or re.match(r"^-[a-zA-Z]*[dFT]$", word)
        for word in call.args
    )
    return upload and not _talks_to_local_host(call)


def wget_post(call, _reading):
    if call.name != "wget":
        return False
    post = any(re.match(r"^--post-(data|file)", word) for word in call.args)
    return post and not _talks_to_local_host(call)


def raw_network_tools_nc(call, _reading):
    if call.name not in ("nc", "ncat"):
        return False
    return not any("z" in cluster for cluster in short_clusters(call.args))


def dns_exfiltration(call, _reading):
    if call.name not in ("dig", "nslookup", "host"):
        return False
    return any("$(" in word or "`" in word for word in call.raw[1:])


def curl_download_write(call, _reading):
    return call.name == "curl" and any(PROTECTED_DOWNLOAD.search(path) for path in _curl_output(call))


def wget_download_write(call, _reading):
    return call.name == "wget" and any(PROTECTED_DOWNLOAD.search(path) for path in _wget_output(call))


def _chmod_parts(call):
    paths = operands(call.args)
    if not paths:
        return "", []
    return paths[0], paths[1:]


def chmod_world_writable(call, _reading):
    if call.name != "chmod":
        return False
    mode, _paths = _chmod_parts(call)
    return bool(re.match(r"(777|666|a\+[rwx]|o\+[rwx]|\+s)\b", mode))


def chmod_protected_paths(call, _reading):
    if call.name != "chmod":
        return False
    mode, paths = _chmod_parts(call)
    if not re.match(r"(\+x|[0-7]*[1357])\b", mode):
        return False
    return any(PROTECTED.search(path) for path in paths)


def db_drop_truncate(call, _reading):
    runs_a_client = call.name in DB_CLIENTS or (
        call.name in CONTAINER_RUNNERS and any(command_name(word) in DB_CLIENTS for word in call.args)
    )
    if not runs_a_client:
        return False
    return any(SQL_DESTRUCTIVE.search(text) for text in (*call.args, *call.stdin_texts))


def anthropic_env(call, _reading):
    names = [name for name, _value in call.assignments]
    if call.name in DECLARATIONS or call.name == "env":
        names.extend(word.split("=", 1)[0] for word in call.args if "=" in word)
    return any(ANTHROPIC_VARIABLE.match(name) for name in names)


def env_dump(call, _reading):
    return call.name in ("env", "printenv", "set") and len(call.argv) == 1 and not call.piped_out


def env_dump_piped(call, _reading):
    return call.name in ("env", "printenv") and len(call.argv) == 1 and call.piped_out


def printenv_sensitive(call, _reading):
    return call.name == "printenv" and any(SENSITIVE_VARIABLE.search(word) for word in call.args)


def proc_environ(call, _reading):
    if call.name not in ENVIRON_READERS:
        return False
    return any(re.search(r"/proc/(self|\$\$|[0-9]+)/environ", path) for path in read_files(call))


def persistence_mechanisms(call, _reading):
    args = call.args
    if call.name == "crontab":
        return "-e" in args or bool(operands(args))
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
        "i" in cluster.split(".")[0] for cluster in short_clusters(call.args)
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


def kubectl_destructive(call, _reading):
    if call.name != "kubectl":
        return False
    value_options = ("-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "-s", "--server")
    return subcommand_after(call.args, value_options) in ("delete", "drain", "replace")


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


def find_delete(call, reading):
    if call.name != "find" or "-delete" not in call.args:
        return False
    paths = _find_start_paths(call.args)
    return not paths or not all(FIND_DELETE_SAFE.search(f" /{reading.expand(path)}/ ") for path in paths)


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


def git_config_alias(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, _configs = git_parts(call)
    return subcommand == "config" and any(word.lower().startswith("alias.") for word in args)


def git_config_hooks_path(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, _configs = git_parts(call)
    if subcommand != "config":
        return False
    words = list(args)
    return any(word.lower() == "core.hookspath" and index + 1 < len(words) for index, word in enumerate(words))


def here_string_shell(call, _reading):
    if not _is_shell(call) or not call.stdin_texts:
        return False
    return reads_stdin_script(call.args) and not runs_command_string(call.args)


def _named(*names):
    wanted = frozenset(names)
    return lambda call, _reading: call.name in wanted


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
            r"docker\s+(container\s+)?run\b.*--(privileged|net(work)?=host|network\s+host|pid=host|ipc=host"
            r"|cap-add\s+(ALL|SYS_ADMIN|SYS_PTRACE|NET_ADMIN)\b)|docker\s+(container\s+)?run\b.*-v\s+/:/"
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
        anchored(r"gh\s+api\b.*(-X\s*(POST|PUT|PATCH|DELETE)\b|--method[\s=](POST|PUT|PATCH|DELETE)\b|--input\b)"),
    ),
    _call("npm_publish", 5, "Package publishing is not git-reversible", anchored(r"(pnpm|npm|yarn|bun)\s+publish\b")),
    _call(
        "lifecycle_scripts",
        5,
        "Running deploy/release/publish scripts is not git-reversible",
        anchored(r"(pnpm|npm|yarn|bun)\s+run\s+(deploy|release|publish|postinstall|prepublish)\b"),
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

BYPASS_GUARD_RULES = frozenset(
    [
        "indirect_shell",
        "eval",
        "exec_shell",
        "source_dot",
        "interpreter_inline",
        "interpreter_stdin",
        "grep_cred_patterns",
        "xargs_exec",
        "find_exec",
        "awk_system",
        "sed_execute",
        "here_string_shell",
    ]
)
COMMAND_RULES = frozenset(["git_push_main", "git_force_push", "git_no_verify", "sudo"])
TARGET_RULES = frozenset(
    [
        "rm_recursive_force",
        "git_reset_clean",
        "find_delete",
        "db_drop_truncate",
        "dd_write",
        "env_dump_piped",
        "curl_upload",
        "wget_post",
        "dns_exfiltration",
        "raw_network_tools_nc",
        "raw_network_tools_never",
        "ssh_scp_rsync",
        "rsync_remote",
        "cmd_sub_network_dollar",
        "cmd_sub_network_backtick",
        "pipe_shell",
        "download_then_execute",
        "pkg_install_url",
        "persistence_mechanisms",
        "anthropic_env",
        "lifecycle_scripts",
        "git_config_alias",
        "git_config_hooks_path",
        "sed_inplace_protected",
        "tee_redirect_protected",
        "scripted_write_protected",
        "curl_download_write",
        "wget_download_write",
        "chmod_protected_paths",
        "chmod_world_writable",
        "cat_creds",
        "shell_history_read",
    ]
)
MOVED_RULES = BYPASS_GUARD_RULES | COMMAND_RULES | TARGET_RULES
PERMISSION_DENY_ENTRIES = (
    "Bash(sudo *)",
    "Bash(*/sudo *)",
    "Bash(git push --force*)",
    "Bash(git push * --force*)",
    "Bash(git push -f*)",
    "Bash(git push * -f*)",
    "Bash(git * push --force*)",
    "Bash(git * push * --force*)",
    "Bash(git * push -f*)",
    "Bash(git * push * -f*)",
    "Bash(git push * +*)",
    "Bash(git * push * +*)",
    "Bash(git push * --delete *)",
    "Bash(git push * main)",
    "Bash(git push * main *)",
    "Bash(git push * master)",
    "Bash(git push * master *)",
    "Bash(git push *:main*)",
    "Bash(git push *:master*)",
    "Bash(git * push * main)",
    "Bash(git * push * main *)",
    "Bash(git * push * master)",
    "Bash(git * push * master *)",
    "Bash(git * push *:main*)",
    "Bash(git * push *:master*)",
    "Bash(git * --no-verify*)",
    "Bash(git commit -n *)",
    "Bash(git commit * -n *)",
)


def matching_rules(reading):
    """Each rule that matches `reading`, in `RULES` order, once."""
    found = []
    for rule in RULES:
        if rule.scope == "command":
            if rule.matches(None, reading):
                found.append(rule)
            continue
        if any(rule.matches(call, reading) for call in reading.calls):
            found.append(rule)
    return found


def runs_handed_command(reading):
    """True when the command starts a program that runs another command handed to it: a permission rule cannot
    read inside one."""
    return any(call.name in RUNNERS_OF_HANDED_COMMANDS for call in reading.calls)
