"""Reading a coder hand-back report: whether it holds a plan-impact record, the open questions, the eng-spec marker,
and the why and behavior notes."""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
