"""Page text primitives: escaping, hashing, base64 scrubbing, pagination, quote checks, Window and Rendering.
Standard library only."""

import bisect
import dataclasses
import hashlib
import json
import re

UNSAFE_CHARACTER = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff]")
PAGE_CHARS = 24000
PAGE_BYTES = 27000
QUOTE_MIN_CHARS = 30
QUOTE_TAIL_CHARS = 2000
FIRST_LINE_CAP = 200
REF_LENGTH = 12
BASE64_MIN_CHARS = 512
BASE64_MIN_DISTINCT = 16
DATA_URI_BASE64 = re.compile(r"data:([A-Za-z0-9.+/-]+);base64,([A-Za-z0-9+/_-]{512,}={0,2})")
BASE64_BLOB = re.compile(r"(?<![A-Za-z0-9+/=_-])([A-Za-z0-9+/]{512,}={0,2})(?![A-Za-z0-9+/=_-])")
ID_KEY = re.compile(r"id|uuid|signature|.*_id|.*_uuid|.*(Id|ID|Uuid|UUID)")


def escape_text(text, undecodable=False):
    """`text` with each control character other than newline and tab and each lone surrogate as `\\xNN` or `\\uNNNN`.
    With `undecodable` (text decoded with surrogateescape), a surrogate from `\\udc80` to `\\udcff` is an undecodable
    byte and prints as `\\xNN`. Nothing else changes."""
    return UNSAFE_CHARACTER.sub(lambda match: _escaped_character(match, undecodable), text)


def _escaped_character(match, undecodable):
    code = ord(match.group())
    if undecodable and 0xDC80 <= code <= 0xDCFF:
        return f"\\x{code - 0xDC00:02x}"
    if code >= 0xD800:
        return f"\\u{code:04x}"
    return f"\\x{code:02x}"


def text_hash(text):
    """The hex SHA-256 of the text, lone surrogates kept."""
    return hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()


def utf8_size(text):
    """The number of UTF-8 bytes of the text, lone surrogates kept."""
    return len(text.encode("utf-8", errors="surrogatepass"))


def ref_of(digest):
    """The short name of a block or a row: the first characters of its hash."""
    return digest[:REF_LENGTH]


def page_spans(text):
    """The (start, end) character offsets of each page of `text`. A page is at most PAGE_CHARS characters and PAGE_BYTES
    UTF-8 bytes, cut after the last newline that fits, else at the limit. The spans join to the whole text."""
    spans = []
    start = 0
    while start < len(text):
        end = min(start + PAGE_CHARS, len(text))
        encoded = text[start:end].encode("utf-8")
        if len(encoded) > PAGE_BYTES:
            end = start + len(encoded[:PAGE_BYTES].decode("utf-8", errors="ignore"))
        if end < len(text):
            newline = text.rfind("\n", start, end)
            if newline >= start:
                end = newline + 1
        spans.append((start, end))
        start = end
    return spans


def check_quote(body, quote):
    """None when `quote` is an exact substring of the last QUOTE_TAIL_CHARS characters of the page `body`, of at least
    QUOTE_MIN_CHARS characters (the whole body, less its final newline, when the body is shorter), else the reason it
    is refused."""
    if quote is None:
        return "no quote given"
    if len(body) < QUOTE_MIN_CHARS:
        if quote in (body, body.removesuffix("\n")):
            return None
        return f"the page body is {len(body)} characters, so the quote must be the whole body"
    if not quote:
        return "no quote given"
    if len(quote) < QUOTE_MIN_CHARS:
        return f"the quote is {len(quote)} characters; at least {QUOTE_MIN_CHARS} are needed"
    if quote not in body:
        return "the quote is not an exact substring of the page body (headers and footers are not body)"
    if quote not in body[-QUOTE_TAIL_CHARS:]:
        return f"the quote must come from the last {QUOTE_TAIL_CHARS:,} characters of the page"
    return None


def _base64_note(media_type, data):
    """How unprinted base64 data is described: its media type and decoded size."""
    return f"{media_type or 'unknown media type'}, {len(data) * 3 // 4} bytes, not printed"


def _looks_like_base64_blob(payload):
    """Whether a long contiguous base64-alphabet string has the character mix of binary base64 rather than filler."""
    if len(set(payload)) < BASE64_MIN_DISTINCT:
        return False
    has_upper = any("A" <= ch <= "Z" for ch in payload)
    has_lower = any("a" <= ch <= "z" for ch in payload)
    has_digit = any("0" <= ch <= "9" for ch in payload)
    return has_upper and has_lower and has_digit


def _replace_data_uri(match):
    return f"[{_base64_note('base64 ' + match.group(1), match.group(2))}]"


def _replace_base64_blob(match):
    payload = match.group(1)
    if not _looks_like_base64_blob(payload):
        return payload
    return f"[{_base64_note('base64 payload', payload)}]"


