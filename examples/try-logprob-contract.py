"""No-SDK 10000-record token handoff trial with a compact approval."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]

def sha(raw):return hashlib.sha256(raw).hexdigest()
def dump(doc):return json.dumps(doc,ensure_ascii=False,separators=(",",":")).encode()

def trial():
    a={"token":"A","bytes":[65],"logprob":-0.8}
    b={"token":"B","bytes":[66],"logprob":-0.5}
    c={"token":"C","bytes":[67],"logprob":-0.2}
    # Repetition is deliberately genuine. An identical extra occurrence
    # is a mismatch only compared to the independent roster.
    doc={"choices":[{"index":i,"content":[x]*n,"refusal":[]} for i,x,n in ((0,a,1),(1,b,1),(2,c,9998))]}
    raw=dump(doc)
    with TemporaryDirectory() as tmp:
        p=Path(tmp);approved=p/"raw.json";contract=p/"contract.json";observed=p/"observed.json"
        approved.write_bytes(raw)
        cmd=[sys.executable,"-S","-B",str(ROOT/"logprob_sequence_contract.py")]
        capture=cmd+["capture",str(approved),"--require-source-sha256",sha(raw),"--out",str(contract)]
        q=subprocess.run(capture,capture_output=True,timeout=20);assert q.returncode==0
        receipt=json.loads(q.stdout);compact=contract.read_bytes();pin=sha(compact)
        assert receipt["contract_sha256"]==pin and len(compact)<len(raw)//20
        check=cmd+["verify",str(contract),str(observed),"--require-contract-sha256",pin]
        direct=[sys.executable,"-S","-B",str(ROOT/"logprob_sequence_receipt.py"),str(approved),str(observed),"--require-approved-sha256",sha(raw)]
        rows=[]
        for label in ("exact","extra_first","dedup_real","same_count_score","same_count_bytes","missing_choice","equivalent_number"):
            variant=copy.deepcopy(doc)
            if label=="extra_first":variant["choices"][1]["content"].append(b)
            if label=="dedup_real":variant["choices"][2]["content"].pop()
            if label=="same_count_score":variant["choices"][0]["content"][0]["logprob"]=-0.7
            if label=="same_count_bytes":variant["choices"][0]["content"][0]["bytes"]=None
            if label=="missing_choice":variant["choices"].pop()
            encoded=dump(variant)
            if label=="equivalent_number":encoded=encoded.replace(b'"logprob":-0.8',b'"logprob":-0.80')
            observed.write_bytes(encoded)
            d=subprocess.run(direct,capture_output=True,timeout=20)
            v=subprocess.run(check,capture_output=True,timeout=20)
            expected=int(label not in ("exact","equivalent_number"))
            assert d.returncode==v.returncode==expected,(label,d.stderr,v.stderr)
            rows.append({"case":label,"direct_exit":d.returncode,"compact_exit":v.returncode})
        assert subprocess.run(capture,capture_output=True,timeout=20).returncode==2
        assert subprocess.run(check[:-1]+["0"*64],capture_output=True,timeout=20).returncode==2
        assert approved.read_bytes()==raw and contract.read_bytes()==compact
        return {"records":10000,"source_bytes":len(raw),"contract_bytes":len(compact),"cases":rows,
                "wrong_pin_exit":2,"existing_destination_exit":2,"originals_preserved":True,"network_requests":0}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--json",action="store_true")
    a=p.parse_args();result=trial()
    if a.json:print(json.dumps(result,sort_keys=True))
    else:
        print(f'{result["records"]} observed tokens: {result["source_bytes"]} source bytes, {result["contract_bytes"]} bytes of exact sequence digests.')
        for row in result["cases"]: print(f'{row["case"]}: direct={row["direct_exit"]}, compact={row["compact_exit"]}')
        print("Wrong pin/overwrite refused. No SDK or network.")
