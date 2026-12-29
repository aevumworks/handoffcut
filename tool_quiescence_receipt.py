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
    if a!=0 or not a<b<c<d:raise ValueError("boundary order")
    abort=events.index("abort_observed") if "abort_observed" in events else None
    settled=events.index("settled") if "settled" in events else None
    valid_abort=abort is not None and b<abort<d
    valid_settle=settled is not None and b<settled<d and (not valid_abort or abort<settled)
    late=sum(e=="effect" for e in events[b+1:])
    return {"qualified":reported_status=="cancelled" and valid_abort and valid_settle and late==0,
            "abort_observed":valid_abort,"settled_before_report":valid_settle,
            "effects_after_cancel_request":late,"reported_cancelled":reported_status=="cancelled"}


def review_pair(approved_target, approved_sibling, rows):
    """One target and one independent sibling; bind by (owner, call_id).

    A sibling must visibly complete exactly one fictional marker, without
    cancellation. This is a deliberately narrow test contract, not a
    general policy for sibling tasks.
    """
    def identity(pair):
        if type(pair) not in (tuple,list) or len(pair)!=2 or any(type(v) is not str or not 1<=len(v)<=128 for v in pair):
            raise ValueError("owner/call identity")
        return tuple(pair)
    target=identity(approved_target);sibling=identity(approved_sibling)
    if target[0]==sibling[0] or type(rows) is not list or len(rows)!=2:
        raise ValueError("independent owners required")
    prior={}
    for row in rows:
        if type(row) is not dict or set(row)!={"owner","call_id","status","events"}:raise ValueError("observation shape")
        key=identity((row["owner"],row["call_id"]))
        if key in prior:raise ValueError("duplicate worker")
        prior[key]=row
    if set(prior)!={target,sibling}:raise ValueError("owner/call roster differs")
    ta,si=prior[target],prior[sibling]
    accepted=review(ta["events"],ta["status"])
    continued=si["status"]=="success" and si["events"]==["started","effect","settled","reported"]
    return {"qualified":accepted["qualified"] and continued,
            "target":accepted,"sibling_completed_without_cancel":continued}
