"""Exercise declared monotonic snapshot revisions with no network or SDK."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from observation_notice_receipt import review

def row(rev,item,scope="A",eligible=True):
    return {"scope":scope,"state":"present","revision":rev,"latest":item,"eligible":eligible and item is not None}
def event(step,item,scope="A"):
    return {"step":step,"scope":scope,"id":item}
def encode(steps):
    return json.dumps({"revision_policy":"per-scope-monotonic","steps":steps},sort_keys=True).encode()
def obs(events):
    return json.dumps({"notices":events},sort_keys=True).encode()
def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def trial():
    omitted={"scope":"A","state":"omitted"}
    cases=[
        ("late older response",[row(1,"old"),row(3,"new"),row(2,"middle"),row(3,"new")],[event(1,"new")],[event(1,"new"),event(2,"middle"),event(3,"new")]),
        ("stale empty",[row(1,"old"),row(3,"new"),row(2,None),row(3,"new")],[event(1,"new")],[event(1,"new"),event(3,"new")]),
        ("unknown plus older",[row(1,"old"),row(3,"new"),omitted,row(2,"middle"),row(4,"next")],[event(1,"new"),event(4,"next")],[event(1,"new"),event(3,"middle"),event(4,"next")]),
        ("independent scope",[row(9,"old"),row(1,"base","B"),row(8,"stale"),row(2,"new","B")],[event(3,"new","B")],[]),
        ("return scope",[row(9,"old"),row(1,"base","B"),row(9,"old"),row(10,"new")],[event(3,"new")],[]),
        ("higher revision same item",[row(1,"old"),row(2,"old"),row(3,"new")],[event(2,"new")],[event(1,"old"),event(2,"new")]),
    ]
    malformed=[
        [row(1,"a"),row(1,"b")],
        [row(1,"a"),row(1,"a",eligible=False)],
        [row(True,"a")],
        [row(-1,"a")],
        [row(2**53,"a")],
        [{**omitted,"revision":1}],
        [{k:v for k,v in row(1,"a").items() if k!="revision"}],
    ]
    permutations=0
    # Independent oracle: a notification is a strict record high after
    # the first observation of distinct unit-version items.
    for order in itertools.permutations(range(1,7)):
        expected=[event(i,str(v)) for i,v in enumerate(order) if i and v>max(order[:i])]
        raw=encode([row(v,str(v)) for v in order])
        assert review(raw,obs(expected),digest(raw))["matched"],order
        permutations+=1
    with TemporaryDirectory() as tmp:
        a,b=Path(tmp)/"trace.json",Path(tmp)/"observed.json"
        def run(raw,events,code):
            a.write_bytes(raw);b.write_bytes(obs(events))
            p=subprocess.run([sys.executable,"-S","-B",str(ROOT/"observation_notice_receipt.py"),str(a),str(b),"--require-trace-sha256",digest(raw)],capture_output=True,timeout=15)
            assert p.returncode==code,(p.returncode,p.stdout,p.stderr)
        for label,steps,ok,bad in cases:
            run(encode(steps),ok,0);run(encode(steps),bad,1)
        for steps in malformed:run(encode(steps),[],2)
    return {"named_cases":len(cases),"wrong_notice_lists":len(cases),"malformed_revision_cases":len(malformed),"distinct_arrival_permutations":permutations,"network_requests":0}
if __name__=="__main__":
    print(json.dumps(trial(),sort_keys=True))
