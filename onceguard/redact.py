"""Secret/PII redaction applied before anything is persisted."""
from __future__ import annotations

import re
from typing import Any

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("openai_key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("bearer", re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{12,}")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("card", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("aadhaar_like", re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")),
    ("pan_like", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
]
_SECRET_KEYS = {"api_key", "apikey", "password", "secret", "token", "authorization",
                "access_token", "refresh_token", "private_key", "cookie"}


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def redact_text(text: str) -> tuple[str, list[str]]:
    hits: list[str] = []
    out = text
    for name, pat in _PATTERNS:
        def sub(m: re.Match[str], _n: str = name) -> str:
            if _n == "card":
                digits = re.sub(r"\D", "", m.group(0))
                if not (13 <= len(digits) <= 16 and _luhn_ok(digits)):
                    return m.group(0)
            hits.append(_n)
            return f"[REDACTED:{_n}]"
        out = pat.sub(sub, out)
    return out, hits


def redact_value(value: Any) -> tuple[Any, list[str]]:
    hits: list[str] = []
    if isinstance(value, str):
        v, h = redact_text(value)
        return v, h
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if str(k).lower() in _SECRET_KEYS:
                out[k] = "[REDACTED:key]"
                hits.append("key")
            else:
                out[k], h = redact_value(v)
                hits += h
        return out, hits
    if isinstance(value, (list, tuple)):
        out_list = []
        for v in value:
            rv, h = redact_value(v)
            out_list.append(rv)
            hits += h
        return out_list, hits
    return value, hits
