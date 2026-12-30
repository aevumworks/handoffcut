"""Compare an approved logical registry lifetime to recorded refresh recipients; no live actions."""
import argparse
from collections import Counter
from pathlib import Path
from context_roster_receipt import sha,unique,reject
import json,re

LIMIT=8*1024*1024
MAX_EVENTS=50000
MAX_MEMBERS=100000

def keys(obj,want):
    if type(obj) is not dict or set(obj)!=set(want):raise ValueError("invalid lifecycle fields")

def ident(x):
    if type(x) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",x):raise ValueError("bounded literal identity required")
    return x

def parse(raw):
    if type(raw) is not bytes or not 0<len(raw)<=LIMIT:raise ValueError("bounded JSON")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)

def expected(plan):
    keys(plan,("schema","events"))
    if plan["schema"]!="registry-lifecycle-plan-v1" or type(plan["events"]) is not list or not 1<=len(plan["events"])<=MAX_EVENTS:
        raise ValueError("lifecycle roster")
    seen=set();live={};by_server={};frames={};total=0
    for row in plan["events"]:
        if type(row) is not dict:raise ValueError("event")
        op=row.get("op")
        if op=="acquire":
            keys(row,("op","lease","server","owner"))
            lease,server,owner=(ident(row[k]) for k in ("lease","server","owner"))
            if lease in seen:raise ValueError("lease identity reused")
            seen.add(lease);live[lease]=(server,owner);by_server.setdefault(server,set()).add(lease)
        elif op=="release":
            keys(row,("op","lease"));lease=ident(row["lease"])
            if lease not in live:raise ValueError("release without live lease")
            server,_=live.pop(lease);by_server[server].remove(lease)
        elif op=="refresh":
            keys(row,("op","id","server"));key=ident(row["id"]);server=ident(row["server"])
            if key in frames:raise ValueError("duplicate refresh ID")
            members=by_server.get(server,set())
            total+=len(members)
            if total>MAX_MEMBERS:raise ValueError("refresh membership budget")
            frames[key]=(server,frozenset(members))
        else:raise ValueError("unknown lifecycle operation")
    if not frames:raise ValueError("no observed checkpoint requested")
    return frames

def review(plan_raw,obs_raw,pin):
    if sha(plan_raw)!=pin:raise ValueError("approved plan pin")
    want=expected(parse(plan_raw));received=parse(obs_raw)
    keys(received,("schema","plan_sha256","refreshes"))
    if received["schema"]!="registry-lifecycle-capture-v1" or received["plan_sha256"]!=pin or type(received["refreshes"]) is not list or len(received["refreshes"])>MAX_EVENTS:
        raise ValueError("invalid captured roster")
    frames={};total=0
    for row in received["refreshes"]:
        keys(row,("id","server","leases"));key,server=ident(row["id"]),ident(row["server"])
        if key in frames:raise ValueError("duplicate refresh capture")
        values=row["leases"]
        if values is not None:
            if type(values) is not list:raise ValueError("expected list or explicit unavailable")
            total+=len(values)
            if total>MAX_MEMBERS:raise ValueError("observed membership budget")
            values=Counter(map(ident,values))
        frames[key]=(server,values)
    missing=sorted(want.keys()-frames.keys());extra=sorted(frames.keys()-want.keys())
    totals=Counter();details=[]
    for key,(server,members) in sorted(want.items()):
        if key not in frames:continue
        received_server,values=frames[key]
        if received_server!=server:state="wrong_server";absent=stale=duplicate=0
        elif values is None:state="unavailable";absent=stale=duplicate=0
        else:
            absent=len(members-values.keys())
            stale=sum(n for k,n in values.items() if k not in members)
            duplicate=sum(n-1 for n in values.values() if n>1)
            state="different" if absent or stale or duplicate else "matched"
        totals[state]+=1;totals["missing_leases"]+=absent;totals["unexpected_lease_entries"]+=stale;totals["duplicate_entries"]+=duplicate
        if state!="matched" and len(details)<32:
            details.append({"id":key,"status":state,"missing_leases":absent,"unexpected_lease_entries":stale,"duplicate_entries":duplicate})
    return {"scope":"supplied_logical_lease_lifetime_and_refresh_recipient_roster",
            "matched":not(missing or extra) and totals["matched"]==len(want),
            "approved_sha256":pin,"observed_sha256":sha(obs_raw),"expected_refreshes":len(want),
            "observed_refreshes":len(frames),"missing_refreshes":len(missing),"unexpected_refreshes":len(extra),
            "matched_refreshes":totals["matched"],"different_refreshes":totals["different"],
            "unavailable_refreshes":totals["unavailable"],"wrong_server_refreshes":totals["wrong_server"],
            "missing_leases":totals["missing_leases"],"unexpected_lease_entries":totals["unexpected_lease_entries"],
            "duplicate_entries":totals["duplicate_entries"],"differences":details,"execution_authorized":False}

def read(path):
    with path.open("rb") as f:return f.read(LIMIT+1)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("observed",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.approved),read(a.observed),a.require_approved_sha256)
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError):p.exit(2,"registry lifecycle evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
