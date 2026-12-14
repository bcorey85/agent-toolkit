"""The files a Bash command writes inside its git work tree, as `bash_ast_file_writes.ast_file_writes` reads
them."""

import os

import bash_ast_file_writes
import script_utils


def _target_path(write):
    # The absolute path of the write, or None when its target, or the folder of a relative target, cannot be read. A
    # copy into a folder writes the source's name inside it.
    path = bash_ast_file_writes.resolve_write_path(write.target, write.raw_target, write.directory)
    if path is None or not write.source_name:
        return path
    if write.target.endswith("/") or os.path.isdir(path):
        return os.path.join(path, write.source_name)
    return path


def repo_file_writes(command, cwd):
    """The work-tree-relative paths `command`, run in cwd, writes (see `bash_ast_file_writes.ast_file_writes`). A path
    inside the git directory, outside the work tree, or under an expansion is left out; outside a work tree the list
    is empty."""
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
    target_paths = [path for path in map(_target_path, writes) if path]
    if not target_paths:
        return []
    top = repo_top()
    if top is None:
        return []
    git_dir = os.path.join(top, ".git")
    inside = []
    for path in target_paths:
        if path == top or not script_utils.path_is_under(path, top) or script_utils.path_is_under(path, git_dir):
            continue
        inside.append(os.path.relpath(path, top))
    return list(dict.fromkeys(inside))
