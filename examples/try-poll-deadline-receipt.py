"""Independent policy receipt with actual local adapter and negative traces."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from itertools import product
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from polling_deadline import poll_until
from poll_deadline_receipt import review

def dump(obj):return json.dumps(obj,sort_keys=True).encode()
def contract(timeout=10,max_attempts=20,budget=True):
    return {"operation_id":"demo","timeout_ns":timeout,"max_attempts":max_attempts,"require_remaining_budget":budget}
def trace(r):
    return {"operation_id":"demo","complete":True,"attempts":r["trace"],"terminal":{"status":r["status"],"at_ns":r["elapsed_ns"]}}
def actual(timeout,duration,done,limit=20):
    t=0;n=0
    def clock():return t
    def sleep(ns):
        nonlocal t
        t+=ns
    def fetch(remaining):
        nonlocal t,n
        n+=1;t+=duration
        return ("done" if n==done else "pending",None)
    return trace(poll_until(fetch,timeout_ns=timeout,initial_delay_ns=1,max_delay_ns=4,max_attempts=limit,clock=clock,sleep=sleep))

def trial():
    base=contract();good=actual(10,1,2);timeout=actual(10,0,None)
    cases=[("done",base,good,0),("timeout",base,timeout,0),("late_completion_rejected",base,actual(10,10,1),0),
           ("valid_attempt_limit",contract(max_attempts=2),actual(10,0,None,2),0)]
    def bad(label,mutate):
        obj=json.loads(dump(good));mutate(obj);cases.append((label,base,obj,1))
    bad("wrong_operation",lambda d:d.update(operation_id="other"))
    bad("unknown_coverage",lambda d:d.update(complete=False))
    bad("missing_budget",lambda d:d["attempts"][0].update(remaining_ns=None))
    bad("excess_budget",lambda d:d["attempts"][0].update(remaining_ns=11))
    bad("late_success",lambda d:(d["attempts"][-1].update(end_ns=10),d["terminal"].update(at_ns=10)))
    bad("premature_timeout",lambda d:d["terminal"].update(status="timeout"))
    bad("unknown_terminal",lambda d:d["terminal"].update(status="external_guard"))
    bad("after_terminal",lambda d:(d["attempts"].append({"start_ns":4,"end_ns":5,"state":"pending","remaining_ns":6}),d["terminal"].update(at_ns=5)))
    bad("late_poll",lambda d:(d["attempts"].append({"start_ns":10,"end_ns":11,"state":"pending","remaining_ns":None}),d["terminal"].update(status="timeout",at_ns=11)))
    bad("unfinished",lambda d:(d["attempts"][-1].update(end_ns=None,state="unknown"),d["terminal"].update(status="timeout",at_ns=10)))
    with TemporaryDirectory() as tmp:
        a,b=Path(tmp)/"contract.json",Path(tmp)/"trace.json";rows=[]
        for name,approval,evidence,expected in cases:
            raw=dump(approval);a.write_bytes(raw);b.write_bytes(dump(evidence));pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-S","-B",str(ROOT/"poll_deadline_receipt.py"),str(a),str(b),"--require-contract-sha256",pin]
            p=subprocess.run(cmd,capture_output=True,timeout=30);assert p.returncode==expected,(name,p.stdout,p.stderr)
            rows.append({"name":name,"exit":expected,"violations":json.loads(p.stdout)["violations"]})
        assert subprocess.run(cmd[:-1]+["0"*64],capture_output=True,timeout=30).returncode==2
        malformed=json.loads(dump(good));malformed["attempts"][1]["start_ns"]=0
        a.write_bytes(dump(base));b.write_bytes(dump(malformed));pin=hashlib.sha256(a.read_bytes()).hexdigest()
        assert subprocess.run(cmd[:-1]+[pin],capture_output=True,timeout=30).returncode==2
        b.write_bytes(b'{"complete":true,"complete":false}')
        assert subprocess.run(cmd[:-1]+[pin],capture_output=True,timeout=30).returncode==2
    generated=0
    for limit,duration,done in product(range(1,16),range(5),range(1,7)):
        approved=dump(contract(limit));observed=dump(actual(limit,duration,done))
        assert review(approved,observed,hashlib.sha256(approved).hexdigest())["matched"]
        generated+=1
    return {"cases":rows,"actual_adapter_generated_traces":generated,"wrong_pin_exit":2,"malformed_trace_refusals":2}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
