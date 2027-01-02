# Guarantee & threat model

## What OnceGuard guarantees
1. **With idempotency-key support OR a read-back probe**: at-most-once
   committed effect per canonical intent, across retries and process
   restarts (durable SQLite ledger), for every ambiguous-ack fault in the
   fault pack (timeout/error/crash after commit).
2. **With both**: also duplicate delivery and late commit collapse to one
   effect (benchmark: 240/240 state-graded runs).
3. **With neither**: duplicates after a *known* commit are blocked, and
   ambiguous outcomes raise `UnknownOutcome` and block blind retry until a
   human/probe reconciles. Detection + refusal, not magic.

## What it does not guarantee
- Exactly-once against a backend with no keys, no queryable status, and
  unbounded late commits. That is impossible client-side; the two failing
  cells in the demo (duplicate_delivery, late_commit on an unkeyed backend)
  are the proof, kept visible on purpose.
- Semantic intent equivalence beyond canonicalisation: "pay vendor" vs
  "send money to vendor-42" are different intents unless the caller maps
  them to the same structured intent. Callers own intent design.
  Canonicalisation does cover Unicode equivalence (NFC + case-fold +
  whitespace trim/collapse + invisible-format stripping (BOM,
  zero-width space, word joiner; ZWJ/ZWNJ kept, they change meaning
  in Indic/Persian script) of values and dict keys, so
  composed/decomposed accents, `ß`/`SS`, `{"Amount": 499}` and
  `{" amount ": 499}` vs `{"amount": 499}` match, and a padded or
  BOM-prefixed volatile key still drops, and volatile matching is
  separator-insensitive so camelCase/kebab-case `requestId` /
  `trace-id` drop like `request_id` while ordinary fields keep
  their separators (`unit-price` != `unit_price`); keys folding
  together with different values raise instead of dropping a field)
  and numeric/set/bytes/datetime typing (`Decimal("499.00")` == `499`
  including numeric dict keys, so `{1: …}` == `{1.0: …}` ==
  `{"1": …}` while `{True: …}` stays distinct,
  sets key deterministically across processes, bytes/bytearray tag
  exact content so `b"abc"` cannot collide with the string
  `"b'abc'"` and a UTF-8 bytes field name matches its string
  spelling, aware datetimes key by instant in UTC so
  `10:00+05:30` == `04:30Z` while naive datetimes key as written
  with no zone assumed and dates tag separately from their ISO
  string and from midnight datetime, and Enum members key by their
  value so `Currency.INR` == `"inr"`, its JSON/MCP spelling, as a
  value and as a field name, and UUIDs key in their plain spelling
  so the braced `"{...}"` and `"urn:uuid:..."` forms are the same
  id as the plain string — while the bare 32-hex form deliberately
  does not merge, being indistinguishable from a hash/token
  string; 2026-12-24/25/26/27/28/29/30/31, 2027-01-01/02).
  Keys
  for unpadded all-lowercase JSON-like intents without invisible
  format characters or non-snake_case volatile fields are unchanged;
  other non-JSON types fall back
  to `str()`.
- Multi-process exactly-once: the in-process lock serialises threads,
  and a shared SQLite ledger file (WAL + busy_timeout, atomic
  `begin()`) keeps one record per intent without crashing concurrent
  beginners — but two processes can still both observe PENDING and
  execute. Cross-process exactly-once needs backend idempotency keys
  or the future Postgres adapter (roadmap).
- Malicious tool servers: injected tool output is a fault we *simulate*;
  content-level defence belongs to a guardrail layer (e.g. PromptShield).

## Threats modelled
Lost acks, duplicate transport delivery, late commits, partial batches,
malformed acks, stale read-back probes, agent crash after ack, batch
reorder (items land once, reversed, ack normal — order needs sequence
numbers, the guard cannot see it), quota 429
(definite non-commit; the Retry-After wait/backoff itself is the caller's
retry policy — the guard bounds attempts, it does not sleep), clock skew
(signed request rejected before commit; caller must resync/re-sign, the
guard cannot fix the clock), split-brain probe (probe reads the
minority partition and reports 'absent' for a committed write; only
backend keys collapse the retry it can cause), injected
instructions in tool results, paraphrased retries, restart between commit
and recording.
