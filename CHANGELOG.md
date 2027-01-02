# Changelog

## Unreleased — 2027-01-02
- UUID spelling canonicalisation fix: a UUID object and its plain
  string merged (via `str()`), but the braced `"{...}"` spelling
  Windows/Java emit and the `"urn:uuid:..."` spelling keyed as
  different intents — a retry carrying the same customer/order id
  re-expressed in one of those forms could execute twice. Those
  two unambiguous spellings now canonicalise to the plain form, as
  values and as field names (folding two spellings of one field
  with different values fails closed, like other key folds), and
  UUID objects canonicalise explicitly instead of relying on
  `canonical_json`'s `default=str`. Deliberate boundary: the bare
  32-hex form does NOT merge — it is indistinguishable from a
  hash/token string, and merging it could block a distinct intent
  as a false duplicate. Honest caveat: keys change for intents
  carrying a braced/URN UUID spelling, so records written by older
  versions for such intents will not match new keys; plain-UUID
  and all other intent keys are unchanged. 78 tests.

## Unreleased — 2027-01-01
- Enum canonicalisation fix: a plain `Enum` member is not a
  str/int subclass, so it fell through to `canonical_json`'s
  `default=str` and keyed as `"Currency.INR"`, while the same
  intent arriving over JSON/MCP carries its value `"inr"` — a
  retry re-expressed as JSON keyed as a new intent and could
  execute twice. (`IntEnum`/`StrEnum` already merged via their
  int/str value; plain `Enum` is the common case.) Enum members
  now canonicalise as their value, recursively, as values and as
  field names (`{Currency.INR: …}` is the `"inr"` field). Honest
  caveat: keys change for intents containing plain-Enum values or
  field names, so records written by older versions for such
  intents will not match new keys; JSON-like intent keys are
  unchanged. 77 tests.

## Unreleased — 2026-12-31
- Numeric dict-key canonicalisation fix: numeric values normalised
  (`1 == 1.0 == Decimal("1.00")`) but numeric field names went
  through `str()`, so `{1: …}`, `{1.0: …}` and
  `{Decimal("1.00"): …}` keyed as three intents — a retry with the
  field name re-typed could execute twice. Numeric keys now
  canonicalise like numeric values and land on their JSON string
  spelling (`"1"`, `"1.5"`), which is how the same field arrives
  over JSON/MCP anyway; a bool key stays `"true"`/`"false"`, never
  `1`/`0`, and a high-precision Decimal key keeps its exact tagged
  digits instead of collapsing onto its float rounding or the same
  digits as a string. Honest caveat: keys change for intents with
  float/Decimal field names, so records written by older versions
  for such intents will not match new keys; int and string field
  names (and all JSON-like intents) are unchanged. 76 tests.

## Unreleased — 2026-12-30
- Datetime/date canonicalisation fix: datetimes fell through to
  `canonical_json`'s `default=str`, so the same instant spelled in
  two zones (`10:00+05:30` vs `04:30Z`) keyed as two intents — a
  retry re-expressed in UTC could execute twice — while a naive
  datetime collided with its literal `str()` spelling typed as a
  string, and a plain `date` collided with its ISO string. Aware
  datetimes now convert to UTC and tag by instant
  (`{"__datetime__": "2026-12-30T04:30:00+00:00"}`); naive
  datetimes key as written with no zone assumed and stay distinct
  from every aware spelling; dates tag as `{"__date__": …}` and
  never merge with that day's midnight datetime. A datetime field
  name keys by instant too. Honest caveat: keys change for intents
  containing datetime/date values or field names, so records
  written by older versions for such intents will not match new
  keys; JSON-like intent keys are unchanged. 75 tests.

