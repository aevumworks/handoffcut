"""Compare two bounded observations of upload attempts across a local return cut.

No inference that a missing receiver record proves absence; no retry authorization.
"""
FIELDS=("started","receiver_committed","response_created","cancelled")
def validate(row):
    if not isinstance(row,dict) or set(row)!=set(FIELDS)|{"batch_requests"}:
        raise ValueError("invalid observation")
    sets={}
    for field in FIELDS:
        value=row[field]
        if not isinstance(value,list) or len(value)>4096 or any(type(i)is not int or not 1<=i<=4096 for i in value) or len(set(value))!=len(value):
            raise ValueError("invalid attempt roster")
        sets[field]=set(value)
    if type(row["batch_requests"]) is not int or not 0<=row["batch_requests"]<=4096:
        raise ValueError("invalid batch count")
    if any(not sets[k]<=sets["started"] for k in FIELDS[1:]) or not sets["response_created"]<=sets["receiver_committed"] or sets["response_created"]&sets["cancelled"]:
        raise ValueError("contradictory mock trace")
    return sets

def review(caught,final):
    a,b=validate(caught),validate(final)
    if any(not a[k]<=b[k] for k in FIELDS) or final["batch_requests"]<caught["batch_requests"]:
        raise ValueError("nonmonotonic observation")
    return {"started_after_return":sorted(b["started"]-a["started"]),
            "receiver_committed_after_return":sorted(b["receiver_committed"]-a["receiver_committed"]),
            "receiver_committed_without_response":sorted(b["receiver_committed"]-b["response_created"]),
            "receiver_committed_and_cancelled":sorted(b["receiver_committed"]&b["cancelled"]),
            "started_without_observed_commit":sorted(b["started"]-b["receiver_committed"]),
            "retry_authorized":False,"cleanup_authorized":False}
