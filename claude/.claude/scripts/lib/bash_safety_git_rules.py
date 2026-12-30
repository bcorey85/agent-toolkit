"""The Bash safety gate's git rules: force pushes, pushes to main, skipped hooks, discarded work, and config that
runs code."""

import posixpath
import re

from bash_call_operands import COMMIT_VALUE_LETTERS, COMMIT_VALUE_OPTIONS, git_parts, is_git, operands
from handed_words import first_operand_index, split_cluster

PUSH_VALUE_OPTIONS = frozenset({"-o", "--push-option", "--repo", "--receive-pack", "--exec"})


def git_force_push(call, _reading):
    if not is_git(call, "push"):
        return False
    _subcommand, args, _configs = git_parts(call)
    clusters = [split_cluster(word, "o")[0] for word in args if word.startswith("-") and not word.startswith("--")]
    if any(word.startswith("--force") for word in args) or any("f" in cluster for cluster in clusters):
        return True
    if "--mirror" in args:
        return "--dry-run" not in args and not any("n" in cluster for cluster in clusters)
    return any(word.startswith("+") for word in _pushed_refs(args))


def git_reset_clean(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, _configs = git_parts(call)
    if subcommand == "reset":
        return "--hard" in args
    if subcommand == "clean":
        clusters = _clean_clusters(args)
        if "--dry-run" in args or any("n" in cluster for cluster in clusters):
            return False
        return "--force" in args or any("f" in cluster for cluster in clusters)
    if subcommand in ("checkout", "restore"):
        return any(_is_whole_tree(path) for path in _pathspecs(subcommand, args))
    return False


def _clean_clusters(args):
    """The flag letters of each short option word of a clean, cut where `-e` starts its exclude pattern."""
    clusters = []
    skip = False
    for word in args:
        if skip:
            skip = False
            continue
        if word.startswith("-") and not word.startswith("--") and len(word) > 1:
            flags, letter, value = split_cluster(word, "e")
            clusters.append(flags)
            skip = bool(letter) and not value
    return clusters


def _is_whole_tree(path):
    return posixpath.normpath(path) == "."


def _pathspecs(subcommand, args):
    """The paths a checkout or restore writes over: what follows `--`, or else its operands past the option values
    (and, for checkout, past the branch it names)."""
    if "--" in args:
        return args[args.index("--") + 1 :]
    if subcommand == "checkout":
        value_options = {"-b", "-B", "--orphan", "-t", "--track", "--conflict"}
    else:
        value_options = {"-s", "--source"}
    paths = args[first_operand_index(args, value_options) :]
    if subcommand == "checkout" and paths and not _is_whole_tree(paths[0]):
        return paths[1:]
    return paths


def _pushed_refs(args):
    """The refspecs of a push, each brace expansion `{a,b}` read as its words. The first operand names the remote
    unless `--repo` names it."""
    positional = []
    skip = False
    for word in args:
        if skip:
            skip = False
            continue
        if word in PUSH_VALUE_OPTIONS:
            skip = True
            continue
        positional.append(word)
    names_repo = any(word == "--repo" or word.startswith("--repo=") for word in args)
    refs = operands(positional) if names_repo else operands(positional)[1:]
    return [variant for ref in refs for variant in _brace_variants(ref)]


def _brace_variants(word, limit=64):
    match = re.match(r"^(.*?)\{([^{}]*,[^{}]*)\}(.*)$", word)
    if not match:
        return [word]
    variants = []
    for alternative in match.group(2).split(","):
        variants.extend(_brace_variants(match.group(1) + alternative + match.group(3), limit))
    return variants[:limit]


def git_push_main(call, _reading):
    if not is_git(call, "push"):
        return False
    _subcommand, args, _configs = git_parts(call)
    for refspec in _pushed_refs(args):
        destination = refspec.lstrip("+").split(":")[-1]
        destination = destination.removeprefix("refs/").removeprefix("heads/")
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
    """The flag letters of each short option word of a commit, cut where a value-taking letter (`-m`, `-F`, `-C`,
    `-c`, `-t`) starts its value; `-S` takes its key only in the same word."""
    clusters = []
    skip = False
    for word in args:
        if skip:
            skip = False
            continue
        if word == "--":
            break
        if word.startswith("-") and not word.startswith("--") and len(word) > 1:
            flags, letter, value = split_cluster(word, COMMIT_VALUE_LETTERS + "S")
            clusters.append(flags)
            skip = bool(letter) and letter in COMMIT_VALUE_LETTERS and not value
    return clusters


def git_config_alias(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, configs = git_parts(call)
    if any(config.lower().startswith("alias.") for config in configs):
        return True
    return subcommand == "config" and any(word.lower().startswith("alias.") for word in args)


def git_config_hooks_path(call, _reading):
    if call.name != "git":
        return False
    subcommand, args, configs = git_parts(call)
    if any(config.lower().startswith("core.hookspath=") for config in configs):
        return True
    if subcommand != "config":
        return False
    words = list(args)
    return any(word.lower() == "core.hookspath" and index + 1 < len(words) for index, word in enumerate(words))


def git_read_files(call):
    """The files a `git diff --no-index` or `git grep --no-index` reads outside the repository."""
    subcommand, args, _configs = git_parts(call)
    if "--no-index" not in args:
        return []
    paths = operands(args)
    if subcommand == "diff":
        return paths
    if subcommand != "grep":
        return []
    pattern_given = any(re.match(r"^(-[^-]*[ef]|--regexp|--file)", word) for word in args)
    return paths if pattern_given else paths[1:]
