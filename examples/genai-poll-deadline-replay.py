"""Bounded no-network replay of the SDK's internal long-running operation helper."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import google.genai
from google.genai import _transformers as t

class BoundReached(Exception):pass
class Fake:
    def __init__(self,done_at,request_seconds=0):
        self.done_at=done_at;self.request_seconds=request_seconds;self.time=0.;self.calls=[];self.sleeps=[]
    def request(self,**kwargs):
        if len(self.calls)>=70:raise BoundReached
        self.calls.append(self.time)
        self.time+=self.request_seconds
        return {"done":True,"response":"finished"} if len(self.calls)==self.done_at else {"done":False}
    def sleep(self,seconds):
        self.sleeps.append(seconds);self.time+=seconds

def trial():
    cases=[]
    for name,done,delay in (("never_done",None,0),("done_first",1,0),("done_late",55,0),("slow_requests",None,7)):
        f=Fake(done,delay)
        try:
            with patch.object(t.time,"sleep",f.sleep):response=t.t_resolve_operation(f,{"name":"projects/demo/operations/demo","done":False})
            status="done" if response=="finished" else "unexpected"
        except BoundReached:status="external_guard"
        except RuntimeError:status="sdk_timeout"
        cases.append({"case":name,"status":status,"requests":len(f.calls),"requests_at_or_after_900":sum(i>=900 for i in f.calls),
                      "elapsed_ms":round(f.time*1000),"sleeps":len(f.sleeps)})
    return {"sdk_version":google.genai.__version__,"transformer_sha256":hashlib.sha256(Path(t.__file__).read_bytes()).hexdigest(),
            "cases":cases,"live_api_requests":0,"real_sleep_calls":0,"scope":"internal helper only; no current public call site established"}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
