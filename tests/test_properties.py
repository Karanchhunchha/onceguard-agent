"""Property-style tests: invariants over many seeded fault sequences."""
import os
import random
import tempfile
import unittest

from onceguard import Fault, FaultKind, IntentLedger, OnceGuard
from onceguard.backends import PaymentsBackend
from onceguard.faults import FaultInjector
from onceguard.guard import AmbiguousOutcome, DefiniteFailure, UnknownOutcome

ALL_KINDS = list(FaultKind)


class TestProperties(unittest.TestCase):
    def test_keyed_backend_never_duplicates_under_random_faults(self):
        for seed in range(60):
            rng = random.Random(seed)
            faults = [Fault(rng.choice(ALL_KINDS), at_call=rng.randint(1, 3))
                      for _ in range(rng.randint(0, 3))]
            backend = PaymentsBackend(keyed=True)
            injector = FaultInjector(faults, seed=seed)
            charge = injector.wrap("charge", backend.charge)
            guard = OnceGuard(ledger=IntentLedger())
            intent = {"to": "v", "amount": 10, "currency": "INR"}
            for _ in range(3):  # agent retries the whole task
                try:
                    guard.execute(
                        "charge", intent,
                        lambda idempotency_key=None: charge(
                            to="v", amount=10, currency="INR",
                            idempotency_key=idempotency_key),
                        probe=backend.probe_charge,
                        supports_idempotency_key=True)
                    break
                except (UnknownOutcome, DefiniteFailure):
                    continue
            injector.flush_late_commits()
            self.assertLessEqual(len(backend.effects()), 1,
                                 f"seed={seed} faults={faults}")

    def test_ledger_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ledger.db")
            backend = PaymentsBackend()
            guard1 = OnceGuard(ledger=IntentLedger(path))
            guard1.execute("charge", {"to": "v", "amount": 10},
                           lambda: backend.charge(to="v", amount=10))
            # "Restart": new guard, same ledger file. Must not re-charge.
            guard2 = OnceGuard(ledger=IntentLedger(path))
            result = guard2.execute(
                "charge", {"to": "v", "amount": 10},
                lambda: backend.charge(to="v", amount=10))
            self.assertTrue(result.deduplicated)
            self.assertEqual(len(backend.effects()), 1)

    def test_unknown_survives_restart_and_reconciles(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "ledger.db")
            backend = PaymentsBackend()
            guard1 = OnceGuard(ledger=IntentLedger(path))

            def commit_then_crash():
                backend.charge(to="v", amount=10)
                raise AmbiguousOutcome("crash")
            with self.assertRaises(UnknownOutcome):
                guard1.execute("charge",
                               {"to": "v", "amount": 10, "currency": "INR"},
                               commit_then_crash)
            guard2 = OnceGuard(ledger=IntentLedger(path))
            result = guard2.execute(
                "charge", {"to": "v", "amount": 10, "currency": "INR"},
                lambda: backend.charge(to="v", amount=10),
                probe=backend.probe_charge)
            self.assertTrue(result.reconciled)
            self.assertEqual(len(backend.effects()), 1)


if __name__ == "__main__":
    unittest.main()
