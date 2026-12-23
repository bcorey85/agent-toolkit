"""finding_paths.py: matching repo-relative paths inside review findings and prose."""

import pathlib


def path_has_tail(path, tail):
    """True when `path` is `tail` or ends with `/` and `tail`."""
    return bool(tail) and (path == tail or path.endswith(f"/{tail}"))


def path_in_repo(path, repo):
    """`path` relative to `repo` when it is absolute and sits under it, else unchanged."""
    if not path or not pathlib.PurePath(path).is_absolute():
        return path
    try:
        return pathlib.PurePath(path).relative_to(repo).as_posix()
    except ValueError:
        return path


def matching_repo_path(path, targets, repo):
    """The path in `targets` that `path` names (exact when `path` is a file in `repo`, else the sole tail match),
    None when none matches."""
    rel = path_in_repo(path, repo)
    if bool(rel) and (pathlib.Path(repo) / rel).is_file():
        return rel if rel in targets else None
    matches = [target for target in sorted(targets) if path_has_tail(target, rel)]
    return matches[0] if len(matches) == 1 else None
