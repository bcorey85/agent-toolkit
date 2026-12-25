"""Checks for git_calls.py: which `cd` of a command the gate does not follow."""

import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))

from git_calls import git_calls


class CommentEndingInBackslashTest(unittest.TestCase):
    """In zsh a `\\` at the end of a comment line is literal, so the next line is a command of its own."""

    def test_a_commit_on_the_line_after_a_comment_ending_in_a_backslash_is_found(self):
        calls = git_calls("git status # note \\\ngit commit -m x")
        self.assertEqual([call.subcommand for call in calls], ["status", "commit"])


class HashAfterEscapedBlankTest(unittest.TestCase):
    """A `#` after an escaped blank (`x\\ #`) is part of a word, so it starts no comment."""

    def test_a_commit_after_a_hash_following_an_escaped_blank_is_found(self):
        calls = git_calls("echo x\\ #; git commit -m y")
        self.assertEqual([call.subcommand for call in calls], ["commit"])


if __name__ == "__main__":
    unittest.main()
