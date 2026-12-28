"""Offline exhaustive split/ownership controls; no API or recordings."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from importlib.util import spec_from_file_location,module_from_spec

root=Path(__file__).resolve().parent
def load(name,path):
    spec=spec_from_file_location(name,root/path);m=module_from_spec(spec);spec.loader.exec_module(m);return m
a=load("audio_assemble","audio-choice-assemble.py")
r=load("audio_receipt","audio-choice-receipt.py")

data=["AQIDBAUGBwgJ","CQgHBgUEAwIB"]
def event(i,audio=None,finish=None,identity="fixture"):
    delta={} if audio is None else {"audio":audio}
    return {"id":identity,"object":"chat.completion.chunk","choices":[{"index":i,"delta":delta,"finish_reason":finish}]}
def history(cut,n,late,order):
    events=[]
    for i in order:events.append(event(i,{"id":f"fictional-{i}","transcript":f"part{i}:","data":data[i][:cut]}))
    for i in reversed(order):events.append(event(i,{"transcript":"done","data":data[i][cut:]}))
    for i in order:
        expiry={"expires_at":1700000100+i}
        if late:events.extend([event(i,finish="stop"),event(i,expiry)])
        else:events.append(event(i,expiry,"stop"))
    return events+[{"done":True}]
def raw(events):return ("\n".join(json.dumps(x,separators=(",",":")) for x in events)+"\n").encode()
def get(events,choices):
    b=raw(events);return a.assemble(b,hashlib.sha256(b).hexdigest(),choices)
def contract(n):
    import base64
    return [dict(index=i,audio_id=f"fictional-{i}",continuation_id=f"fictional-{i}",finish_reason="stop",expires_at=1700000100+i,
                 transcript_sha256=hashlib.sha256(f"part{i}:done".encode()).hexdigest(),audio_sha256=hashlib.sha256(base64.b64decode(data[i])).hexdigest(),audio_bytes=9) for i in range(n)]
count=0
for n in (1,2):
    for cut,late,order in itertools.product(range(1,12),(False,True),itertools.permutations(range(n))):
        assert r.compare(contract(n),get(history(cut,n,late,order),list(range(n))))["accepted"]
        count+=1
# Fail closed; these mutate only fabricated captures.
good=history(5,2,True,(0,1))
bad=[good[:-1],good[:-2]+[{"done":True}],good+[event(0,{"expires_at":1700000100})],
     good[:2]+[event(0,{"id":"other"})]+good[2:],
     good[:2]+[event(0,{"data":"AAAA"},identity="other")]+good[2:],
     good[:-1]+[event(0,{"data":"AA=="})]+good[-1:],
     good[:-1]+[event(0,finish="stop")]+good[-1:],
     good[:-1]+[event(0,{"expires_at":4})]+good[-1:],
     good[:2]+[event(2,{"id":"unexpected"})]+good[2:],
     good[:-1]+[{"done":1}],
     [good[0],event(1,{"id":"fictional-0","data":data[1][:5],"transcript":"part1:"})]+good[2:],
     [event(0,{"id":"fictional-0","data":"!","transcript":"part0:"})]+good[1:]]
for case in bad:
    try:get(case,[0,1])
    except ValueError:pass
    else:raise AssertionError("invalid history accepted")
with TemporaryDirectory() as d:
    p=Path(d)/"capture.ndjson";p.write_bytes(raw(good));pin=hashlib.sha256(p.read_bytes()).hexdigest()
    cmd=[sys.executable,"-S","-B",str(root/"audio-choice-assemble.py"),str(p),"--choice","0","--choice","1","--require-source-sha256"]
    run=subprocess.run(cmd+[pin],capture_output=True,check=True)
    assert r.compare(contract(2),json.loads(run.stdout))["accepted"]
    assert subprocess.run(cmd+["0"*64],capture_output=True).returncode==2
print(f"{count} exact synthetic histories, {len(bad)} failure controls and 2 CLI controls passed")
