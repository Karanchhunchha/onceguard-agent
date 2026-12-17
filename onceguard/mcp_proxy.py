"""MCP fault proxy: sit between an MCP client and server, break writes.

Pure message-transform core (fully unit-testable) + a stdio pump.
Intercepts JSON-RPC `tools/call`; read tools pass through untouched
unless explicitly listed as writes. Faults:
- drop_response: server commits, client sees a timeout  (the killer)
- duplicate_request: same tools/call delivered twice
- error_after_commit: server commits, client sees JSON-RPC error
- delay_response: ack arrives after the client's patience
Deterministic: seeded RNG, call counting, fired-fault log.
"""
from __future__ import annotations

import json
import random
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

WRITE_HINTS = ("create", "update", "delete", "send", "charge", "pay",
               "deploy", "write", "post", "put", "insert", "refund",
               "transfer", "book", "cancel", "publish", "merge")


def looks_like_write(tool_name: str, write_tools: set[str] | None = None) -> bool:
    if write_tools is not None:
        return tool_name in write_tools
    name = tool_name.lower()
    return any(hint in name for hint in WRITE_HINTS)


@dataclass
class ProxyFault:
    action: str            # drop_response|duplicate_request|error_after_commit|delay_response
    at_call: int = 1
    tool: str | None = None
    delay_s: float = 0.0


@dataclass
class McpFaultProxy:
    faults: list[ProxyFault] = field(default_factory=list)
    write_tools: set[str] | None = None
    seed: int = 0
    calls: dict[str, int] = field(default_factory=dict)
    fired: list[str] = field(default_factory=list)
    _pending_drop: set[Any] = field(default_factory=set)
    _pending_error: dict[Any, str] = field(default_factory=dict)
    _pending_delay: dict[Any, float] = field(default_factory=dict)

    def _due(self, tool: str) -> ProxyFault | None:
        n = self.calls.get(tool, 0)
        for fault in self.faults:
            if fault.at_call == n and fault.tool in (None, tool):
                return fault
        return None

    def client_to_server(self, msg: dict[str, Any]) -> list[dict[str, Any]]:
        """Transform one client message into 0..n server messages."""
        if msg.get("method") != "tools/call":
            return [msg]
        tool = (msg.get("params") or {}).get("name", "")
        if not looks_like_write(tool, self.write_tools):
            return [msg]
        self.calls[tool] = self.calls.get(tool, 0) + 1
        fault = self._due(tool)
        if fault is None:
            return [msg]
        self.fired.append(f"{fault.action}@{tool}#{fault.at_call}")
        req_id = msg.get("id")
        if fault.action == "duplicate_request":
            return [msg, dict(msg)]
        if fault.action == "drop_response":
            self._pending_drop.add(req_id)
            return [msg]
        if fault.action == "error_after_commit":
            self._pending_error[req_id] = tool
            return [msg]
        if fault.action == "delay_response":
            self._pending_delay[req_id] = fault.delay_s
            return [msg]
        return [msg]

    def server_to_client(self, msg: dict[str, Any],
                         sleep: Callable[[float], None] = time.sleep
                         ) -> list[dict[str, Any]]:
        req_id = msg.get("id")
        if req_id in self._pending_drop:
            self._pending_drop.discard(req_id)
            return []  # committed server-side; client times out
        if req_id in self._pending_error:
            tool = self._pending_error.pop(req_id)
            return [{"jsonrpc": "2.0", "id": req_id,
                     "error": {"code": -32000,
                               "message": f"{tool}: internal error (after commit)"}}]
        if req_id in self._pending_delay:
            sleep(self._pending_delay.pop(req_id))
        return [msg]


def run_stdio_proxy(server_cmd: list[str], proxy: McpFaultProxy) -> int:
    """Pump newline-delimited JSON-RPC between this process and a server."""
    import subprocess
    import threading

    proc = subprocess.Popen(server_cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True, bufsize=1)
    assert proc.stdin and proc.stdout

    def pump_server() -> None:
        for line in proc.stdout:  # type: ignore[union-attr]
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                print(line, flush=True)
                continue
            for out in proxy.server_to_client(msg):
                print(json.dumps(out), flush=True)

    thread = threading.Thread(target=pump_server, daemon=True)
    thread.start()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        for out in proxy.client_to_server(msg):
            proc.stdin.write(json.dumps(out) + "\n")
            proc.stdin.flush()
    proc.stdin.close()
    return proc.wait()
