"""Offline snapshot timing trial; no real notification API."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
def snap(scope,latest,eligible=True):
    return {"scope":scope,"state":"present","latest":latest,"eligible":eligible if latest is not None else False}
def missing(scope,state="omitted"):return {"scope":scope,"state":state}
def notice(step,scope,id):return {"step":step,"scope":scope,"id":id}
def encode(d):return json.dumps(d,sort_keys=True).encode()

def trial():
    fixtures=[
        ("id_before_list",[missing("A"),snap("A","M1"),snap("A","M2")],[notice(2,"A","M2")],[notice(1,"A","M1"),notice(2,"A","M2")]),
        ("list_before_id",[missing(None),snap("A","M1"),snap("A","M2")],[notice(2,"A","M2")],None),
        ("same_after_omission",[snap("A","M1"),snap("A","M2"),missing("A"),snap("A","M2")],[notice(1,"A","M2")],[notice(1,"A","M2"),notice(3,"A","M2")]),
        ("same_after_unavailable",[snap("A","M1"),snap("A","M2"),missing("A","unavailable"),snap("A","M2")],[notice(1,"A","M2")],None),
        ("new_after_omission",[snap("A","M1"),snap("A","M2"),missing("A"),snap("A","M3")],[notice(1,"A","M2"),notice(3,"A","M3")],[notice(3,"A","M3"),notice(1,"A","M2")]),
        ("known_empty",[snap("A",None),snap("A","M1")],[notice(1,"A","M1")],None),
        ("scope_change",[snap("A","M1"),snap("B","B1"),snap("B","B2")],[notice(2,"B","B2")],[notice(1,"B","B1"),notice(2,"B","B2")]),
        ("ineligible_seen",[snap("A","M1"),snap("A","M2",False),snap("A","M2"),snap("A","M3")],[notice(3,"A","M3")],[notice(3,"B","M3")]),
    ]
    # All 2^8 combinations of omitted/unavailable interposed snapshots
    # after observation. These steps must not erase the last reading.
    for states in itertools.product(("omitted","unavailable"),repeat=8):
        trace=[snap("A","M1"),snap("A","M2")]+[missing("A",s) for s in states]+[snap("A","M2"),snap("A","M3")]
        fixtures.append(("generated",trace,[notice(1,"A","M2"),notice(11,"A","M3")],None))
    with TemporaryDirectory() as tmp:
        p=Path(tmp);a=p/"trace.json";b=p/"observed.json"
        results=[]
        generated=0
        # Each generated layout is checked in-process; named controls
        # use the actual CLI in subprocesses.
        sys.path.insert(0,str(ROOT))
        from observation_notice_receipt import review
        for label,trace,correct,broken in fixtures:
            raw=encode({"steps":trace});pin=hashlib.sha256(raw).hexdigest()
            if label=="generated":
                assert review(raw,encode({"notices":correct}),pin)["matched"]
                generated+=1;continue
            a.write_bytes(raw)
            cmd=[sys.executable,"-S","-B",str(ROOT/"observation_notice_receipt.py"),str(a),str(b),"--require-trace-sha256",pin]
            def run(seq,code):
                b.write_bytes(encode({"notices":seq}))
                q=subprocess.run(cmd,capture_output=True,timeout=15)
                assert q.returncode==code,(label,q.stderr,q.stdout)
            run(correct,0)
            if broken is not None:run(broken,1)
            results.append({"case":label,"exact_exit":0,"stale_notice_exit":1 if broken is not None else None})
        assert subprocess.run(cmd[:-1]+["0"*64],capture_output=True,timeout=15).returncode==2
        return {"cases":results,"generated_layouts":generated,"wrong_pin_exit":2,"network_requests":0}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--json",action="store_true");a=p.parse_args()
    r=trial()
    if a.json:print(json.dumps(r,sort_keys=True))
    else:print(f'{len(r["cases"])} named and {r["generated_layouts"]} generated snapshot traces qualified; stale first reading, duplicate and wrong room notice refused.')
