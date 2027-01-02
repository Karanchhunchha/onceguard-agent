"""Intent ledger: the durable memory that makes retries safe.

State machine per intent key:
    PENDING -> COMMITTED            (tool returned success)
    PENDING -> FAILED               (definite failure, safe to retry)
    PENDING -> UNKNOWN              (timeout/crash: may have committed)
    UNKNOWN -> RECONCILED_COMMITTED (probe found the effect)
    UNKNOWN -> RECONCILED_ABSENT    (probe proved no effect; retry allowed)
A COMMITTED / RECONCILED_COMMITTED intent can never execute again.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import unicodedata
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from dataclasses import dataclass
from enum import Enum
from typing import Any

from .models import canonical_json, sha256_hex

VOLATILE_FIELDS = {"timestamp", "ts", "request_id", "trace_id", "nonce",
                   "idempotency_key", "client_request_id", "attempt"}


def _volatile_key(key: str) -> str:
    # Separator-insensitive form for volatile matching only:
    # request_id / requestId / request-id / "request id" all reduce to
    # "requestid". JSON/MCP tools emit camelCase, so matching only the
    # snake_case spelling let a fresh requestId on every retry key as
    # a new intent. Ordinary keys are NOT reduced this way — unit-price
    # and unit_price stay distinct fields.
    return key.replace("_", "").replace("-", "").replace(" ", "")


_VOLATILE_KEYS = {_volatile_key(f) for f in VOLATILE_FIELDS}


class IntentState(str, Enum):
    PENDING = "pending"
    COMMITTED = "committed"
    FAILED = "failed"
    UNKNOWN = "unknown"
    RECONCILED_COMMITTED = "reconciled_committed"
    RECONCILED_ABSENT = "reconciled_absent"

    @property
    def is_committed(self) -> bool:
        return self in (IntentState.COMMITTED, IntentState.RECONCILED_COMMITTED)

    @property
    def may_retry(self) -> bool:
        return self in (IntentState.FAILED, IntentState.RECONCILED_ABSENT)


def canonicalise_intent(value: Any) -> Any:
    """Normalise an intent so paraphrased retries map to the same key.

    Drops volatile fields, trims/collapses whitespace, strips invisible
    format characters (BOM, zero-width space, word joiner), case-folds
    strings and dict keys, Unicode-normalises (NFC, so composed and decomposed
    accents match), normalises numbers (100.0 == 100,
    Decimal("499.00") == 499, including numeric dict keys, so
    {1: ...} == {1.0: ...} == {"1": ...} while {True: ...} stays
    distinct), tags bytes/bytearray by exact content
    (hex, so b"abc" cannot collide with the string "b'abc'" through a
    str() fallback), keys aware datetimes by instant (converted to
    UTC, so 10:00+05:30 == 04:30Z; naive datetimes key as written,
    no zone assumed), dates as their own tagged value, and Enum
    members as their value (Currency.INR == "inr", its JSON/MCP
    spelling), UUIDs in their plain spelling (the braced "{...}"
    and "urn:uuid:..." forms are the same id, not a new intent;
    the bare 32-hex form is left alone, it is indistinguishable
    from a hash/token string), and sorts dict keys. Sets/frozensets
    become sorted lists (str(set) order varies across processes, which
    would break restart dedupe); list order is preserved (order can
    matter for batches).
    """
    if isinstance(value, Enum):
        # A plain Enum member is not a str/int subclass, so it fell
        # through to canonical_json's default=str and keyed as
        # "Currency.INR", while the same intent arriving over
        # JSON/MCP carries its value "inr" — a retry re-expressed
        # as JSON keyed as new and could execute twice. IntEnum and
        # StrEnum already merged via their int/str value; plain
        # Enum, the common case, now canonicalises as its value
        # too (recursively, so tuple/Decimal/datetime values keep
        # their own canonical forms).
        return canonicalise_intent(value.value)
    if isinstance(value, uuid.UUID):
        # Plain spelling, explicitly: relying on canonical_json's
        # default=str happened to merge a UUID object with its
        # string form, but left canonicalise_intent returning the
        # object itself and gave the braced/URN string spellings
        # (below) nothing to merge onto.
        return str(value)
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in sorted(value.items(), key=lambda kv: str(kv[0])):
            # Keys canonicalise exactly like string values (case-fold,
            # trim/collapse whitespace): {"Amount": 499},
            # {" amount ": 499} and {"amount": 499} are one intent
            # re-typed, not two charges. Volatile-field dropping uses
            # the canonical key too, so a padded " request_id " cannot
            # escape it and make every retry look new. The volatile
            # check is also separator-insensitive (requestId /
            # request-id drop like request_id); ordinary keys keep
            # their separators and stay distinct. A bytes field name
            # (msgpack/Redis-style) decodes as UTF-8 when it can, so
            # b"Amount" is the same field as "amount" instead of the
            # repr "b'amount'"; non-UTF-8 keys keep the str() form.
            # An Enum field name unwraps to its value first, so
            # {Currency.INR: ...} is the "inr" field and an IntEnum
            # name lands on its JSON spelling, not "Priority.HIGH".
            while isinstance(k, Enum):
                k = k.value
            if isinstance(k, (bytes, bytearray)):
                try:
                    k = bytes(k).decode("utf-8")
                except UnicodeDecodeError:
                    pass
            if isinstance(k, date):
                # A datetime/date field name keys by instant/day, not
                # by its str() spelling in whatever zone it arrived
                # in; the tagged JSON form also keeps it distinct
                # from a plain string field of the same spelling.
                key = canonical_json(canonicalise_intent(k))
            elif isinstance(k, bool):
                # JSON true is not the number 1: a bool field name
                # keys as "true"/"false", never as "1"/"0" (bool is
                # an int subclass, so this must precede the numeric
                # branch below).
                key = _canonical_str(str(k))
            elif isinstance(k, (int, float, Decimal)):
                # A numeric field name canonicalises like a numeric
                # value: {1: ...}, {1.0: ...} and
                # {Decimal("1.00"): ...} are one field re-typed, not
                # three intents — str() keyed them "1"/"1.0"/"1.00",
                # so a re-typed retry could execute twice. The
                # canonical number lands on its JSON string spelling
                # ("1", "1.5"), which is how the same field arrives
                # over JSON/MCP anyway; a high-precision Decimal key
                # keeps its exact tagged form, distinct from its
                # float rounding and from the same digits as a string.
                canon_k = canonicalise_intent(k)
                key = (canonical_json(canon_k)
                       if isinstance(canon_k, dict) else str(canon_k))
            else:
                key = _canonical_str(str(k))
            if _volatile_key(key) in _VOLATILE_KEYS:
                continue
            canon_v = canonicalise_intent(v)
            if key in out and out[key] != canon_v:
                # e.g. {"Amount": 5, "amount": 6}: ambiguous intent.
                # Fail closed instead of silently dropping one field
                # (which could also merge two distinct intents).
                raise ValueError(
                    f"ambiguous intent keys fold to {key!r} with "
                    f"different values")
            out[key] = canon_v
        return out
    if isinstance(value, (list, tuple)):
        return [canonicalise_intent(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [canonicalise_intent(v) for v in value]
        return sorted(items, key=canonical_json)
    if isinstance(value, Decimal):
        if not value.is_finite():
            return {"__decimal__": str(value)}
        if value == value.to_integral_value():
            return int(value)
        as_float = float(value)
        if Decimal(as_float) == value:
            return as_float
        # Too precise for float: keep exact digits (tagged, so it cannot
        # collide with the same digits typed as a string) instead of
        # collapsing onto the float rounding of a different amount.
        # Not Decimal.normalize(): that rounds to the 28-digit context.
        return {"__decimal__": format(value, "f").rstrip("0").rstrip(".")}
    if isinstance(value, (bytes, bytearray)):
        # Tag exact content (like high-precision Decimal): falling
        # through to canonical_json's default=str keyed b"abc" as the
        # string "b'abc'", colliding with that literal string intent,
        # while bytearray(b"abc") keyed differently from b"abc".
        return {"__bytes__": bytes(value).hex()}
    if isinstance(value, datetime):
        # Tag by instant (like bytes, instead of canonical_json's
        # default=str): the same moment spelled 10:00+05:30 and
        # 04:30Z is one intent, so aware datetimes convert to UTC
        # before tagging — a retry re-expressed in another zone must
        # not key as new and execute twice. A naive datetime has no
        # zone to convert from, so it keys as written and stays
        # distinct from every aware spelling; no zone is assumed.
        # Tagging also stops a naive datetime colliding with its
        # literal str() spelling typed as a string.
        if value.tzinfo is not None and value.utcoffset() is not None:
            value = value.astimezone(timezone.utc)
        return {"__datetime__": value.isoformat()}
    if isinstance(value, date):
        # A plain date is its own typed value: tagged, so it cannot
        # collide with its ISO string, and never merges with the
        # midnight datetime of that day. (datetime is a date
        # subclass, so this branch must stay after the one above.)
        return {"__date__": value.isoformat()}
    if isinstance(value, str):
        return _canonical_str(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


# Invisible format characters that ride along in copy-pasted or
# model-emitted text and carry no intent meaning: BOM (U+FEFF),
# zero-width space (U+200B), word joiner (U+2060). ZWJ (U+200D) and
# ZWNJ (U+200C) are deliberately NOT stripped: they change meaning in
# Indic and Persian script (and emoji sequences).
_INVISIBLE_FORMAT = {0xFEFF: None, 0x200B: None, 0x2060: None}

# The two unambiguous non-plain UUID spellings: braced (Windows/Java)
# and URN. Both are whole-string, exact-shape matches on the already
# case-folded text. The bare 32-hex form is deliberately absent: it
# is indistinguishable from a hash/token string, so merging it onto
# the hyphenated form could block a distinct intent as a duplicate.
_UUID_SPELLING = re.compile(
    r"^(?:\{[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\}"
    r"|urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}"
    r"-[0-9a-f]{12})$")


def _canonical_str(value: str) -> str:
    # NFC before and after casefold: casefold can itself emit
    # decomposed sequences (e.g. 'İ' -> 'i̇').
    folded = unicodedata.normalize("NFC", value).casefold()
    folded = folded.translate(_INVISIBLE_FORMAT)
    folded = unicodedata.normalize(
        "NFC", " ".join(folded.strip().split()))
    if _UUID_SPELLING.match(folded):
        # Same id, re-expressed: "{550e...}" / "urn:uuid:550e..."
        # must key as the plain "550e..." a JSON/MCP retry carries,
        # or the retry looks like a new intent and can execute
        # twice. Applies to values and dict keys alike, since both
        # canonicalise through here.
        return str(uuid.UUID(folded))
    return folded


def intent_key(tool: str, intent: Any, scope: str = "default") -> str:
    material = canonical_json({"tool": tool, "scope": scope,
                               "intent": canonicalise_intent(intent)})
    return "og_" + sha256_hex(material)[:32]


@dataclass
class IntentRecord:
    key: str
    tool: str
    scope: str
    intent: Any
    state: IntentState
    attempts: int = 0
    result: Any = None
    error: str = ""
    created_at: float = 0.0
    updated_at: float = 0.0


class IntentLedger:
    """SQLite-backed (or :memory:) ledger. Thread-safe."""

    def __init__(self, path: str = ":memory:") -> None:
        self._conn = sqlite3.connect(path, check_same_thread=False,
                                     timeout=10.0)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            # Shared-file ledgers are the cross-process story (see
            # docs/GUARANTEE.md): WAL lets readers proceed while one
            # writer holds the lock, busy_timeout makes contenders
            # wait instead of crashing with "database is locked".
            # Both are no-ops for a :memory: ledger.
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA busy_timeout=10000")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS intents (
                    key TEXT PRIMARY KEY, tool TEXT NOT NULL, scope TEXT NOT NULL,
                    intent_json TEXT NOT NULL, state TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0, result_json TEXT,
                    error TEXT DEFAULT '', created_at REAL, updated_at REAL)""")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS transitions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL,
                    from_state TEXT, to_state TEXT NOT NULL, at REAL, note TEXT)""")
            self._conn.commit()

    def _row(self, key: str) -> IntentRecord | None:
        row = self._conn.execute("SELECT * FROM intents WHERE key=?", (key,)).fetchone()
        if row is None:
            return None
        return IntentRecord(
            key=row["key"], tool=row["tool"], scope=row["scope"],
            intent=json.loads(row["intent_json"]), state=IntentState(row["state"]),
            attempts=row["attempts"],
            result=json.loads(row["result_json"]) if row["result_json"] else None,
            error=row["error"] or "", created_at=row["created_at"],
            updated_at=row["updated_at"])

    def get(self, key: str) -> IntentRecord | None:
        with self._lock:
            return self._row(key)

    def begin(self, tool: str, intent: Any, scope: str = "default") -> IntentRecord:
        """Create PENDING record or return the existing one (atomic)."""
        key = intent_key(tool, intent, scope)
        now = time.time()
        with self._lock:
            # INSERT OR IGNORE, not check-then-insert: another
            # connection/process may create the same intent between
            # a check and an insert, and the loser must get the
            # existing record, not a UNIQUE-constraint crash. Only
            # the connection that actually inserted logs "begin".
            cur = self._conn.execute(
                "INSERT OR IGNORE INTO intents VALUES (?,?,?,?,?,0,NULL,'',?,?)",
                (key, tool, scope, canonical_json(canonicalise_intent(intent)),
                 IntentState.PENDING.value, now, now))
            if cur.rowcount:
                self._log(key, None, IntentState.PENDING, "begin")
            self._conn.commit()
            return self._row(key)  # type: ignore[return-value]

    def _log(self, key: str, frm: IntentState | None, to: IntentState, note: str) -> None:
        self._conn.execute(
            "INSERT INTO transitions (key, from_state, to_state, at, note) VALUES (?,?,?,?,?)",
            (key, frm.value if frm else None, to.value, time.time(), note))

    def transition(self, key: str, to: IntentState, result: Any = None,
                   error: str = "", note: str = "",
                   count_attempt: bool = False) -> IntentRecord:
        with self._lock:
            rec = self._row(key)
            if rec is None:
                raise KeyError(key)
            if rec.state.is_committed and to is not rec.state:
                raise RuntimeError(
                    f"intent {key} already {rec.state.value}; refusing {to.value}")
            self._conn.execute(
                "UPDATE intents SET state=?, result_json=?, error=?, updated_at=?,"
                " attempts=attempts+? WHERE key=?",
                (to.value,
                 canonical_json(result) if result is not None else
                 (canonical_json(rec.result) if rec.result is not None else None),
                 error, time.time(), 1 if count_attempt else 0, key))
            self._log(key, rec.state, to, note)
            self._conn.commit()
            return self._row(key)  # type: ignore[return-value]

    def history(self, key: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT from_state, to_state, at, note FROM transitions"
                " WHERE key=? ORDER BY id", (key,)).fetchall()
            return [dict(r) for r in rows]

    def all_records(self) -> list[IntentRecord]:
        with self._lock:
            keys = [r["key"] for r in
                    self._conn.execute("SELECT key FROM intents ORDER BY created_at")]
            return [self._row(k) for k in keys]  # type: ignore[misc]

    def stats(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for rec in self.all_records():
            out[rec.state.value] = out.get(rec.state.value, 0) + 1
        return out
