"""File-state fingerprinting and in-scope write detection for gates/quality_check_cap.py."""

import hashlib
import os
import stat
import subprocess

import bash_ast
import bash_ast_file_writes
import command_words
import reviewed_tree
import script_utils

GIT_TIMEOUT_SECONDS = 5
MAX_WALK_FILES = 2000
MAX_FILE_HASH_BYTES = 256 * 1024
MAX_TOTAL_HASH_BYTES = 8 * 1024 * 1024
SKIP_DIRS = frozenset(
    {
        ".git",
        "__pycache__",
        "node_modules",
        ".venv",
        "venv",
        "target",
        "build",
        "dist",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".tox",
        ".eggs",
        ".cache",
    }
)
SKIP_FILE_SUFFIXES = (".pyc", ".pyo")
SKIP_FILE_NAMES = frozenset({".coverage"})
SKIP_SYSTEM_PREFIXES = (
    "/usr/",
    "/bin/",
    "/sbin/",
    "/lib/",
    "/lib64/",
    "/etc/",
    "/opt/",
    "/System/",
    "/dev/",
    "/proc/",
    "/sys/",
)


def _unwalkable_roots():
    roots = {"/", os.path.realpath("/"), os.path.realpath(os.path.expanduser("~"))}
    for temp_root in ("/tmp", "/var/tmp", "/private/tmp", "/private/var/tmp"):
        roots.add(temp_root)
        roots.add(os.path.realpath(temp_root))
    return roots


def _hash_one_file(digest, label, path, budget_left):
    digest.update(label.encode("utf-8", "surrogateescape") + b"\0")
    try:
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode):
            digest.update(b"symlink\0" + os.fsencode(os.readlink(path)) + b"\0")
            return budget_left
        if not stat.S_ISREG(info.st_mode):
            digest.update(f"special\0{info.st_mode}\0{info.st_size}\0{info.st_mtime_ns}\0".encode("ascii"))
            return budget_left
        if info.st_size <= MAX_FILE_HASH_BYTES and info.st_size <= budget_left:
            with open(path, "rb") as handle:
                content_digest = hashlib.sha256(handle.read()).hexdigest().encode("ascii")
            digest.update(b"data\0" + content_digest + b"\0")
            return budget_left - info.st_size
        digest.update(f"stat\0{info.st_size}\0{info.st_mtime_ns}\0".encode("ascii"))
    except OSError:
        digest.update(b"unreadable\0")
    return budget_left


def dir_state_hash(directory):
    """Bounded content/stat fingerprint of `directory` for non-git trees, or None when unwalkable or too large."""
    real_dir = os.path.realpath(directory)
    if not os.path.isdir(real_dir) or real_dir in _unwalkable_roots():
        return None
    digest = hashlib.sha256()
    files_seen = 0
    budget_left = MAX_TOTAL_HASH_BYTES
    for root, dirs, files in os.walk(real_dir):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
        for name in sorted(files):
            if name in SKIP_FILE_NAMES or name.endswith(SKIP_FILE_SUFFIXES):
                continue
            full_path = os.path.join(root, name)
            files_seen += 1
            if files_seen > MAX_WALK_FILES:
                return None
            rel = os.path.relpath(full_path, real_dir)
            budget_left = _hash_one_file(digest, rel, full_path, budget_left)
    return "dir:" + digest.hexdigest()


def _git_state_hash_for_top(top):
    found = reviewed_tree.fingerprint_base(top, timeout=GIT_TIMEOUT_SECONDS)
    if found is None:
        return None
    head, base = found
    try:
        return head + ":" + reviewed_tree.tree_fingerprint(top, base=base, timeout=GIT_TIMEOUT_SECONDS)
    except reviewed_tree.TreeFingerprintError:
        return None


def git_state_hash(cwd):
    """HEAD and the tree fingerprint (lib/reviewed_tree.py) for the git repo holding `cwd`, or None."""
    top = script_utils.repo_root(cwd, timeout=GIT_TIMEOUT_SECONDS)
    return None if top is None else _git_state_hash_for_top(top)


def _raw_path_candidates(assignments, words):
    raw = []
    for word in assignments:
        _, sep, value = word.partition("=")
        if not sep or not value:
            continue
        raw.append(value)
        if os.pathsep in value:
            raw.extend(part for part in value.split(os.pathsep) if part)
    for word in words[1:]:
        if not word:
            continue
        if word.startswith("-"):
            _, sep, value = word.partition("=")
            if sep and value:
                raw.append(value)
            continue
        raw.append(word.split("::", 1)[0])
    return raw


