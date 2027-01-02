import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum, IntEnum, StrEnum
import tempfile
import threading
import unittest
import uuid

from onceguard import (AmbiguousOutcome, DefiniteFailure, DuplicateBlocked,
                       IntentLedger, IntentState, OnceGuard, UnknownOutcome,
                       canonicalise_intent, intent_key)
from onceguard.backends import PaymentsBackend


class TestIntentKey(unittest.TestCase):
    def test_paraphrase_same_key(self):
        a = intent_key("charge", {"to": " Vendor-42 ", "amount": 499.0})
        b = intent_key("charge", {"amount": 499, "to": "vendor-42",
                                  "request_id": "xyz", "timestamp": 1})
        self.assertEqual(a, b)

    def test_different_amount_different_key(self):
        self.assertNotEqual(intent_key("charge", {"amount": 1}),
                            intent_key("charge", {"amount": 2}))

    def test_scope_separates(self):
        self.assertNotEqual(intent_key("c", {"x": 1}, "a"),
                            intent_key("c", {"x": 1}, "b"))

    def test_canonicalise_nested(self):
        self.assertEqual(canonicalise_intent({"A": [" B  C "]}),
                         {"a": ["b c"]})

    def test_decimal_and_set_intent_same_key(self):
        # Money often arrives as Decimal; a retry re-typed as int/float
        # is the same intent, not a second charge. Sets must key
        # deterministically too: str(set) order varies across processes
        # (hash randomisation), so a restart retry used to miss the ledger.
        self.assertEqual(intent_key("charge", {"amount": Decimal("499.00")}),
                         intent_key("charge", {"amount": 499}))
        self.assertEqual(intent_key("charge", {"amount": Decimal("499.50")}),
                         intent_key("charge", {"amount": 499.5}))
        self.assertEqual(
            intent_key("tag", {"tags": {"alpha", "beta", "gamma"}}),
            intent_key("tag", {"tags": frozenset({"gamma", "alpha", "beta"})}))
        # High-precision Decimal must not collapse onto its float rounding
        # or onto the same digits typed as a string.
        precise = Decimal("0.123456789012345678")
        self.assertNotEqual(intent_key("charge", {"amount": precise}),
                            intent_key("charge", {"amount": float(precise)}))
        self.assertNotEqual(intent_key("charge", {"amount": precise}),
                            intent_key("charge", {"amount": str(precise)}))
        self.assertEqual(intent_key("charge", {"amount": precise}),
                         intent_key("charge",
                                    {"amount": Decimal("0.1234567890123456780")}))

    def test_unicode_equivalent_intent_same_key(self):
        # Composed vs decomposed accents and ß/SS are the same intent
        # typed two ways; different keys would let a retry duplicate.
        a = intent_key("pay", {"to": "Café Müller", "note": "STRASSE"})
        b = intent_key("pay", {"to": "Cafe\u0301 Mu\u0308ller",
                               "note": "straße"})
        self.assertEqual(a, b)

    def test_key_case_equivalent_intent_same_key(self):
        # Values were case-folded but dict keys were not, so a retry
        # that re-cased field names keyed as a "new" intent and could
        # execute twice.
        self.assertEqual(
            intent_key("charge", {"Amount": 499, "Currency": "INR"}),
            intent_key("charge", {"amount": 499, "currency": "inr"}))
        self.assertEqual(canonicalise_intent({"A": [{"B": 1}]}),
                         {"a": [{"b": 1}]})
        # Same folded key, same value: one field typed twice, merges.
        self.assertEqual(canonicalise_intent({"Amount": 5, "amount": 5}),
                         {"amount": 5})
        # Same folded key, different values: ambiguous intent must
        # fail closed, never silently drop one field.
        with self.assertRaises(ValueError):
            canonicalise_intent({"Amount": 5, "amount": 6})

    def test_key_whitespace_equivalent_intent_same_key(self):
        # Values are trimmed/whitespace-collapsed but dict keys were
        # not, so a retry with padded field names keyed as a "new"
        # intent; a padded volatile key also escaped volatile-field
        # dropping, so every retry looked new.
        self.assertEqual(
            intent_key("charge", {" amount ": 499, "unit  price": 10,
                                  " request_id ": "abc"}),
            intent_key("charge", {"amount": 499, "unit price": 10,
                                  "request_id": "xyz"}))
        # Padded and unpadded spellings of one field merge / fail
        # closed exactly like case-folded spellings.
        self.assertEqual(canonicalise_intent({" amount": 5, "amount ": 5}),
                         {"amount": 5})
        with self.assertRaises(ValueError):
            canonicalise_intent({" amount": 5, "amount": 6})

    def test_invisible_format_chars_same_key(self):
        # BOM / zero-width space / word joiner ride along invisibly in
        # copy-pasted or model-emitted text: a retry carrying them in a
        # value or field name keyed as a "new" intent, and a volatile
        # key prefixed with one escaped volatile-field dropping.
        self.assertEqual(
            intent_key("pay", {"\ufeffto": "Asha\u200b", "amount": 499,
                               "\ufeffrequest_id": "abc"}),
            intent_key("pay", {"to": "asha", "amount": 499,
                               "request_id": "xyz"}))
        self.assertEqual(canonicalise_intent({"note": "a\u2060b"}),
                         {"note": "ab"})
        # ZWJ/ZWNJ are NOT stripped: they change meaning in Indic and
        # Persian script (and emoji), so those intents stay distinct.
        self.assertNotEqual(intent_key("pay", {"to": "a\u200db"}),
                            intent_key("pay", {"to": "ab"}))
        self.assertNotEqual(intent_key("pay", {"to": "a\u200cb"}),
                            intent_key("pay", {"to": "ab"}))

    def test_volatile_field_spelling_variants_dropped(self):
        # Volatile fields were matched only in snake_case, so the
        # camelCase/kebab-case spellings JSON/MCP tools actually emit
        # (requestId, trace-id, idempotencyKey) escaped dropping and
        # every retry — each with a fresh id — keyed as a new intent.
        base = intent_key("charge", {"amount": 499})
        for spelling in ("requestId", "RequestId", "request-id",
                         "request id", "traceId", "trace-id",
                         "idempotencyKey", "clientRequestId",
                         "client-request-id", "timeStamp", "time-stamp"):
            self.assertEqual(
                intent_key("charge", {"amount": 499, spelling: "abc"}),
                base, spelling)
            self.assertEqual(
                intent_key("charge", {"amount": 499, spelling: "xyz"}),
                base, spelling)
        # Only volatile matching is spelling-insensitive: ordinary
        # fields keep their separators, so unit-price / unit_price /
        # unitPrice stay distinct intents (no silent merging).
        self.assertNotEqual(
            intent_key("charge", {"unit-price": 10}),
            intent_key("charge", {"unit_price": 10}))
        self.assertNotEqual(
            intent_key("charge", {"unitPrice": 10}),
            intent_key("charge", {"unit_price": 10}))

    def test_bytes_intent_keyed_by_content_not_repr(self):
        # Bytes fell through to canonical_json's default=str, so
        # b"abc" keyed as the string "b'abc'" — a distinct intent
        # typed as that literal string collided and would be blocked
        # as a duplicate — while bytearray(b"abc"), the same content
        # re-typed, keyed differently and could execute twice.
        self.assertEqual(intent_key("upload", {"blob": b"abc"}),
                         intent_key("upload", {"blob": bytearray(b"abc")}))
        self.assertNotEqual(intent_key("upload", {"blob": b"abc"}),
                            intent_key("upload", {"blob": "b'abc'"}))
        self.assertNotEqual(intent_key("upload", {"blob": b"abc"}),
                            intent_key("upload", {"blob": "abc"}))
        self.assertNotEqual(intent_key("upload", {"blob": b"abc"}),
                            intent_key("upload", {"blob": b"abd"}))
        # Non-UTF-8 bytes key by exact content too, never by repr.
        self.assertEqual(canonicalise_intent({"blob": b"\xff\x00"}),
                         {"blob": {"__bytes__": "ff00"}})
        # A bytes field name (msgpack/Redis-style) is the same field
        # as its UTF-8 string spelling, volatile names included.
        self.assertEqual(
            intent_key("charge", {b"Amount": 499, b"request_id": "abc"}),
            intent_key("charge", {"amount": 499, "request_id": "xyz"}))

    def test_datetime_intent_keyed_by_instant_not_spelling(self):
        # Datetimes fell through to canonical_json's default=str, so
        # the same instant spelled in two zones (10:00 IST == 04:30
        # UTC) keyed as two intents and a retry re-expressed in UTC
        # could execute twice, while a naive datetime collided with
        # its literal str() spelling typed as a string.
        ist = timezone(timedelta(hours=5, minutes=30))
        self.assertEqual(
            intent_key("book", {"at": datetime(2026, 12, 30, 10, 0,
                                                tzinfo=ist)}),
            intent_key("book", {"at": datetime(2026, 12, 30, 4, 30,
                                                tzinfo=timezone.utc)}))
        self.assertEqual(
            canonicalise_intent({"at": datetime(2026, 12, 30, 10, 0,
                                                 tzinfo=ist)}),
            {"at": {"__datetime__": "2026-12-30T04:30:00+00:00"}})
        # A naive datetime has no zone to convert from: it keys as
        # written, stays distinct from every aware spelling (no zone
        # is assumed), and no longer collides with its str() string.
        naive = datetime(2026, 12, 30, 10, 0)
        self.assertEqual(canonicalise_intent({"at": naive}),
                         {"at": {"__datetime__": "2026-12-30T10:00:00"}})
        self.assertNotEqual(intent_key("book", {"at": naive}),
                            intent_key("book", {"at": str(naive)}))
        self.assertNotEqual(
            intent_key("book", {"at": naive}),
            intent_key("book", {"at": naive.replace(tzinfo=timezone.utc)}))
        # A plain date is its own typed value, not its ISO string,
        # and never the midnight datetime of that day.
        self.assertEqual(canonicalise_intent({"d": date(2026, 12, 30)}),
                         {"d": {"__date__": "2026-12-30"}})
        self.assertNotEqual(intent_key("book", {"d": date(2026, 12, 30)}),
                            intent_key("book", {"d": "2026-12-30"}))
        self.assertNotEqual(
            intent_key("book", {"d": date(2026, 12, 30)}),
            intent_key("book", {"d": datetime(2026, 12, 30)}))
        # A datetime field name keys by instant too.
        self.assertEqual(
            intent_key("book", {datetime(2026, 12, 30, 10, 0,
                                          tzinfo=ist): 5}),
            intent_key("book", {datetime(2026, 12, 30, 4, 30,
                                          tzinfo=timezone.utc): 5}))

    def test_numeric_dict_key_retyped_same_key(self):
        # Numeric values canonicalise (1 == 1.0 == Decimal("1.00")),
        # but numeric dict keys went through str(), so {1: ...},
        # {1.0: ...} and {Decimal("1.00"): ...} keyed as three
        # intents and a re-typed retry could execute twice. A numeric
        # field name now canonicalises like a numeric value, landing
        # on its JSON string spelling ("1"), which is how the same
        # field arrives over JSON/MCP anyway.
        base = intent_key("charge", {1: 5})
        for key in (1.0, Decimal("1.00"), "1"):
            self.assertEqual(intent_key("charge", {key: 5}), base, key)
        self.assertEqual(intent_key("charge", {Decimal("1.50"): 5}),
                         intent_key("charge", {1.5: 5}))
        self.assertEqual(intent_key("charge", {Decimal("1.50"): 5}),
                         intent_key("charge", {"1.5": 5}))
        # A bool key is not the number 1 (JSON true != 1), and a
        # high-precision Decimal key keeps its exact tagged digits
        # instead of collapsing onto its float rounding or the same
        # digits typed as a string — exactly like numeric values.
        self.assertNotEqual(intent_key("charge", {True: 5}), base)
        precise = Decimal("0.123456789012345678")
        self.assertNotEqual(intent_key("charge", {precise: 5}),
                            intent_key("charge", {float(precise): 5}))
        self.assertNotEqual(intent_key("charge", {precise: 5}),
                            intent_key("charge", {str(precise): 5}))
        self.assertEqual(
            intent_key("charge", {precise: 5}),
            intent_key("charge",
                       {Decimal("0.1234567890123456780"): 5}))

    def test_enum_intent_keyed_by_value_not_repr(self):
        # A plain Enum member fell through to canonical_json's
        # default=str, keying as "Currency.INR", while the same
        # intent arriving over JSON/MCP carries its value "inr" —
        # a retry re-expressed as JSON keyed as new and could
        # execute twice. (IntEnum/StrEnum already merged, being
        # int/str subclasses; plain Enum is the common case.)
        # An Enum now canonicalises as its value, exactly like
        # the JSON spelling, as a value and as a field name.
        class Currency(Enum):
            INR = "inr"
            USD = "usd"

        class Priority(IntEnum):
            HIGH = 3

        class Channel(StrEnum):
            EMAIL = "email"

        base = intent_key("charge", {"currency": Currency.INR,
                                     "amount": 499})
        self.assertEqual(
            intent_key("charge", {"currency": "inr", "amount": 499}),
            base)
        self.assertEqual(
            intent_key("charge", {"currency": "INR", "amount": 499}),
            base)
        self.assertNotEqual(
            intent_key("charge", {"currency": Currency.USD,
                                  "amount": 499}), base)
        self.assertEqual(intent_key("charge", {"p": Priority.HIGH}),
                         intent_key("charge", {"p": 3}))
        self.assertEqual(intent_key("charge", {"c": Channel.EMAIL}),
                         intent_key("charge", {"c": "email"}))
        # Field names too: {Currency.INR: ...} is the "inr" field,
        # and an IntEnum field name lands on its JSON spelling "3".
        self.assertEqual(intent_key("charge", {Currency.INR: 499}),
                         intent_key("charge", {"inr": 499}))
        self.assertEqual(intent_key("charge", {Priority.HIGH: 499}),
                         intent_key("charge", {"3": 499}))


    def test_uuid_spelling_variants_same_key(self):
        # A UUID object and its plain string already merged (via
        # str()), but the braced "{...}" spelling Windows/Java emit
        # and the "urn:uuid:..." spelling keyed as different
        # intents -- a retry carrying the same customer/order id
        # re-expressed in one of those forms could execute twice.
        # Those two spellings are unambiguously UUIDs, so they now
        # canonicalise to the plain form, as values and field names.
        # The bare 32-hex form deliberately does NOT merge: it is
        # indistinguishable from a hash/token string, and merging it
        # could block a distinct intent as a false duplicate.
        u = uuid.UUID("550e8400-e29b-41d4-a716-446655440000")
        base = intent_key("charge", {"customer": u, "amount": 499})
        for spelling in (str(u), str(u).upper(), "{" + str(u) + "}",
                         "{" + str(u).upper() + "}", u.urn,
                         "URN:UUID:" + str(u).upper()):
            self.assertEqual(
                intent_key("charge", {"customer": spelling,
                                      "amount": 499}), base, spelling)
        self.assertNotEqual(
            intent_key("charge", {"customer": u.hex, "amount": 499}),
            base)
        other = uuid.UUID("550e8400-e29b-41d4-a716-446655440001")
        self.assertNotEqual(
            intent_key("charge", {"customer": "{" + str(other) + "}",
                                  "amount": 499}), base)
        # Not a UUID at all: braces alone do not trigger anything.
        self.assertEqual(canonicalise_intent({"x": "{not-a-uuid}"}),
                         {"x": "{not-a-uuid}"})
        # Field names too, and folding two spellings of one field
        # with different values fails closed like other key folds.
        self.assertEqual(intent_key("charge", {"{" + str(u) + "}": 499}),
                         intent_key("charge", {str(u): 499}))
        self.assertEqual(intent_key("charge", {u: 499}),
                         intent_key("charge", {str(u): 499}))
        with self.assertRaises(ValueError):
            intent_key("charge", {"{" + str(u) + "}": 1, str(u): 2})


