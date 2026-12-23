"""Whether a Python environment imports code from a checkout, through a `.pth` line or an editable install.

A second copy of the checkout that uses such an environment runs the first checkout's code, not its own."""

import pathlib
import re

SITE_PACKAGES_GLOB = "lib*/python*/site-packages"
EDITABLE_PREFIX = "__editable__"


def checkout_import(repo, environments):
    """The first file of the `environments` (their root folders) that imports code from `repo`, or "". A path inside
    one of the environments does not count, unless that environment folder also holds `repo`."""
    repo = pathlib.Path(repo).resolve()
    resolved = [pathlib.Path(root).resolve() for root in environments]
    roots = [root for root in resolved if not repo.is_relative_to(root)]
    # The checkout's path as written in an editable finder: a whole path, up to a quote or a line end.
    mention = re.compile(re.escape(str(repo)) + r"""[^\s'"]*""")
    for root in environments:
        for folder in pathlib.Path(root).glob(SITE_PACKAGES_GLOB):
            for entry in sorted({*folder.glob("*.pth"), *folder.glob(f"{EDITABLE_PREFIX}*")}):
                if not entry.is_file():
                    continue
                if _imports_from(entry, folder, repo, roots, mention):
                    return str(entry)
    return ""


def _imports_from(entry, folder, repo, roots, mention):
    text = entry.read_text(errors="replace")
    found = mention.findall(text)
    if entry.suffix == ".pth":
        lines = [line.strip() for line in text.splitlines()]
        found += [str(folder / line) for line in lines if line and not line.startswith(("#", "import "))]
    for word in found:
        target = pathlib.Path(word).resolve()
        if target.is_relative_to(repo) and not any(target.is_relative_to(root) for root in roots):
            return True
    return False