def scrub_base64_text(text):
    """Replace large base64 data URIs and bare base64 binary payloads in text with a short quotable placeholder."""
    if len(text) < BASE64_MIN_CHARS:
        return text
    text = DATA_URI_BASE64.sub(_replace_data_uri, text)
    return BASE64_BLOB.sub(_replace_base64_blob, text)


def _scrub_images(value, inside_image=False):
    """The JSON value with each base64 payload inside an image (a dict whose `type` is `image`) replaced by its media
    type and size. A base64 key outside an image is text and stays."""
    if isinstance(value, list):
        return [_scrub_images(item, inside_image) for item in value]
    if not isinstance(value, dict):
        return value
    in_image = inside_image or value.get("type") == "image"
    scrubbed = {}
    for key, item in value.items():
        is_payload = isinstance(item, str) and (key == "base64" or (key == "data" and value.get("type") == "base64"))
        if in_image and is_payload:
            media = value.get("media_type") or (value.get("type") if key == "base64" else None)
            scrubbed[key] = f"[{_base64_note(media, item)}]"
        else:
            scrubbed[key] = _scrub_images(item, in_image)
    return scrubbed


def json_text(value, scrub_images=True):
    """The value as one JSON text. A tool_use input is printed with `scrub_images=False`: it is never an image."""
    if scrub_images:
        value = _scrub_images(value)
    return json.dumps(value, ensure_ascii=False)


def walk_strings(value, path="", ids=None, others=None):
    """Each (path, string) of a JSON value. A string under an id key is left out and, when `ids` is a list, added to
    it; a value that is no string, list or object is left out and, when `others` is a list, added to it."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            if ID_KEY.fullmatch(key) and isinstance(item, str):
                if ids is not None:
                    ids.append(item)
                continue
            yield from walk_strings(item, f"{path}.{key}" if path else str(key), ids, others)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from walk_strings(item, f"{path}[{index}]", ids, others)
    elif others is not None:
        others.append(value)


def first_line(text):
    """The first line of `text`, capped at FIRST_LINE_CAP characters."""
    line = text.split("\n", 1)[0]
    if len(line) > FIRST_LINE_CAP:
        return line[:FIRST_LINE_CAP] + "…"
    return line


def image_note(item):
    """Short description of an image content block's source."""
    source = item.get("source")
    if not isinstance(source, dict):
        return "block, no source"
    if source.get("type") != "base64":
        return json_text(source)
    data = source.get("data")
    return _base64_note(source.get("media_type"), data if isinstance(data, str) else "")


@dataclasses.dataclass(frozen=True)
class Window:
    """The `--since` and `--until` epoch seconds of a run; None is open."""

    since: float | None = None
    until: float | None = None

    def holds(self, epoch):
        """Whether a row at `epoch` (None: no time known) is inside. With no time, a row is inside only when the
        window is open."""
        if epoch is None:
            return self.since is None and self.until is None
        if self.since is not None and epoch < self.since:
            return False
        return not self.is_after(epoch)

    def is_after(self, epoch):
        """Whether `epoch` is known, the window has an end, and `epoch` is past it."""
        return self.until is not None and epoch is not None and epoch > self.until


OPEN_WINDOW = Window()


@dataclasses.dataclass
class Rendering:
    """One transcript as text. `row_starts` is (stream offset, line number) per row in the window; `left_out` maps a
    kind to [rows, bytes]; `blocks` maps a ref to the whole text a pointer names (a row's text has its own pointers
    written out); `named_stored` holds the stored files its rows name, in the window or out of it; `steering_named`
    holds the steering file names its rows load, rows after the window's `until` left out."""

    text: str
    spans: list
    row_starts: list
    left_out: dict
    blocks: dict
    named_stored: set
    steering_named: set
    first_time: str | None
    last_time: str | None
    body_cache: list | None = None

    def bodies(self):
        """The page bodies, built once."""
        if self.body_cache is None:
            self.body_cache = [self.text[start:end] for start, end in self.spans]
        return self.body_cache

    def row_span(self, page_index):
        """The first and last line number of the rows on page `page_index` (0-based), the row that holds the page's
        first character included; None when no row is on it."""
        start, end = self.spans[page_index]
        first = max(bisect.bisect_right(self.row_starts, start, key=lambda row: row[0]) - 1, 0)
        last = bisect.bisect_left(self.row_starts, end, key=lambda row: row[0]) - 1
        if last < first:
            return None
        return self.row_starts[first][1], self.row_starts[last][1]


def plain_rendering(text, undecodable=False):
    """A Rendering of text that has no rows: a stored file or a repeat printed in parts. `undecodable`
    is escape_text's."""
    text = escape_text(text, undecodable)
    return Rendering(text, page_spans(text), [], {}, {}, set(), set(), None, None)
