"""Normalized function bodies shared by the language extractors and clone detectors."""

from typing import NamedTuple

ID_TOKEN = "ID"
ATTRIBUTE_TOKEN = "ATTR"
LITERAL_TOKEN = "LIT"
LIST_END_TOKEN = "END"


class FunctionShape(NamedTuple):
    path: str
    name: str
    signature: str
    first_line: int
    last_line: int
    tokens: tuple
    operations: frozenset = frozenset()
