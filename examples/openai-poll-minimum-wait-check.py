"""Independently check captured virtual request times, deadline and pacing."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from poll_deadline_receipt import review
def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def require(ok):
    if not ok:raise ValueError("unexpected pacing evidence")
def check():
    d=json.loads((ROOT/"openai-poll-minimum-wait-observed.json").read_text())
    seen=set();matched=0;controls=0
    for r in d["rows"]:
        ident=(r["case"],r["kind"],r["guard"]);require(ident not in seen);seen.add(ident)
        p={"operation_id":f"{ident[0]}:{ident[1]}:{ident[2]}",
           "timeout_ns":(700 if ident[0]=="deadline_cut" else 1500)*10**6,
           "max_attempts":10000,"require_remaining_budget":True}
        pin=hashlib.sha256(raw(p)).hexdigest()
        require(r["deadline_contract"]==p and r["contract_sha256"]==pin)
        evidence=r["observations"];attempts=evidence["attempts"]
        require(review(raw(p),raw(evidence),pin)["matched"])
        require(len(attempts)==len(r["hints_ms"]))
        require([x["start_ns"]//10**6 for x in attempts]==r["starts_ms"])
        require(evidence["terminal"]["status"]==r["status"] and evidence["terminal"]["at_ns"]//10**6==r["time_ms"])
        def pacing(trace):
            return [i for i in range(1,len(trace))
                    if trace[i]["start_ns"]-trace[i-1]["end_ns"]<max(200,r["hints_ms"][i-1])*10**6]
        early=pacing(attempts)
        require(early==r["early_indexes"])
        require(not early if r["guard"] or r["case"]=="constant" else bool(early))
        matched+=not early
        # All traces have at least two attempts. Moving the second start
        # to the prior end reveals a pacing violation even when times
        # remain strictly ordered and the independent deadline passes.
        changed=[dict(x) for x in attempts];changed[1]["start_ns"]=changed[0]["end_ns"]
        changed[1]["remaining_ns"]=p["timeout_ns"]-changed[1]["start_ns"]
        require(1 in pacing(changed))
        require(review(raw(p),raw(dict(evidence,attempts=changed)),pin)["matched"])
        controls+=1
    expected={(case,kind,g) for case in ("rising","decreasing","deadline_cut","early_sleep","constant")
              for kind in ("file","batch") for g in (False,True)}
    require(seen==expected)
    return {"observations":len(seen),"deadline_matches":len(seen),"pacing_matches":matched,"negative_controls":controls}
if __name__=="__main__":print(json.dumps(check(),sort_keys=True))
