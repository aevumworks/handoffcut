"""Qualify one known running cooperative tool's observed cancellation trace."""
EVENTS={"started","cancel_request","abort_observed","cancel_return","effect","settled","reported"}

def review(events, reported_status):
    """Require explicit abort, no observed effect after request, and settlement
    before report. This is strict, scoped evidence, not an authenticity proof,
    rollback mechanism, or retry authorization.
    """
    if type(events) is not list or len(events)>128 or any(type(x) is not str or x not in EVENTS for x in events):
        raise ValueError("trace roster")
    for event in ("started","cancel_request","cancel_return","reported"):
        if events.count(event)!=1:raise ValueError("required boundary")
    for event in ("abort_observed","settled"):
        if events.count(event)>1:raise ValueError("duplicate lifecycle")
    a,b,c,d=(events.index(e) for e in ("started","cancel_request","cancel_return","reported"))
    if not a<b<c<d:raise ValueError("boundary order")
    abort=events.index("abort_observed") if "abort_observed" in events else None
    settled=events.index("settled") if "settled" in events else None
    valid_abort=abort is not None and b<abort<d
    valid_settle=settled is not None and b<settled<d and (not valid_abort or abort<settled)
    late=sum(e=="effect" for e in events[b+1:])
    return {"qualified":reported_status=="cancelled" and valid_abort and valid_settle and late==0,
            "abort_observed":valid_abort,"settled_before_report":valid_settle,
            "effects_after_cancel_request":late,"reported_cancelled":reported_status=="cancelled"}
