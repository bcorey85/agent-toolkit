"""The files a Bash command writes inside a git work tree, as `bash_ast_file_writes.ast_file_writes` reads
them."""

import os
import re

import bash_ast_file_writes
import hook_input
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


def _is_left_out(top):
    # Like a work tree in a temp dir, a bench repo is not judged unless it is the cwd's own.
    if hook_input.is_under_temp_dir(top):
        return True

    bench_root = str(script_utils.bench_repos_root())
    return script_utils.path_is_under(top, bench_root)


class _WorkTrees:
    """The work trees a command's writes are judged against. Git is asked at most once per folder."""

    def __init__(self, cwd):
        self._cwd = cwd
        self._tops = {}

    def _top_of(self, folder):
        if folder not in self._tops:
            self._tops[folder] = script_utils.work_tree_top(folder)
        return self._tops[folder]

    def own(self):
        return self._top_of(self._cwd)

    def judging(self, path):
        """The top of the work tree that judges a write to `path`, or None when none does."""
        own_top = self.own()
        if own_top is not None and script_utils.path_is_under(path, own_top):
            return own_top

        folder = script_utils.nearest_existing_folder(os.path.dirname(path))
        parts = folder.split(os.sep)
        # Git names no work tree from inside a git dir, so ask from the folder that holds it.
        if ".git" in parts:
            folder = os.sep.join(parts[: parts.index(".git")])
        top = self._top_of(folder)
        if top is None or (top != own_top and _is_left_out(top)):
            return None
        return top


def _is_judged_write(write, path, dest_paths, top, allow_intra_repo_mv):
    if path == top or not script_utils.path_is_under(path, top):
        return False
    git_dir = os.path.join(top, ".git")
    if write.program != "mv" and script_utils.path_is_under(path, git_dir):
        rel_posix = os.path.relpath(path, top).replace(os.sep, "/")
        if not _is_git_hooks_path(rel_posix):
            return False
    return not (allow_intra_repo_mv and _is_allowed_intra_repo_mv(write, dest_paths, top, git_dir))


def _is_scripts_own_write(write, top, trees):
    if not write.script:
        return False
    script_top = trees.judging(write.script)
    if script_top != top:
        return False
    git_dir = os.path.join(top, ".git")
    return not script_utils.path_is_under(write.script, git_dir)


def repo_file_writes(command, cwd, *, allow_intra_repo_mv=False):
    """The files `command`, run in cwd, writes (see `bash_ast_file_writes.ast_file_writes`): a path in the cwd's work
    tree relative to its top, a path in another work tree (none in a temp dir or the bench repos folder) as an
    absolute path. A path inside a git directory (except `.git/hooks/` or any `mv` target), outside every work tree, or
    under an expansion is left out, as is a Python script's write into the work tree that holds the script. With
    `allow_intra_repo_mv`, a direct `mv` whose source resolves cleanly to an existing file/folder inside the
    destination's work tree (outside `.git`) and whose destination (and moved descendants) touches no repo-sensitive
    or `.git` path is allowed."""
    trees = _WorkTrees(cwd)
    writes = bash_ast_file_writes.ast_file_writes(command, cwd) or []
    written = []
    for write in writes:
        dest_paths = _write_dest_paths(write)
        for path in dest_paths:
            top = trees.judging(path)
            if top is None or not _is_judged_write(write, path, dest_paths, top, allow_intra_repo_mv):
                continue
            if _is_scripts_own_write(write, top, trees):
                continue
            written.append(os.path.relpath(path, top) if top == trees.own() else path)
    return list(dict.fromkeys(written))