class TestLedger(unittest.TestCase):
    def test_begin_idempotent(self):
        led = IntentLedger()
        r1 = led.begin("charge", {"amount": 5})
        r2 = led.begin("charge", {"amount": 5})
        self.assertEqual(r1.key, r2.key)
        self.assertEqual(len(led.all_records()), 1)

    def test_begin_concurrent_connections_same_file(self):
        # Two processes/connections sharing one ledger file racing to
        # begin the same intent: exactly one PENDING record, no
        # UNIQUE-constraint or database-locked crash for the losers.
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            ledgers = [IntentLedger(path) for _ in range(8)]
            errors = []

            def go(led):
                try:
                    for _ in range(20):
                        led.begin("charge", {"to": "v", "amount": 10},
                                  "payments")
                except Exception as exc:  # noqa: BLE001 - collected
                    errors.append(repr(exc))

            threads = [threading.Thread(target=go, args=(led,))
                       for led in ledgers]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errors, [])
            records = ledgers[0].all_records()
            self.assertEqual(len(records), 1)
            self.assertEqual(len(ledgers[0].history(records[0].key)), 1)
        finally:
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(path + suffix):
                    os.unlink(path + suffix)

    def test_committed_is_terminal(self):
        led = IntentLedger()
        rec = led.begin("charge", {"amount": 5})
        led.transition(rec.key, IntentState.COMMITTED, result={"id": 1})
        with self.assertRaises(RuntimeError):
            led.transition(rec.key, IntentState.FAILED)

    def test_history_recorded(self):
        led = IntentLedger()
        rec = led.begin("charge", {"amount": 5})
        led.transition(rec.key, IntentState.UNKNOWN, note="timeout")
        led.transition(rec.key, IntentState.RECONCILED_COMMITTED)
        states = [h["to_state"] for h in led.history(rec.key)]
        self.assertEqual(states, ["pending", "unknown", "reconciled_committed"])

    def test_stats(self):
        led = IntentLedger()
        led.begin("a", {"x": 1})
        self.assertEqual(led.stats(), {"pending": 1})


