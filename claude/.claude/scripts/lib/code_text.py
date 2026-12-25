"""code_text.py: plain-text readers for source code held in a string, with no rule of any one script.

Toolkit scripts import it after putting scripts/lib on sys.path."""

import re

SP = " \t\n\r\f\v"


def trim(text):
    return text.strip(SP)


STRING_LITERAL = re.compile(r"""(['"])((?:\\.|[^'"\\\n]){1,512})\1""")


def without_comments(code):
    """code with each `#` comment cut from its line. A `#` starts a comment outside quotes, at the line's start or
    after whitespace or one of `,([{:;`, so perl's `$#x`, a JS `.#x` and a `#` inside a string stay.
    A `#` on a later line of a multi-line string is cut, since each line is read alone."""
    return "\n".join(line_without_comment(line) for line in code.split("\n"))


def line_without_comment(line):
    quote = None
    index = 0
    while index < len(line):
        char = line[index]
        if quote:
            if char == "\\":
                index += 1
            elif char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char == "#" and (index == 0 or line[index - 1] in SP + ",([{:;"):
            return line[:index]
        index += 1
    return line