## Unreleased — 2026-12-29
- Bytes canonicalisation fix: bytes values fell through to
  `canonical_json`'s `default=str`, so `b"abc"` keyed as the string
  `"b'abc'"` — a distinct intent typed as that literal string
  collided and would be blocked as a duplicate — while
  `bytearray(b"abc")`, the same content re-typed, keyed differently
  and could execute twice. Bytes/bytearray now tag exact content as
  hex (`{"__bytes__": "616263"}`, like high-precision Decimal), and
  a UTF-8 bytes field name (`b"Amount"`, msgpack/Redis-style) is the
  same field as its string spelling, volatile names included.
  Honest caveat: keys change for intents containing bytes values or
  bytes field names, so records written by older versions for such
  intents will not match new keys; JSON-like intent keys are
  unchanged. 74 tests.

## Unreleased — 2026-12-28
- Volatile-field spelling fix: volatile fields were matched only in
  snake_case, so the camelCase/kebab-case spellings JSON/MCP tools
  actually emit (`requestId`, `trace-id`, `idempotencyKey`,
  `clientRequestId`) escaped volatile-field dropping and every retry
  — each carrying a fresh id — keyed as a "new" intent that could
  execute twice. Volatile matching is now separator-insensitive
  (`request_id`/`requestId`/`request-id`/`request id` all drop).
  Ordinary fields are not reduced this way: `unit-price`,
  `unit_price` and `unitPrice` stay distinct intents. Honest caveat:
  keys change for intents that carried a non-snake_case volatile
  field, so records written by older versions for such intents will
  not match new keys; all other intent keys are unchanged. 73 tests.

## Unreleased — 2026-12-27
- Invisible-format canonicalisation fix: BOM (U+FEFF), zero-width
  space (U+200B) and word joiner (U+2060) ride along invisibly in
  copy-pasted or model-emitted text, so a retry carrying them in a
  value or field name keyed as a "new" intent, and a volatile key
  prefixed with one (`{"\ufeffrequest_id": …}`) escaped volatile-field
  dropping. `_canonical_str` now strips those three characters for
  values and dict keys alike. ZWJ/ZWNJ are deliberately kept — they
  change meaning in Indic and Persian script (and emoji), so intents
  differing only by them stay distinct. Honest caveat: keys change
  for intents that contained those invisible characters, so records
  written by older versions for such intents will not match new
  keys; all other intent keys are unchanged. 72 tests.

## Unreleased — 2026-12-26
- Dict-key whitespace canonicalisation fix: string values were
  trimmed/whitespace-collapsed but dict keys were not, so a retry
  with padded field names (`{" amount ": 499}`) keyed as a "new"
  intent, and a padded volatile key (`{" request_id ": …}`) escaped
  volatile-field dropping so every retry looked new. Keys now
  canonicalise exactly like string values (shared `_canonical_str`),
  and volatile dropping checks the canonical key. Keys that fold
  together merge / raise on different values, as before. Honest
  caveat: keys change for intents with padded/multi-space field
  names, so records written by older versions for such intents will
  not match new keys; unpadded intent keys are unchanged. 71 tests.

## Unreleased — 2026-12-25
- Dict-key canonicalisation fix: string values were case-folded but
  dict keys were not, so a retry that re-cased field names
  (`{"Amount": 499}` vs `{"amount": 499}`) keyed as a "new" intent
  and could slip past the ledger. `canonicalise_intent` now
  case-folds keys (NFC before/after, like values). Keys that fold
  together with the same value merge; with different values
  (`{"Amount": 5, "amount": 6}`) it raises `ValueError` — fail
  closed instead of silently dropping a field. Honest caveat: keys
  change for intents with non-lowercase field names, so records
  written by older versions for such intents will not match new
  keys; all-lowercase intent keys are unchanged. 70 tests.

## Unreleased — 2026-12-24
- Decimal/set canonicalisation fix: money typed as `Decimal("499.00")`
  keyed differently from `499`/`499.5`, so a re-typed retry could slip
  past the ledger as a "new" intent; and set/frozenset intents keyed
  via `str(set)`, whose order varies across processes (hash
  randomisation), so a restart retry missed the durable ledger.
  `canonicalise_intent` now maps Decimal to int/float when exact
  (high-precision Decimals keep exact tagged digits, never collapsing
  onto their float rounding or the same digits as a string) and sorts
  sets deterministically. Honest caveat: keys change for intents that
  contained Decimal/set values (previously unstable or unmatched
  anyway); plain JSON-like intent keys are unchanged. Other non-JSON
  types still fall back to `str()` — keep intents JSON-like. 69 tests.

