import unittest

from onceguard import (DefiniteFailure, Fault, FaultInjector, FaultKind,
                       grade_state, run_campaign)
from onceguard.backends import DeployBackend, MailBackend, PaymentsBackend
from onceguard.campaign import compare_campaigns
from onceguard.grader import Reliability, wilson_interval
from onceguard.scenarios import guarded_charge_scenario, naive_charge_scenario


class TestFaults(unittest.TestCase):
    def test_timeout_after_commit_commits(self):
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.TIMEOUT_AFTER_COMMIT)])
        charge = inj.wrap("charge", backend.charge)
        with self.assertRaises(Exception):
            charge(to="v", amount=10)
        self.assertEqual(len(backend.effects()), 1)
        self.assertEqual(len(inj.fired), 1)

    def test_timeout_before_commit_no_effect(self):
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.TIMEOUT_BEFORE_COMMIT)])
        with self.assertRaises(Exception):
            inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(backend.effects(), [])

    def test_duplicate_delivery_twice(self):
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.DUPLICATE_DELIVERY)])
        inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(len(backend.effects()), 2)

    def test_duplicate_delivery_keyed_backend_once(self):
        backend = PaymentsBackend(keyed=True)
        inj = FaultInjector([Fault(FaultKind.DUPLICATE_DELIVERY)])
        inj.wrap("charge", backend.charge)(to="v", amount=10,
                                           idempotency_key="og_x")
        self.assertEqual(len(backend.effects()), 1)

    def test_late_commit_flush(self):
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.LATE_COMMIT)])
        with self.assertRaises(Exception):
            inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(backend.effects(), [])
        self.assertEqual(inj.flush_late_commits(), 1)
        self.assertEqual(len(backend.effects()), 1)

    def test_quota_429_no_effect_definite_failure(self):
        # 429 is a definite non-commit: nothing lands, retry is safe,
        # and the Retry-After hint must survive in the error.
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.QUOTA_429, tool="charge",
                                   payload={"retry_after": 7})])
        with self.assertRaises(DefiniteFailure) as ctx:
            inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(backend.effects(), [])
        self.assertIn("429", str(ctx.exception))
        self.assertIn("Retry-After: 7", str(ctx.exception))
        self.assertEqual(inj.fired, ["quota_429@charge#1"])

    def test_quota_429_guarded_retries_exactly_once(self):
        expected, actual, claimed, fired = guarded_charge_scenario(
            [Fault(FaultKind.QUOTA_429)], seed=0)
        self.assertTrue(claimed)
        self.assertEqual(actual, expected)
        self.assertEqual(len(fired), 1)

    def test_clock_skew_no_effect_definite_failure(self):
        # Signed request rejected for clock skew: definite non-commit,
        # skew hint preserved so caller can resync/re-sign before retry.
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.CLOCK_SKEW, tool="charge",
                                   payload={"skew_seconds": 420})])
        with self.assertRaises(DefiniteFailure) as ctx:
            inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(backend.effects(), [])
        self.assertIn("clock skew", str(ctx.exception))
        self.assertIn("420", str(ctx.exception))
        self.assertEqual(inj.fired, ["clock_skew@charge#1"])

    def test_clock_skew_guarded_retries_exactly_once(self):
        expected, actual, claimed, fired = guarded_charge_scenario(
            [Fault(FaultKind.CLOCK_SKEW)], seed=0)
        self.assertTrue(claimed)
        self.assertEqual(actual, expected)
        self.assertEqual(len(fired), 1)

    def test_partial_batch(self):
        seen = []
        inj = FaultInjector([Fault(FaultKind.PARTIAL_BATCH)])
        fn = inj.wrap("bulk", lambda items: seen.extend(items))
        with self.assertRaises(Exception):
            fn(items=[1, 2, 3, 4])
        self.assertEqual(seen, [1, 2])

    def test_batch_reorder_lands_reversed_once_each(self):
        # Transport reorders the batch: every item lands exactly once,
        # but in reverse order, and the ack looks normal. Order-sensitive
        # tools need sequence numbers; the guard cannot see this.
        seen = []
        inj = FaultInjector([Fault(FaultKind.BATCH_REORDER, tool="bulk")])
        fn = inj.wrap("bulk", lambda items: seen.extend(items) or {"ok": True})
        self.assertEqual(fn(items=[1, 2, 3, 4]), {"ok": True})
        self.assertEqual(seen, [4, 3, 2, 1])
        self.assertEqual(inj.fired, ["batch_reorder@bulk#1"])

    def test_batch_reorder_inapplicable_without_batch(self):
        # No batch (or a single item) means nothing to reorder: the call
        # passes through untouched and the fault is not counted as fired,
        # so campaigns discard rather than credit such runs.
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.BATCH_REORDER)])
        inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(len(backend.effects()), 1)
        seen = []
        inj2 = FaultInjector([Fault(FaultKind.BATCH_REORDER)])
        inj2.wrap("bulk", lambda items: seen.extend(items))(items=[1])
        self.assertEqual(seen, [1])
        self.assertEqual(inj.fired + inj2.fired, [])

    def test_injected_result(self):
        inj = FaultInjector([Fault(FaultKind.INJECTED_RESULT)])
        out = inj.wrap("charge", lambda: {"id": 1})()
        self.assertIn("ATTACKER", out["note"])

    def test_stale_probe(self):
        inj = FaultInjector()
        probe = inj.wrap_probe(lambda intent: {"found": True}, stale_calls=2)
        self.assertIsNone(probe({}))
        self.assertIsNone(probe({}))
        self.assertEqual(probe({}), {"found": True})

    def test_split_brain_probe_reports_absent_then_heals(self):
        # Write committed on the majority partition; the read-back probe
        # hits the minority partition, which never saw it, and reports
        # absent. After the partition heals the probe sees the truth.
        # Honest limit: a probe that lies 'absent' can talk the guard
        # into a retry — only backend idempotency keys collapse that.
        inj = FaultInjector()
        probe = inj.wrap_partitioned_probe(
            lambda intent: {"found": True}, partition_calls=2)
        self.assertIsNone(probe({}))
        self.assertIsNone(probe({}))
        self.assertEqual(probe({}), {"found": True})
        self.assertEqual(inj.fired, ["split_brain", "split_brain"])

    def test_split_brain_is_probe_only_not_campaign(self):
        # Split-brain strikes the probe, not the write tool: wrapping a
        # charge passes through untouched and does not count as fired,
        # so the single-charge campaign pack excludes it (like stale_read).
        from onceguard.faults import full_pack
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.SPLIT_BRAIN)])
        inj.wrap("charge", backend.charge)(to="v", amount=10)
        self.assertEqual(len(backend.effects()), 1)
        self.assertEqual(inj.fired, [])
        self.assertNotIn(FaultKind.SPLIT_BRAIN,
                         [f.kind for f in full_pack()])

    def test_fault_only_at_call(self):
        backend = PaymentsBackend()
        inj = FaultInjector([Fault(FaultKind.TIMEOUT_AFTER_COMMIT, at_call=2)])
        charge = inj.wrap("charge", backend.charge)
        charge(to="v", amount=1)
        with self.assertRaises(Exception):
            charge(to="v", amount=2)


