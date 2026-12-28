"""Offline fictional receiver coverage and causal error trial, no SDK needed."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]
def encode(v):return json.dumps(v,sort_keys=True,separators=(",",":")).encode()
def trial():
    sha=hashlib.sha256(b"abcdef").hexdigest()
    contract={"session":"fixture","size":6,"sha256":sha}
    attempt={"command":"upload, finalize","offset":3,"size":3,"status":200,"upload_status":"final"}
    obs={"session":"fixture","trace_complete":True,"outcome":"success","reported_error":None,
         "attempts":[{"command":"upload","offset":0,"size":3,"status":503,"upload_status":"active"},attempt],
         "receiver":{"session":"fixture","coverage_complete":True,"finalized":True,"ranges":[[0,3],[3,3]],"object_sha256":sha}}
    plan=[
      ("exact_after_error",0,lambda x:None),
      ("same_trace_half_received",1,lambda x:x["receiver"].update(ranges=[[3,3]],object_sha256=None)),
      ("same_size_changed_content",1,lambda x:x["receiver"].update(object_sha256="0"*64)),
      ("digest_unavailable",1,lambda x:x["receiver"].update(object_sha256=None)),
      ("receiver_missing",1,lambda x:x.update(receiver=None)),
      ("coverage_unknown",1,lambda x:x["receiver"].update(coverage_complete=False)),
      ("not_finalized",1,lambda x:x["receiver"].update(finalized=False)),
      ("wrong_session",1,lambda x:x["receiver"].update(session="elsewhere")),
      ("trace_incomplete",1,lambda x:x.update(trace_complete=False)),
      ("post_final",1,lambda x:x["attempts"].append(attempt)),
      ("overlap",2,lambda x:x["receiver"].update(ranges=[[0,4],[3,3]])),
      ("error_masked",1,lambda x:x.update(outcome="error",reported_error=400,attempts=[x["attempts"][0],{"command":"upload","offset":0,"size":3,"status":400,"upload_status":None}])),
    ]
    results={}
    with TemporaryDirectory() as tmp:
        root=Path(tmp);c=root/"contract.json";o=root/"observed.json";c.write_bytes(encode(contract));pin=hashlib.sha256(c.read_bytes()).hexdigest()
        def call(x,expected,p=pin):
            o.write_bytes(encode(x));q=subprocess.run([sys.executable,"-S","-B",str(ROOT/"upload_delivery_receipt.py"),str(c),str(o),"--require-contract-sha256",p],capture_output=True,timeout=10)
            assert q.returncode==expected,(q.returncode,q.stdout,q.stderr)
            return json.loads(q.stdout) if q.stdout else None
        for name,code,alter in plan:
            x=copy.deepcopy(obs);alter(x);r=call(x,code)
            results[name]={"exit":code,"receiver_exact":None if r is None else r["receiver_bytes_exact"],"violations":[] if r is None else r["violations"]}
            if name=="same_trace_half_received":assert r["receiver_missing_bytes"]==3
            if name=="error_masked":assert r["reported_error_differs_from_first"] and r["first_error_status"]==503 and r["reported_error_status"]==400
        call(obs,2,"0"*64)
    return {"checks":len(plan)+1,"cases":results,"wrong_pin_exit":2}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