def _is_git_ignored(repo_top, real_path):
    rel = os.path.relpath(real_path, repo_top)
    try:
        done = subprocess.run(
            ["git", "-C", repo_top, "check-ignore", "-q", "--", rel],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def _path_is_usable(real_path, expanded, require_exists):
    if require_exists:
        return os.path.exists(real_path)
    return os.path.exists(real_path) or os.path.isabs(expanded) or "/" in expanded or os.sep in expanded


def _covered_by_base_tree(real_path, real_cwd, repo_top):
    if repo_top is None:
        return real_path == real_cwd or script_utils.path_is_under(real_path, real_cwd)
    return real_path == repo_top or (
        script_utils.path_is_under(real_path, repo_top) and not _is_git_ignored(repo_top, real_path)
    )


def referenced_paths(cwd, assignments, words, redirect_files=(), repo_top=None, *, require_exists=True):
    """Sorted real paths referenced in `assignments` or `words` that are not already covered by `repo_top`'s git
    fingerprint (or `cwd` when non-git)."""
    unwalkable = _unwalkable_roots()
    excluded = {os.path.realpath(path) for path in redirect_files}
    real_cwd = os.path.realpath(cwd)
    found = set()
    for token in _raw_path_candidates(assignments, words):
        expanded = command_words.path_word(token)
        if not expanded:
            continue
        real_path = os.path.realpath(os.path.join(cwd, expanded))
        if real_path in excluded or real_path in unwalkable or real_path.startswith(SKIP_SYSTEM_PREFIXES):
            continue
        if not _path_is_usable(real_path, expanded, require_exists):
            continue
        if _covered_by_base_tree(real_path, real_cwd, repo_top):
            continue
        found.add(real_path)
    return sorted(found)


def check_state_hash(cwd, assignments=(), words=(), redirect_files=()):
    """Unified tree/file state fingerprint for a check run: git tree hash inside a repo, bounded directory hash
    outside a repo, plus hashes of any referenced external or gitignored paths."""
    top = script_utils.repo_root(cwd, timeout=GIT_TIMEOUT_SECONDS)
    real_top = os.path.realpath(top) if top is not None else None
    base = _git_state_hash_for_top(top) if top is not None else dir_state_hash(cwd)
    extras = referenced_paths(cwd, assignments, words, redirect_files, real_top)
    if not extras:
        return base
    digest = hashlib.sha256()
    budget_left = MAX_TOTAL_HASH_BYTES
    for extra in extras:
        if os.path.isdir(extra):
            sub_hash = dir_state_hash(extra) or "unwalked"
            digest.update(extra.encode("utf-8", "surrogateescape") + b"\0" + sub_hash.encode("ascii") + b"\0")
        else:
            budget_left = _hash_one_file(digest, extra, extra, budget_left)
    return f"{base or 'none'}|refs:{digest.hexdigest()}"


def _byte_to_char_offset(command, byte_offset):
    if byte_offset < 0 or command.isascii():
        return byte_offset
    return len(bash_ast.encode_source(command)[:byte_offset].decode("utf-8", "replace"))


def _write_statement_index(parsed, char_start):
    for statement in parsed.statements:
        if statement.span.start <= char_start < statement.span.end:
            return statement.index
        if any(redirect.span.start <= char_start < redirect.span.end for redirect in statement.redirects):
            return statement.index
    return None


def _path_in_roots(path, roots):
    return any(path == root or script_utils.path_is_under(path, root) for root in roots)


def _target_in_check_scope(target, real_top, cwd_root, ref_roots):
    if _path_in_roots(target, ref_roots):
        return True
    if cwd_root is not None and _path_in_roots(target, (cwd_root,)):
        return True
    if real_top is None or not _path_in_roots(target, (real_top,)):
        return False
    git_dir = os.path.join(real_top, ".git")
    if target == git_dir or script_utils.path_is_under(target, git_dir):
        return False
    return not _is_git_ignored(real_top, target)


def statement_writes(command, cwd, parsed):
    """List of (statement_index, resolved_target_path) for every file write in `command`."""
    writes = bash_ast_file_writes.ast_file_writes(command, cwd, inspect_script=lambda _path: True) or []
    found = []
    for write in writes:
        char_start = _byte_to_char_offset(command, write.start)
        stmt_idx = _write_statement_index(parsed, char_start)
        if stmt_idx is None:
            continue
        target = bash_ast_file_writes.resolved_write_target(write)
        if target is None or target == "/dev/null":
            continue
        found.append((stmt_idx, target))
    return found


def check_follows_in_scope_write(parsed, indexed_writes, check_index, cwd, assignments, words, redirect_files):
    """True when a preceding statement that `check_index` runs only after success of (`&&`) writes a file inside the
    check's repo root (excluding `.git` and gitignored files unless explicitly referenced), non-git cwd, or referenced
    paths (excluding `/dev/null` and the check's own redirects)."""
    if not indexed_writes:
        return False
    top = script_utils.repo_root(cwd, timeout=GIT_TIMEOUT_SECONDS)
    real_top = os.path.realpath(top) if top is not None else None
    real_cwd = os.path.realpath(cwd)
    cwd_root = None if real_top is not None or real_cwd in _unwalkable_roots() else real_cwd
    ref_roots = referenced_paths(cwd, assignments, words, redirect_files, real_top, require_exists=False)
    if real_top is None and cwd_root is None and not ref_roots:
        return False
    excluded = {os.path.realpath(path) for path in redirect_files}
    for stmt_idx, target in indexed_writes:
        if stmt_idx == check_index or target in excluded:
            continue
        if not bash_ast.runs_only_after_success(parsed, stmt_idx, check_index):
            continue
        if _target_in_check_scope(target, real_top, cwd_root, ref_roots):
            return True
    return False
