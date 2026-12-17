"""Push refspec-expansion checks for gates/git_discipline_gate.py."""

import bash_ast
import git_destructive_calls
import git_subcommand_options
import launched_command


def _node_has_shell_expansion(node):
    """True when `node` holds a `$` or backtick expansion outside single quotes and not backslash-escaped."""
    if node.kind in ("expansion", "simple_expansion", "command_substitution", "arithmetic_expansion"):
        return True
    if node.kind in ("raw_string", "ansi_c_string"):
        return False
    return any(_node_has_shell_expansion(child) for child in node.children)


def _push_positional_nodes(words, nodes):
    positionals = []
    pos = 0
    while pos < len(words):
        word = words[pos]
        if word == "--":
            positionals.extend(nodes[pos + 1 :])
            break
        if word in git_destructive_calls.PUSH_VALUE_OPTIONS:
            pos += 2
            continue
        if not word.startswith("-"):
            positionals.append(nodes[pos])
        pos += 1
    return positionals


def raw_push_has_expanding_refspec(command):
    """True when any `git push` step in `command` has a refspec word holding an unquoted shell expansion."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return False
    for statement in parsed.statements:
        words = list(statement.words)
        nodes = list(statement.word_nodes)
        peeled = launched_command.command_after_wrappers(words)
        if not peeled or not git_subcommand_options.is_git_word(peeled[0]):
            continue
        shift = len(words) - len(peeled)
        peeled_nodes = nodes[shift:]
        _options, index = git_subcommand_options.git_options(peeled)
        if index >= len(peeled) or peeled[index] != "push":
            continue
        positionals = _push_positional_nodes(peeled[index + 1 :], peeled_nodes[index + 1 :])
        if any(_node_has_shell_expansion(node) for node in positionals[1:]):
            return True
    return False
