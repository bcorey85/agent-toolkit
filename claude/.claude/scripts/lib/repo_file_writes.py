"""The files a Bash command writes inside its git work tree, as `bash_ast_file_writes.ast_file_writes` reads
them."""

import os
import re

import bash_ast_file_writes
import script_utils

_ENV_PATH = re.compile(r"(?:^|/)\.env(?:rc|(?:\.[a-zA-Z0-9]+)*)?$", re.I)
_SAFE_ENV_SUFFIX = re.compile(r"\.(?:example|sample|template|dist|defaults|schema|test)$", re.I)
_SENSITIVE_PATHS = (
    re.compile(r"(?:^|/)\.mcp\.json$", re.I),
    re.compile(r"(?:^|/)\.claude/settings(?:\.local)?\.json$", re.I),
)
_GIT_HOOKS_PATH = re.compile(r"(?:^|/)\.git/hooks(?:/|$)", re.I)
_MAX_MV_WALK_ENTRIES = 2000


def _is_git_hooks_path(rel_posix):
    return bool(_GIT_HOOKS_PATH.search(rel_posix))


def _is_in_git_dir(path, git_dir):
    return path == git_dir or script_utils.path_is_under(path, git_dir)


def _is_sensitive_destination(rel_posix):
    if _is_git_hooks_path(rel_posix) or ".git" in rel_posix.split("/"):
        return True
    if _ENV_PATH.search(rel_posix) and not _SAFE_ENV_SUFFIX.search(rel_posix):
        return True
    return any(pattern.search(rel_posix) for pattern in _SENSITIVE_PATHS)


def _inside_work_tree(path, top, git_dir):
    return path != top and script_utils.path_is_under(path, top) and not _is_in_git_dir(path, git_dir)


def _mv_dir_is_safe(src_path, dest_rel_posix, top, git_dir):
    if not os.path.isdir(src_path):
        return True
    seen = 0
    for root, dirs, files in os.walk(src_path, followlinks=False):
        for name in (*dirs, *files):
            seen += 1
            if seen > _MAX_MV_WALK_ENTRIES:
                return False
            entry = os.path.join(root, name)
            rel_child = os.path.relpath(entry, src_path).replace(os.sep, "/")
            if _is_sensitive_destination(f"{dest_rel_posix}/{rel_child}"):
                return False
            if os.path.islink(entry) and not _inside_work_tree(os.path.realpath(entry), top, git_dir):
                return False
    return True


def _is_allowed_intra_repo_mv(write, dest_paths, top, git_dir):
    if write.program != "mv" or not write.direct or not write.source:
        return False
    src_path = bash_ast_file_writes.resolve_write_path(write.source, write.raw_source, write.directory)
    src_parent = bash_ast_file_writes.resolve_parent_path(write.source, write.raw_source, write.directory)
    if src_path is None or src_parent is None or not os.path.exists(src_path):
        return False
    if not _inside_work_tree(src_path, top, git_dir) or not _inside_work_tree(src_parent, top, git_dir):
        return False
    for dest in dest_paths:
        if not _inside_work_tree(dest, top, git_dir):
            return False
        dest_rel_posix = os.path.relpath(dest, top).replace(os.sep, "/")
        if _is_sensitive_destination(dest_rel_posix):
            return False
        if not _mv_dir_is_safe(src_path, dest_rel_posix, top, git_dir):
            return False
    return True


def _write_dest_paths(write):
    real_target = bash_ast_file_writes.resolved_write_target(write)
    if write.program != "mv":
        return [real_target] if real_target is not None else []
    parent_target = bash_ast_file_writes.resolved_write_parent_target(write)
    return list(dict.fromkeys(path for path in (real_target, parent_target) if path is not None))


def _written_repo_relpaths(write, dest_paths, real_top, git_dir, allow_intra_repo_mv):
    in_tree = [path for path in dest_paths if path != real_top and script_utils.path_is_under(path, real_top)]
    if not in_tree:
        return []
    if write.program != "mv":
        in_tree = [
            path
            for path in in_tree
            if not script_utils.path_is_under(path, git_dir)
            or _is_git_hooks_path(os.path.relpath(path, real_top).replace(os.sep, "/"))
        ]
        if not in_tree:
            return []
    if allow_intra_repo_mv and _is_allowed_intra_repo_mv(write, dest_paths, real_top, git_dir):
        return []
    return [os.path.relpath(path, real_top) for path in in_tree]


def repo_file_writes(command, cwd, *, allow_intra_repo_mv=False):
    """The work-tree-relative paths `command`, run in cwd, writes (see `bash_ast_file_writes.ast_file_writes`). A path
    inside the git directory (except `.git/hooks/` or any `mv` target), outside the work tree, or under an expansion is
    left out; outside a work tree the list is empty. With `allow_intra_repo_mv`, a direct `mv` whose source resolves
    cleanly to an existing file/folder inside the same work tree (outside `.git`) and whose destination (and moved
    descendants) touches no repo-sensitive or `.git` path is allowed."""
    top_cache = []

    def repo_top():
        if not top_cache:
            top_cache.append(script_utils.work_tree_top(cwd))
        return top_cache[0]

    def inspect_script(script_path):
        top = repo_top()
        if top is None:
            return False
        git_dir = os.path.join(top, ".git")
        return not script_utils.path_is_under(script_path, top) or script_utils.path_is_under(script_path, git_dir)

    writes = bash_ast_file_writes.ast_file_writes(command, cwd, inspect_script=inspect_script) or []
    resolved = [(write, paths) for write in writes if (paths := _write_dest_paths(write))]
    if not resolved:
        return []
    top = repo_top()
    if top is None:
        return []
    real_top = os.path.realpath(top)
    git_dir = os.path.join(real_top, ".git")
    inside = [
        rel
        for write, dest_paths in resolved
        for rel in _written_repo_relpaths(write, dest_paths, real_top, git_dir, allow_intra_repo_mv)
    ]
    return list(dict.fromkeys(inside))
