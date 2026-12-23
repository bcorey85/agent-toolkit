"""named_test_targets.py: the test files and tests a set of shell commands runs by name. Takes plain
commands; reads no module rule."""

import check_scope
import source_paths

NODE_SEPARATOR = "::"


def named_test_targets(command):
    """The words of the command's test-running steps that name a test file or a `file::name` node id, in order."""
    targets = []
    for words in check_scope.test_steps(command):
        for word in words:
            path = word.split(NODE_SEPARATOR, 1)[0]
            if not word.startswith("-") and source_paths.is_test_path(path):
                targets.append(word)
    return targets
