"""No-install trial against retained native Gemini scheduler traces."""
import json,hashlib,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CAPTURE=HERE/"gemini-cancel-quiescence-pair-observed.json"
CAPTURE_PIN="33ac4d0ae4f7f8955b6af5d38c91b624ee0926032e159d357da5f6fe779e906a"
PLAN={"contract":"single-target-one-marker-sibling-v1","target":["agent-A","same-local-call-id"],"sibling":["agent-B","same-local-call-id"]}
def encode(obj):return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
def trial():
    raw=CAPTURE.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CAPTURE_PIN:raise ValueError("retained trace changed")
    captures=json.loads(raw)
    plan=encode(PLAN);pin=hashlib.sha256(plan).hexdigest()
    results=[]
    with tempfile.TemporaryDirectory() as d:
        approved=Path(d)/"approved.json";approved.write_bytes(plan)
        observed=Path(d)/"observed.json"
        for row in captures["cases"]:
            data=encode({"plan_sha256":pin,"workers":row["workers"]})
            observed.write_bytes(data)
            cmd=[sys.executable,"-S","-B",str(ROOT/"tool_quiescence_receipt.py"),str(approved),str(observed),"--require-plan-sha256",pin]
            result=subprocess.run(cmd,capture_output=True)
            expected=0 if row["mode"]=="scoped_abort" else 1
            if result.returncode!=expected:raise ValueError(result.stderr)
            report=json.loads(result.stdout)
            if report["qualified"]!=(expected==0):raise ValueError("decision")
            stale=subprocess.run(cmd[:-1]+["0"*64],capture_output=True)
            if stale.returncode!=2:raise ValueError("stale pin accepted")
            if approved.read_bytes()!=plan or observed.read_bytes()!=data:raise ValueError("input changed")
            results.append({"mode":row["mode"],"exit":result.returncode,
                 "target_quiet":report["target"]["qualified"],"sibling_continued":report["sibling_completed_without_cancel"]})
    return {"capture_sha256":CAPTURE_PIN,"plan_sha256":pin,"results":results,"stale_pin_refusals":len(results)}
if __name__=="__main__":print(json.dumps(trial(),sort_keys=True,indent=2))
