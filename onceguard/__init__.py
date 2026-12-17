"""OnceGuard — prove your AI agent never does it twice.

Deterministic fault injection + intent ledger + reconcile-before-retry
guard + backend-state grading for tool-calling / MCP agents.
By Karan Chhunchha. MIT.
"""
from .backends import DeployBackend, MailBackend, PaymentsBackend
from .campaign import CampaignReport, compare_campaigns, run_campaign
from .diff import diff_effects, diff_traces
from .faults import Fault, FaultInjector, FaultKind, ambiguous_pack, full_pack
from .grader import Grade, Reliability, grade_state, wilson_interval
from .guard import (AmbiguousOutcome, DefiniteFailure, DuplicateBlocked,
                    GuardResult, OnceGuard, UnknownOutcome)
from .ledger import IntentLedger, IntentState, canonicalise_intent, intent_key
from .mcp_proxy import McpFaultProxy, ProxyFault
from .models import Event, Trace
from .recorder import Recorder, VirtualClock
from .shrink import ddmin

__version__ = "0.1.0"
__all__ = [
    "AmbiguousOutcome", "CampaignReport", "DefiniteFailure", "DeployBackend",
    "DuplicateBlocked", "Event", "Fault", "FaultInjector", "FaultKind",
    "Grade", "GuardResult", "IntentLedger", "IntentState", "MailBackend",
    "McpFaultProxy", "OnceGuard", "PaymentsBackend", "ProxyFault",
    "Recorder", "Reliability", "Trace", "UnknownOutcome", "VirtualClock",
    "ambiguous_pack", "canonicalise_intent", "compare_campaigns", "ddmin",
    "diff_effects", "diff_traces", "full_pack", "grade_state", "intent_key",
    "run_campaign", "wilson_interval",
]
