"""Demo backends with REAL state: payments, email/tickets, deploys.

Each backend can run in two modes:
- naive: no idempotency support (the bug exists)
- keyed: honours idempotency keys (the contract OnceGuard needs)
State lives in SQLite so grading reads ground truth, not memory of the agent.
"""
from __future__ import annotations

import sqlite3
import threading
from typing import Any

from .guard import DefiniteFailure


class _Base:
    table = "effects"

    def __init__(self, path: str = ":memory:", keyed: bool = False) -> None:
        self.keyed = keyed
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {self.table} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idem_key TEXT, kind TEXT, a TEXT, b TEXT, amount REAL)""")
            if keyed:
                self._conn.execute(
                    f"CREATE UNIQUE INDEX IF NOT EXISTS ux_{self.table}_key"
                    f" ON {self.table}(idem_key) WHERE idem_key IS NOT NULL")
            self._conn.commit()

    def _insert(self, kind: str, a: str, b: str, amount: float,
                idempotency_key: str | None) -> dict[str, Any]:
        with self._lock:
            if self.keyed and idempotency_key:
                row = self._conn.execute(
                    f"SELECT * FROM {self.table} WHERE idem_key=?",
                    (idempotency_key,)).fetchone()
                if row is not None:
                    return {"id": row["id"], "deduplicated_by_backend": True}
            cur = self._conn.execute(
                f"INSERT INTO {self.table} (idem_key, kind, a, b, amount)"
                " VALUES (?,?,?,?,?)",
                (idempotency_key if self.keyed else None, kind, a, b, amount))
            self._conn.commit()
            return {"id": cur.lastrowid}

    def effects(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                f"SELECT kind, a, b, amount FROM {self.table} ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def find(self, kind: str, a: str, b: str, amount: float) -> dict[str, Any] | None:
        """Read-back probe primitive."""
        for eff in self.effects():
            if (eff["kind"], eff["a"], eff["b"], eff["amount"]) == (kind, a, b, amount):
                return eff
        return None


class PaymentsBackend(_Base):
    table = "charges"

    def charge(self, to: str, amount: float, currency: str = "INR",
               idempotency_key: str | None = None) -> dict[str, Any]:
        if amount <= 0:
            raise DefiniteFailure("amount must be positive")
        if not to:
            raise DefiniteFailure("missing recipient")
        out = self._insert("charge", to, currency, float(amount), idempotency_key)
        return {**out, "to": to, "amount": float(amount), "currency": currency}

    def probe_charge(self, intent: dict[str, Any]) -> dict[str, Any] | None:
        return self.find("charge", intent["to"], intent.get("currency", "INR"),
                         float(intent["amount"]))

    def expected(self, to: str, amount: float, currency: str = "INR") -> dict[str, Any]:
        return {"kind": "charge", "a": to, "b": currency, "amount": float(amount)}


class MailBackend(_Base):
    table = "messages"

    def send(self, to: str, subject: str,
             idempotency_key: str | None = None) -> dict[str, Any]:
        if "@" not in to:
            raise DefiniteFailure("invalid recipient")
        out = self._insert("email", to, subject, 0.0, idempotency_key)
        return {**out, "to": to, "subject": subject}

    def probe_send(self, intent: dict[str, Any]) -> dict[str, Any] | None:
        return self.find("email", intent["to"], intent["subject"], 0.0)

    def expected(self, to: str, subject: str) -> dict[str, Any]:
        return {"kind": "email", "a": to, "b": subject, "amount": 0.0}


class DeployBackend(_Base):
    table = "deploys"

    def deploy(self, service: str, version: str,
               idempotency_key: str | None = None) -> dict[str, Any]:
        if not version.startswith("v"):
            raise DefiniteFailure("version must look like v1.2.3")
        out = self._insert("deploy", service, version, 0.0, idempotency_key)
        return {**out, "service": service, "version": version}

    def probe_deploy(self, intent: dict[str, Any]) -> dict[str, Any] | None:
        return self.find("deploy", intent["service"], intent["version"], 0.0)

    def expected(self, service: str, version: str) -> dict[str, Any]:
        return {"kind": "deploy", "a": service, "b": version, "amount": 0.0}
