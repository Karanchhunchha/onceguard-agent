"""Guard your own write tool in ~15 lines. Run: python examples/guarded_agent.py"""
from onceguard import IntentLedger, OnceGuard
from onceguard.backends import PaymentsBackend
from onceguard.faults import Fault, FaultInjector, FaultKind

backend = PaymentsBackend(keyed=True)          # honours idempotency keys
injector = FaultInjector([Fault(FaultKind.TIMEOUT_AFTER_COMMIT)])
charge = injector.wrap("charge", backend.charge)  # ack will be lost

guard = OnceGuard(ledger=IntentLedger("onceguard-ledger.db"), scope="payments")
intent = {"to": "vendor-42", "amount": 499, "currency": "INR"}

for attempt in (1, 2):  # agent retries the whole task, as agents do
    result = guard.execute(
        "charge", intent,
        lambda idempotency_key=None: charge(
            to=intent["to"], amount=intent["amount"],
            currency=intent["currency"], idempotency_key=idempotency_key),
        probe=backend.probe_charge,            # read-back reconciliation
        supports_idempotency_key=True)
    print(f"attempt {attempt}: state={result.state.value} "
          f"reconciled={result.reconciled} deduplicated={result.deduplicated}")

print("charges in backend:", len(backend.effects()), "(exactly one)")
