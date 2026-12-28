"""Actual SDK helper and independent adapter with matched fake request instrumentation."""
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch
import google.genai
from google.genai import _transformers as t
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from poll_deadline_receipt import review
from polling_deadline import poll_until
SEC=10**9

class Guard(Exception):pass
class Recorder:
    def __init__(self,done,seconds):
        self.time=0;self.done=done;self.seconds=seconds;self.rows=[]
    def clock(self):return self.time
    def sleep(self,ns):self.time+=ns
    def old_sleep(self,seconds):self.sleep(round(seconds*SEC))
    def fetch(self,remaining):
        if len(self.rows)>=70:raise Guard
        start=self.time;self.time+=self.seconds*SEC
        state="done" if len(self.rows)+1==self.done else "pending"
        self.rows.append({"start_ns":start,"end_ns":self.time,"state":state,"remaining_ns":remaining})
        return state,"ok"
    def request(self,**kwargs):
        state,p=self.fetch(None)
        return {"done":True,"response":p} if state=="done" else {"done":False}

def evaluate(f,status,require):
    contract=json.dumps({"operation_id":"demo","timeout_ns":900*SEC,"max_attempts":10000,"require_remaining_budget":require}).encode()
    obs=json.dumps({"operation_id":"demo","complete":True,"attempts":f.rows,"terminal":{"status":status,"at_ns":f.time}}).encode()
    r=review(contract,obs,hashlib.sha256(contract).hexdigest())
    return {"accepted":r["matched"],"attempts":r["attempts"],"late_requests":len(r["late_request_indexes"]),
            "violations":r["violations"],"status":status}

def trial():
    results=[]
    for name,done,seconds in (("never_done",None,0),("done_first",1,0),("done_late",55,0),("slow_requests",None,7)):
        old=Recorder(done,seconds)
        try:
            with patch.object(t.time,"sleep",old.old_sleep):
                assert t.t_resolve_operation(old,{"name":"projects/demo/operations/demo","done":False})=="ok"
            status="done"
        except Guard:status="external_guard"
        except RuntimeError:status="timeout"
        oldresult=evaluate(old,status,False)
        new=Recorder(done,seconds)
        result=poll_until(new.fetch,timeout_ns=900*SEC,clock=new.clock,sleep=new.sleep)
        newresult=evaluate(new,result["status"],True)
        assert result["trace"]==new.rows and newresult["accepted"]
        assert oldresult["accepted"]==(name=="done_first")
        results.append({"case":name,"sdk":oldresult,"adapter":newresult})
    return {"sdk_version":google.genai.__version__,"scope":"internal helper; caller-admitted fake transport observations","cases":results,"network_requests":0}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
