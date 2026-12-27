"""Run actual receipt CLI on independent fictional lifecycle observations."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
expected=[{"type":"response.created","class":"ResponseCreatedEvent","sequence":0,
           "response_class":"Response","response_id":"fixture","status":"in_progress"},
          {"type":"response.completed","class":"ResponseCompletedEvent","sequence":4,
           "response_class":"Response","response_id":"fixture","status":"completed"}]
with TemporaryDirectory() as tmp:
    root=Path(tmp);a=root/"approved";b=root/"observed"
    a.write_bytes(b'{"response_id":"fixture"}')
    pin=hashlib.sha256(a.read_bytes()).hexdigest()
    cases=[("valid",expected,0),("missing",expected[1:],1),("duplicate",expected+[expected[1]],1)]
    for field,value in (("class","ResponseAudioDeltaEvent"),("response_class","dict"),("response_id","other"),
                        ("status","in_progress"),("sequence",0),("type","response.failed")):
        wrong=copy.deepcopy(expected);wrong[1][field]=value
        cases.append((field,wrong,1))
    for label,obs,code in cases:
        b.write_text(json.dumps(obs),encoding="utf8")
        args=[sys.executable,"-S","-B",str(ROOT/"responses_lifecycle_receipt.py"),
              str(a),str(b),"--require-approved-sha256",pin]
        p=subprocess.run(args,capture_output=True,timeout=15)
        if p.returncode!=code:raise RuntimeError(f"{label}: {p.stderr!r}")
        report=json.loads(p.stdout)
        if report["matches"]!=(code==0) or report["settlement_proven"]:raise RuntimeError(label)
    args[-1]="0"*64
    if subprocess.run(args,capture_output=True,timeout=15).returncode!=2:
        raise RuntimeError("wrong approval pin accepted")
print("10 lifecycle CLI outcomes verified")