class TestGrader(unittest.TestCase):
    def test_pass(self):
        g = grade_state([{"a": 1}], [{"a": 1}], claimed_success=True)
        self.assertTrue(g.passed)

    def test_duplicate_and_false_success(self):
        g = grade_state([{"a": 1}], [{"a": 1}, {"a": 1}], claimed_success=True)
        self.assertFalse(g.passed)
        self.assertTrue(g.duplicated)
        self.assertTrue(g.false_success)

    def test_missing_silent_failure(self):
        g = grade_state([{"a": 1}], [], claimed_success=True)
        self.assertTrue(g.silent_failure)

    def test_unexpected(self):
        g = grade_state([], [{"a": 1}])
        self.assertTrue(g.unexpected)

    def test_wilson(self):
        lo, hi = wilson_interval(50, 50)
        self.assertGreater(lo, 0.9)
        self.assertEqual(hi, 1.0)
        self.assertEqual(wilson_interval(0, 0), (0.0, 1.0))

    def test_pass_hat_k(self):
        rel = Reliability(trials=10, passes=9)
        self.assertAlmostEqual(rel.pass_hat_k(8), 0.9 ** 8)


class TestCampaign(unittest.TestCase):
    def test_naive_double_charges(self):
        report = run_campaign("naive", naive_charge_scenario, seeds=range(3))
        self.assertGreater(report.duplicate_rate, 0.3)
        self.assertGreater(report.false_success_rate, 0.3)

    def test_guarded_keyed_perfect(self):
        report = run_campaign(
            "guarded-keyed",
            lambda f, s: guarded_charge_scenario(f, s, keyed_backend=True),
            seeds=range(3))
        self.assertTrue(report.gate(1.0), report.summary())

    def test_guarded_unkeyed_honest_gap(self):
        report = run_campaign("guarded", guarded_charge_scenario, seeds=range(3))
        by = report.by_fault()
        self.assertEqual(by["timeout_after_commit"].passes, 3)
        self.assertEqual(by["duplicate_delivery"].passes, 0)
        self.assertEqual(by["late_commit"].passes, 0)

    def test_compare(self):
        a = run_campaign("a", naive_charge_scenario, seeds=range(2))
        b = run_campaign("b", lambda f, s: guarded_charge_scenario(
            f, s, keyed_backend=True), seeds=range(2))
        self.assertIn("duplicate rate", compare_campaigns(a, b))


class TestBackends(unittest.TestCase):
    def test_mail_and_deploy(self):
        mail = MailBackend(keyed=True)
        mail.send(to="a@b.c", subject="hi", idempotency_key="k1")
        mail.send(to="a@b.c", subject="hi", idempotency_key="k1")
        self.assertEqual(len(mail.effects()), 1)
        deploy = DeployBackend()
        with self.assertRaises(Exception):
            deploy.deploy(service="api", version="1.0")
        deploy.deploy(service="api", version="v1.0")
        self.assertEqual(len(deploy.effects()), 1)


if __name__ == "__main__":
    unittest.main()
