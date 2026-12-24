"""Parse project JSONC without altering quoted strings or rewriting source files."""
from __future__ import annotations

import json
import re

STRING = r'"(?:[^"\\]|\\.)*"'
COMMENTS = re.compile(STRING + r"|//[^\r\n]*|/\*.*?\*/", re.S)
TRAILING = re.compile(STRING + r"|,(?=\s*[\]}])")


def masked(text: str) -> str:
    """Keep offsets for comment-preserving changes to the top-level targets array."""
    return COMMENTS.sub(lambda m: m[0] if m[0].startswith('"') else " " * len(m[0]), text)


def loads(data: bytes, name: str) -> dict:
    def pairs(items: list[tuple[str, object]]) -> dict:
        result = dict(items)
        if len(result) != len(items):
            raise ValueError(f"{name}: duplicate configuration key")
        return result

    text = masked(data.decode("utf-8-sig"))
    try:
        value = json.loads(TRAILING.sub(lambda m: " " if m[0] == "," else m[0], text), object_pairs_hook=pairs)
    except json.JSONDecodeError as error:
        raise ValueError(f"{name}: invalid JSONC near character {error.pos}") from None
    if not isinstance(value, dict):
        raise ValueError(f"{name}: expected configuration object")
    return value


def add_codebuddy(data: bytes) -> bytes:
    text = data.decode()
    # configuration() has already validated the shape and nonempty target list.
    source = masked(text)
    match = re.search(r'"targets"\s*:\s*\[', source)
    if not match:
        raise ValueError("rulesync.jsonc: missing targets")
    tokens = list(re.finditer(STRING, source[match.end():].split("]", 1)[0]))
    if not tokens:
        raise ValueError("rulesync.jsonc: empty targets")
    pos = match.end() + tokens[-1].end()
    return (text[:pos] + ', "codebuddy"' + text[pos:]).encode()
