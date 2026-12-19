"""Gate pilot build 2: which of the Bash safety gate's rules log and pass under auto mode, and what stands in for them.

The 12 bypass guards and 32 target rules hand over to auto mode's classifier; the 4 command rules hand over to the
`permissions.deny` entries below, so they keep blocking when an entry is missing or the command runs a command handed
to it, which a deny entry cannot read, or when no entry matches the call as written.
"""

import re

from bash_safety_patterns import RUNNERS_OF_HANDED_COMMANDS, RUNNERS_WHEN_HANDING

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


def runs_handed_command(reading):
    """True when the command starts a program that runs another command handed to it: a permission rule cannot
    read inside one."""
    runners = RUNNERS_OF_HANDED_COMMANDS | RUNNERS_WHEN_HANDING
    return any(call.name in RUNNERS_OF_HANDED_COMMANDS or call.handed_by in runners for call in reading.calls)


def deny_entry_stands_in(calls, reading):
    """True when a `permissions.deny` entry matches each of `calls` as written and no part of the command hands a
    command on. A spelling no entry matches (`git push -uf`), a command word taken from a variable, or a call a shell,
    alias or other runner of handed commands runs keeps the gate's block."""
    if not calls or runs_handed_command(reading):
        return False
    return all(call.handed_by != "$" and _matches_an_entry(" ".join(call.raw)) for call in calls)


def _entry_pattern(entry):
    body = entry[len("Bash(") : -1]
    return re.compile("^" + ".*".join(re.escape(part) for part in body.split("*")) + "$", re.DOTALL)


def _matches_an_entry(text):
    return any(pattern.match(text) for pattern in ENTRY_PATTERNS)


ENTRY_PATTERNS = tuple(_entry_pattern(entry) for entry in PERMISSION_DENY_ENTRIES)
