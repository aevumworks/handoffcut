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


def review_files(plan_bytes,observed_bytes,pin):
    """Read-only verification of a caller-approved target/sibling trace policy."""
    import json,hashlib
    def unique(items):
        obj={}
        for key,val in items:
            if key in obj:raise ValueError("duplicate JSON key")
            obj[key]=val
        return obj
    def invalid(_):raise ValueError("nonfinite JSON")
    def parse(data,limit):
        if type(data) is not bytes or not 1<=len(data)<=limit:raise ValueError("JSON bounds")
        return json.loads(data.decode("utf8"),object_pairs_hook=unique,parse_constant=invalid)
    if type(plan_bytes) is not bytes or hashlib.sha256(plan_bytes).hexdigest()!=pin:
        raise ValueError("approved plan digest")
    plan=parse(plan_bytes,8192)
    if type(plan) is not dict or set(plan)!={"contract","target","sibling"} or plan["contract"]!="single-target-one-marker-sibling-v1":
        raise ValueError("explicit scope required")
    obs=parse(observed_bytes,32768)
    if type(obs) is not dict or set(obs)!={"plan_sha256","workers"} or obs["plan_sha256"]!=pin:
        raise ValueError("observed plan binding")
    report=review_pair(plan["target"],plan["sibling"],obs["workers"])
    return report|{"plan_sha256":pin,"observed_sha256":hashlib.sha256(observed_bytes).hexdigest()}


def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description="Verify stored scoped tool cancellation traces")
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-plan-sha256",required=True)
    args=p.parse_args()
    try:
        with args.approved.open("rb") as f:plan=f.read(8193)
        with args.observed.open("rb") as f:observed=f.read(32769)
        r=review_files(plan,observed,args.require_plan_sha256)
    except (OSError,ValueError,RecursionError):
        p.exit(2,"scoped cancellation evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["qualified"])

if __name__=="__main__":
    raise SystemExit(main())
