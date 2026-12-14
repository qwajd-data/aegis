"""Small text helpers shared by the answer composer and the audit log."""

from __future__ import annotations

import hashlib
import re

_HYPHEN = re.compile(r"[-_]+")
_TOKEN = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    """
    a an the of to and for in on what how should we is are were was which did
    from with our this that be or by do does cite approved document please show
    me tell about at as if into over after before than then not your their its
    it use using
    """.split()
)


def normalize(text: str) -> str:
    return _HYPHEN.sub(" ", text.lower())


def tokens(text: str) -> list[str]:
    cleaned = normalize(text)
    return [tok for tok in _TOKEN.findall(cleaned) if tok not in STOPWORDS and len(tok) > 1]


def format_number(value: float) -> str:
    magnitude = abs(value)
    if magnitude >= 100 or (magnitude >= 1 and float(value).is_integer()):
        return f"{round(value):,}"
    if magnitude >= 1:
        return f"{value:,.2f}"
    return f"{value:.4f}"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)
