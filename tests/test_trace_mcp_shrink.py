import json
import unittest

from onceguard import Event, McpFaultProxy, Recorder, Trace, ddmin, diff_traces
from onceguard.mcp_proxy import ProxyFault, looks_like_write
from onceguard.redact import redact_text, redact_value


class TestTrace(unittest.TestCase):
    def _trace(self):
        with Recorder("agent", task="pay", seed=7, virtual_clock=True) as rec:
            pay = rec.tool("charge")(lambda amount: {"id": 1})
            pay(499)
            rec.llm_call("model-x", "pay vendor", "done", tokens_in=10,
                         tokens_out=5, cost_usd=0.01)
            return rec.finish("done")

    def test_chain_verifies(self):
        trace = self._trace()
        ok, errors = trace.verify_chain()
        self.assertTrue(ok, errors)
        self.assertEqual(trace.tool_sequence(), ["charge"])
        self.assertEqual(trace.total_tokens, 15)

    def test_tamper_detected(self):
        trace = self._trace()
        trace.events[1].payload["args"] = [999999]
        ok, errors = trace.verify_chain()
        self.assertFalse(ok)
        self.assertTrue(errors)

    def test_jsonl_roundtrip(self):
        trace = self._trace()
        clone = Trace.from_jsonl(trace.to_jsonl())
        self.assertEqual(clone.signature(), trace.signature())
        self.assertTrue(clone.verify_chain()[0])

    def test_bad_kind_rejected(self):
        with self.assertRaises(ValueError):
            Event(kind="nope")

    def test_redaction_in_recorder(self):
        with Recorder("agent") as rec:
            rec.emit("note", "x", {"api_key": "sk-1234567890abcdefghij",
                                   "msg": "mail me at a@b.com"})
            payload = rec.trace.events[-1].payload
        self.assertEqual(payload["api_key"], "[REDACTED:key]")
        self.assertNotIn("a@b.com", payload["msg"])


class TestRedact(unittest.TestCase):
    def test_card_luhn(self):
        out, hits = redact_text("card 4111 1111 1111 1111 end")
        self.assertIn("card", hits)
        out2, hits2 = redact_text("number 1234 5678 9012 3456 end")
        self.assertNotIn("card", hits2)

    def test_secret_keys(self):
        out, _ = redact_value({"password": "hunter2", "ok": 1})
        self.assertEqual(out["password"], "[REDACTED:key]")
        self.assertEqual(out["ok"], 1)


class TestDiff(unittest.TestCase):
    def test_identical_and_divergent(self):
        def make(tools):
            with Recorder("a", virtual_clock=True) as rec:
                for t in tools:
                    rec.emit("tool_call", t, {})
                return rec.finish("x")
        a, b = make(["search", "charge"]), make(["search", "charge", "charge"])
        self.assertTrue(diff_traces(a, a).identical)
        d = diff_traces(a, b)
        self.assertFalse(d.identical)
        self.assertIn("tool_call:charge", d.only_in_b)


class TestMcpProxy(unittest.TestCase):
    def _call(self, tool="charge_card", req_id=1):
        return {"jsonrpc": "2.0", "id": req_id, "method": "tools/call",
                "params": {"name": tool, "arguments": {"amount": 5}}}

    def test_write_detection(self):
        self.assertTrue(looks_like_write("send_email"))
        self.assertFalse(looks_like_write("search_docs"))
        self.assertTrue(looks_like_write("anything", {"anything"}))

    def test_drop_response(self):
        proxy = McpFaultProxy(faults=[ProxyFault("drop_response")])
        self.assertEqual(len(proxy.client_to_server(self._call())), 1)
        self.assertEqual(proxy.server_to_client(
            {"jsonrpc": "2.0", "id": 1, "result": {}}), [])
        self.assertEqual(len(proxy.fired), 1)

    def test_duplicate_request(self):
        proxy = McpFaultProxy(faults=[ProxyFault("duplicate_request")])
        self.assertEqual(len(proxy.client_to_server(self._call())), 2)

    def test_error_after_commit(self):
        proxy = McpFaultProxy(faults=[ProxyFault("error_after_commit")])
        proxy.client_to_server(self._call())
        out = proxy.server_to_client({"jsonrpc": "2.0", "id": 1, "result": {}})
        self.assertIn("error", out[0])

    def test_read_tool_untouched(self):
        proxy = McpFaultProxy(faults=[ProxyFault("drop_response")])
        proxy.client_to_server(self._call(tool="search_docs"))
        out = proxy.server_to_client({"jsonrpc": "2.0", "id": 1, "result": {}})
        self.assertEqual(len(out), 1)
        self.assertEqual(proxy.fired, [])

    def test_non_tool_message_passthrough(self):
        proxy = McpFaultProxy(faults=[ProxyFault("drop_response")])
        msg = {"jsonrpc": "2.0", "id": 9, "method": "tools/list"}
        self.assertEqual(proxy.client_to_server(msg), [msg])


class TestShrink(unittest.TestCase):
    def test_ddmin_finds_single_cause(self):
        items = ["a", "b", "c", "d", "e"]
        minimal, evals = ddmin(items, lambda s: "c" in s)
        self.assertEqual(minimal, ["c"])
        self.assertGreater(evals, 0)

    def test_ddmin_pair_cause(self):
        minimal, _ = ddmin([1, 2, 3, 4], lambda s: 2 in s and 4 in s)
        self.assertEqual(sorted(minimal), [2, 4])

    def test_ddmin_rejects_non_failing(self):
        with self.assertRaises(ValueError):
            ddmin([1, 2], lambda s: False)


if __name__ == "__main__":
    unittest.main()
