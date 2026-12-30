"""Run no-SDK CLI controls for exact ordered token/score observations."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]

def test_direct_projection():
    from itertools import product
    from logprob_sequence_receipt import assess,decode,qualify
    alternatives=[
        {"token":"同","bytes":[229,144,140],"logprob":-1},
        {"token":"同","bytes":[229,144,140],"logprob":-1.0},
        {"token":"同","bytes":None,"logprob":-1},
        {"token":"同","bytes":[],"logprob":-1},
        {"token":"🙂","bytes":[240,159,153,130],"logprob":-0.25},
        {"token":"🙂","bytes":[240,159,153,130],"logprob":-0.0},
    ]
    def encode(seq):
        return json.dumps({"choices":[{"index":0,"content":list(seq),"refusal":[]}]},
                          ensure_ascii=False,separators=(",",":")).encode()
    rosters=[seq for n in range(3) for seq in product(alternatives,repeat=n)]
    for x,y in product(rosters,repeat=2):
        a,b=encode(x),encode(y);pin=hashlib.sha256(a).hexdigest()
        expected=qualify(decode(a))==qualify(decode(b))
        assert assess(a,b,pin)["matches"]==expected
    # Ensure validation reaches a malformed late record after an earlier
    # mismatch, rather than returning a partial comparison.
    a=encode([alternatives[0]]*1000)
    for invalid in (dict(alternatives[0],bytes=[256]),dict(alternatives[0],logprob=True)):
        b=encode([alternatives[-1]]+[alternatives[0]]*998+[invalid])
        try:assess(a,b,hashlib.sha256(a).hexdigest())
        except ValueError:pass
        else:raise AssertionError("late malformed token was accepted")
    print("1849 exact projection comparisons and late invalid controls")

def main():
    test_direct_projection()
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
