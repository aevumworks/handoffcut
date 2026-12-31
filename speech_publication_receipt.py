"""Check a completed WAV delivery or exact preservation of the previous file."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import wave
MAX=32*1024*1024
def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(v):return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def review(plan,delivered):
    fields={"status","previous_sha256","pcm_sha256","frames"}
    if not isinstance(plan,dict) or set(plan)!=fields or not digest(plan["previous_sha256"]):
        raise ValueError("publication plan")
    if not isinstance(delivered,bytes) or len(delivered)>MAX:raise ValueError("artifact bound")
    status=plan["status"]
    if status not in ("completed","cancelled","failed","incomplete","eof","error"):raise ValueError("terminal status")
    if status!="completed":
        if plan["pcm_sha256"] is not None or plan["frames"] is not None:raise ValueError("failure has no approved new PCM")
        return {"match":sha(delivered)==plan["previous_sha256"],"mode":"preserve_previous"}
    if not digest(plan["pcm_sha256"]) or type(plan["frames"]) is not int or not 1<=plan["frames"]<=MAX//2:
        raise ValueError("completed PCM contract")
    try:
        with wave.open(BytesIO(delivered),"rb") as w:
            if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,24000,"NONE"):
                return {"match":False,"mode":"completed_pcm","format_match":False}
            n=w.getnframes()
            payload=w.readframes(n)
    except (wave.Error,EOFError):return {"match":False,"mode":"completed_pcm","format_match":False}
    return {"match":n==plan["frames"] and len(payload)==2*n and sha(payload)==plan["pcm_sha256"],
            "mode":"completed_pcm","format_match":True,"frames":n}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(4097)
        if len(raw)>4096 or sha(raw)!=a.require_plan_sha256:raise ValueError("plan pin")
        with a.delivered.open("rb") as f:artifact=f.read(MAX+1)
        result=review(json.loads(raw),artifact)
    except (OSError,ValueError,TypeError):p.exit(2,"speech publication evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["match"])
if __name__=="__main__":raise SystemExit(main())