## Unreleased — 2026-12-23
- Unicode canonicalisation fix: the same intent typed with composed
  vs decomposed accents (or `ß` vs `SS`) produced different intent
  keys, so a retry could slip past the ledger as a "new" intent.
  `canonicalise_intent` now NFC-normalises and case-folds strings
  (and NFC-normalises dict keys). Honest caveat: intent keys change
  for non-ASCII intents, so records written by older versions for
  such intents will not match new keys; ASCII intent keys are
  unchanged. 68 tests.

## Unreleased — 2026-12-22
- Ledger `begin()` race fix: concurrent connections/processes sharing
  one ledger file and beginning the same intent could crash the loser
  with a UNIQUE-constraint / "database is locked" error (check-then-
  insert was not atomic despite the docstring). Now `INSERT OR IGNORE`
  (only the inserter logs the PENDING transition) plus WAL +
  `busy_timeout`, which `docs/GUARANTEE.md` already claimed. Honest
  limit unchanged: this stops the crash and keeps one record; two
  processes can still both see PENDING and execute — true
  multi-process exactly-once still needs the Postgres adapter
  (roadmap) or backend idempotency keys. 67 tests.

## Unreleased — 2026-12-21
- `split_brain` fault (15th fault): write commits on the majority
  partition, read-back probe hits the minority partition and reports
  'absent' until the partition heals (`wrap_partitioned_probe`).
  Probe-only, so excluded from the single-charge campaign pack (like
  `stale_read`) — demo/benchmark counts unchanged. Honest limit: a
  probe lying 'absent' can talk the guard into a retry; only backend
  idempotency keys collapse that duplicate.

## Unreleased — 2026-12-20
- `clock_skew` fault (14th fault): signed/timestamped request rejected
  before commit for clock skew, skew hint preserved; guarded retry
  commits exactly once. Campaign/demo/benchmark now 11 faults + clean
  (60 / 240 runs per policy). Honest limit: the guard cannot fix the
  clock — caller must resync/re-sign; retrying skewed fails again.

## Unreleased — 2026-12-19
- `batch_reorder` fault (13th fault): batch items land exactly once in
  reverse order with a normal ack. Batch-only, so excluded from the
  single-charge campaign pack (like `partial_batch`/`stale_read`) —
  demo/benchmark counts unchanged. Honest limit: the guard cannot detect
  order from the ack; order-sensitive tools need sequence numbers or
  per-item idempotency keys.

## Unreleased — 2026-12-18
- `quota_429` fault (12th fault): 429 before commit raises DefiniteFailure
  with the Retry-After hint preserved; guarded retry commits exactly once.
  Campaign/demo/benchmark now 10 faults + clean (55 / 220 runs per policy).
  Honest limit: honouring the Retry-After wait is the caller's retry policy;
  the guard bounds attempts, it does not sleep.

## 0.1.0 — 2026-12-17
- Intent ledger (SQLite) + canonical intent keys + state machine
- OnceGuard runtime guard: dedupe, reconcile-before-retry, UnknownOutcome
- 11 deterministic faults; triggered-fault verification; late-commit queue
- Backend-state grader: pass^1/pass^8, duplicate & false-success rates, Wilson CI
- Chaos campaigns with CI gate; Markdown/JSON/JUnit/HTML reports
- MCP stdio fault proxy (drop/duplicate/error/delay write responses)
- Hash-chained traces + recorder + redaction; trace/effect diff
- ddmin shrinker for minimal failing fault sets
- Demo backends (payments/mail/deploy), naive-vs-guarded demo, benchmark
- 58 tests incl. property tests over seeded random fault sequences
