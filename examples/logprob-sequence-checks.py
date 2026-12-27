"""Run no-SDK CLI controls for exact ordered token/score observations."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]

def main():
    item={"token":"同","bytes":[229,144,140],"logprob":-0.5}
    source={"choices":[{"index":i,"content":[item,item] if i==0 else [item],"refusal":[]} for i in range(2)]}
    source["choices"][1]["refusal"]=[{"token":"no","bytes":[110,111],"logprob":-0.25}]
    raw=json.dumps(source,ensure_ascii=False).encode()
    with TemporaryDirectory() as tmp:
        p=Path(tmp);a=p/"raw.json";b=p/"observed.json";a.write_bytes(raw)
        pin=hashlib.sha256(raw).hexdigest()
        cmd=[sys.executable,"-S","-B",str(ROOT/"logprob_sequence_receipt.py"),str(a),str(b),"--require-approved-sha256",pin]
        cases=[]
        for label in ("good","dedup","duplicate","score","bytes","channel","missing_choice"):
            obs=copy.deepcopy(source)
            if label=="dedup":obs["choices"][0]["content"].pop()
            if label=="duplicate":obs["choices"][1]["content"].append(item)
            if label=="score":obs["choices"][0]["content"][0]["logprob"]=-0.75
            if label=="bytes":obs["choices"][0]["content"][0]["bytes"]=None
            if label=="channel":obs["choices"][1]["content"]+=obs["choices"][1]["refusal"];obs["choices"][1]["refusal"]=[]
            if label=="missing_choice":obs["choices"].pop()
            b.write_bytes(json.dumps(obs).encode())
            q=subprocess.run(cmd,capture_output=True,timeout=15)
            assert q.returncode==int(label!="good"),(label,q.stderr,q.stdout)
            r=json.loads(q.stdout)
            assert r["matches"]==(label=="good")
            cases.append(label)
        for bad in (b'{"choices":[],"choices":[]}',b'{"choices":[{"index":0,"content":[{"token":"x","bytes":[],"logprob":NaN}],"refusal":[]}]}'):
            b.write_bytes(bad)
            assert subprocess.run(cmd,capture_output=True,timeout=15).returncode==2
        b.write_bytes(raw)
        assert subprocess.run(cmd[:-1]+["0"*64],capture_output=True,timeout=15).returncode==2
        print("Seven valid-shape controls, two malformed controls, one wrong pin; genuine repetitions preserved.")
if __name__=="__main__":main()
