"""Intentionally silent is a separately evidenced outcome, not an empty receipt list."""
from dataclasses import dataclass

TERMINALS = ("suppress", "send")
STATES = (*TERMINALS, "queued")


@dataclass(frozen=True)
class Contract:
    obligation: str
    cutoff: int
    allowed_silence_reasons: frozenset[str]


@dataclass(frozen=True)
class Decision:
    obligation: str
    source: str
    state: str
    reason: str
    tick: int
    receipt_id: str


def classify_silence(contract, *, physical_effects_lower_bound, full_effect_coverage,
                     authoritative_decisions, full_decision_coverage, trusted_source):
    """Return an interpretation confined to the supplied development evidence.

    Both completeness flags and authority are pre-bound separately, never taken
    from a delivery export. Nonterminal queue events do not prove a decision.
    """
    if (type(contract.cutoff) is not int or contract.cutoff < 0
            or not isinstance(contract.obligation, str) or not contract.obligation
            or not isinstance(contract.allowed_silence_reasons, frozenset)
            or not all(isinstance(x, str) and x for x in contract.allowed_silence_reasons)
            or type(physical_effects_lower_bound) is not int or physical_effects_lower_bound < 0
            or type(full_effect_coverage) is not bool or type(full_decision_coverage) is not bool
            or not isinstance(trusted_source, str) or not trusted_source):
        raise ValueError("invalid scope or coverage declaration")
    kept = {}
    for event in authoritative_decisions:
        if not isinstance(event, Decision):
            return "invalid_evidence"
        if event.obligation != contract.obligation or event.source != trusted_source:
            continue
        if (type(event.tick) is not int or event.tick < 0 or event.state not in STATES
                or not isinstance(event.reason, str) or not isinstance(event.receipt_id, str)
                or not event.receipt_id or (event.state == "suppress" and not event.reason)):
            return "invalid_evidence"
        if event.tick > contract.cutoff:
            continue
        if event.receipt_id in kept and kept[event.receipt_id] != event:
            return "invalid_evidence"
        kept[event.receipt_id] = event
    terminal = [e for e in kept.values() if e.state in TERMINALS]
    if len(terminal) > 1:
        return "invalid_evidence"
    if physical_effects_lower_bound > 0 or not contract.allowed_silence_reasons:
        return "not_intentional_silence"
    if terminal:
        event, = terminal
        if event.state != "suppress" or event.reason not in contract.allowed_silence_reasons:
            return "not_intentional_silence"
        if full_effect_coverage and full_decision_coverage:
            return "intentional_silence"
        # Observed suppression is not absence of a delivery or competing terminal.
        return "unknown"
    return "not_intentional_silence" if full_decision_coverage else "unknown"

