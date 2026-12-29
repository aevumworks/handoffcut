"""Review captured logical callbacks separately from transport attempts."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from poll_deadline_receipt import review_wire_admission
def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def require(ok):
    if not ok:raise ValueError("unexpected wire admission evidence")
EXPECTED={
    "429_retry":("timeout",[0,820]),"503_retry":("timeout",[0,820]),
    "429_scoped":("http_429",[0]),"503_scoped":("timeout",[0,820]),
    "429_no_retry":("http_429",[0]),"503_no_retry":("http_503",[0]),
    "429_short_scoped":("done",[0,120]),"success":("done",[0]),
}
def check():
    data=json.loads((ROOT/"openai-poll-wire-attempts-observed.json").read_text())
    out=[];seen=set();controls=0
    for r in data:
        key=r["case"];require(key not in seen);seen.add(key)
        status,starts=EXPECTED[key]
        require(r["status"]==status and [x["start_ms"] for x in r["physical"]]==starts)
        require(len(r["logical"])==1 and all(x["read_timeout_ms"]==700 for x in r["physical"]))
        fs=[{k.replace("_ms","_ns"):v*10**6 for k,v in x.items()} for x in r["logical"]]
        ws=[{"fetch_index":x["fetch_index"],"start_ns":x["start_ms"]*10**6,"read_timeout_ns":x["read_timeout_ms"]*10**6}
            for x in r["physical"]]
        c={"operation_id":key,"timeout_ns":700*10**6,"max_fetches":1,"max_wire_attempts":1,"require_remaining_budget":True}
        t={"operation_id":key,"complete":True,"fetches":fs,"wire_attempts":ws}
        pin=hashlib.sha256(raw(c)).hexdigest()
        result=review_wire_admission(raw(c),raw(t),pin)
        require(result["matched"]==(len(starts)==1))
        require(result["late_wire_indexes"]==([1] if len(starts)==2 and starts[1]>=700 else []))
        require(result["unqualified_wire_budget_indexes"]==([1] if len(starts)==2 else []))
        out.append({"case":key,"matched":result["matched"],"violations":result["violations"]})
        for altered in (dict(t,complete=False),dict(t,operation_id="wrong"),
                        dict(t,wire_attempts=[dict(ws[0],read_timeout_ns=None)]+ws[1:])):
            require(not review_wire_admission(raw(c),raw(altered),pin)["matched"]);controls+=1
    require(seen==set(EXPECTED))
    return {"cases":len(seen),"wire_admission_matches":sum(r["matched"] for r in out),"negative_controls":controls,"rows":out}
if __name__=="__main__":print(json.dumps(check(),sort_keys=True))
