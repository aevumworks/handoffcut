"""Offline replay of captured transport byte evidence, not server effects."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
def run():
    m=json.loads((ROOT/"manifest.json").read_bytes())
    for name,digest in m["sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError("fixture pin")
    results=[]
    for name,expected in m["cases"].items():
        p=subprocess.run([sys.executable,"-I","-S",str(ROOT/"retry_payload_receipt.py"),
                          str(ROOT/"approved.bin"),str(ROOT/name),"--source-sha256",m["sha256"]["approved.bin"]],capture_output=True)
        actual=json.loads(p.stdout)
        if actual!=expected or p.returncode!=int(not expected["accepted"]):raise ValueError("receipt mismatch")
        results.append(dict(trace=name,**actual))
    return results

if __name__=="__main__":print(json.dumps(run(),indent=2))