class TestGuard(unittest.TestCase):
    def test_happy_path_and_dedupe(self):
        calls = []
        guard = OnceGuard()
        fn = lambda: calls.append(1) or {"id": 1}  # noqa: E731
        r1 = guard.execute("charge", {"amount": 5}, fn)
        r2 = guard.execute("charge", {"amount": 5}, fn)
        self.assertEqual(len(calls), 1)
        self.assertTrue(r2.deduplicated)
        self.assertEqual(r1.result, r2.result)

    def test_duplicate_raise_mode(self):
        guard = OnceGuard(on_duplicate="raise")
        guard.execute("charge", {"amount": 5}, lambda: {"id": 1})
        with self.assertRaises(DuplicateBlocked):
            guard.execute("charge", {"amount": 5}, lambda: {"id": 2})

    def test_definite_failure_retries(self):
        attempts = {"n": 0}

        def flaky():
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise DefiniteFailure("503 before commit")
            return {"id": 9}
        result = OnceGuard().execute("charge", {"amount": 5}, flaky)
        self.assertEqual(result.result, {"id": 9})
        self.assertEqual(result.attempts, 3)

    def test_definite_failure_exhausts(self):
        def always():
            raise DefiniteFailure("nope")
        with self.assertRaises(DefiniteFailure):
            OnceGuard(max_attempts=2).execute("c", {"x": 1}, always)

    def test_ambiguous_with_probe_found(self):
        backend = PaymentsBackend()
        guard = OnceGuard()

        def commit_then_timeout(idempotency_key=None):
            backend.charge(to="v", amount=10)
            raise AmbiguousOutcome("timeout after commit")
        result = guard.execute(
            "charge", {"to": "v", "amount": 10, "currency": "INR"},
            commit_then_timeout, probe=backend.probe_charge)
        self.assertTrue(result.reconciled)
        self.assertEqual(len(backend.effects()), 1)

    def test_ambiguous_probe_absent_retries_safely(self):
        backend = PaymentsBackend()
        guard = OnceGuard()
        state = {"n": 0}

        def timeout_then_ok(idempotency_key=None):
            state["n"] += 1
            if state["n"] == 1:
                raise AmbiguousOutcome("timeout before commit")
            return backend.charge(to="v", amount=10)
        result = guard.execute(
            "charge", {"to": "v", "amount": 10, "currency": "INR"},
            timeout_then_ok, probe=backend.probe_charge)
        self.assertEqual(result.state, IntentState.COMMITTED)
        self.assertEqual(len(backend.effects()), 1)

    def test_ambiguous_no_probe_raises_unknown_and_blocks_retry(self):
        guard = OnceGuard()

        def boom():
            raise AmbiguousOutcome("?")
        with self.assertRaises(UnknownOutcome):
            guard.execute("charge", {"amount": 5}, boom)
        # Second call must NOT blind-retry: still unknown, fn not called.
        called = []
        with self.assertRaises(UnknownOutcome):
            guard.execute("charge", {"amount": 5},
                          lambda: called.append(1))
        self.assertEqual(called, [])

    def test_idempotency_key_passed(self):
        seen = {}
        guard = OnceGuard()
        guard.execute("charge", {"amount": 5},
                      lambda idempotency_key: seen.update(k=idempotency_key),
                      supports_idempotency_key=True)
        self.assertTrue(seen["k"].startswith("og_"))

    def test_concurrent_same_intent_executes_once(self):
        guard = OnceGuard()
        calls = []
        lock = threading.Lock()

        def fn():
            with lock:
                calls.append(1)
            return {"id": 1}
        threads = [threading.Thread(
            target=lambda: guard.execute("charge", {"amount": 5}, fn))
            for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(calls), 1)

    def test_wrap_decorator(self):
        backend = PaymentsBackend(keyed=True)
        guard = OnceGuard()

        @guard.wrap("charge", intent_of=lambda to, amount: {"to": to, "amount": amount},
                    supports_idempotency_key=True)
        def charge(to, amount, idempotency_key=None):
            return backend.charge(to=to, amount=amount,
                                  idempotency_key=idempotency_key)
        charge("v", 10)
        charge("v", 10)
        self.assertEqual(len(backend.effects()), 1)


if __name__ == "__main__":
    unittest.main()
