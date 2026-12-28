"""Capture a compact exact selected-logprob receipt from independently pinned observations."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from logprob_sequence_receipt import read, decode, qualify

HEX=re.compile(r"[a-f0-9]{64}\Z")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(raw,pin):
    if not HEX.fullmatch(pin) or sha(raw)!=pin:
        raise ValueError("independent pin mismatch")


def encode(doc):
    return json.dumps(doc,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode("ascii")


def score_key(score):
    # Canonical exact numeric value without Decimal context rounding.
    sign,digits,exp=score.as_tuple()
    if not any(digits):return [0,"0",0]
    end=len(digits)
    while digits[end-1]==0:end-=1
    return [sign,"".join(map(str,digits[:end])),exp+len(digits)-end]


def sequences(doc):
    records=qualify(doc)
    out=[]
    for i,channels in sorted(records.items()):
        row={"index":i}
        for kind in ("content","refusal"):
            seq=channels[kind]
            # Canonical JSON list keeps token boundaries and order.
            digest=hashlib.sha256()
            for token,raw,score in seq:
                item=encode([token,raw,score_key(score)])
                digest.update(len(item).to_bytes(8,"big"))
                digest.update(item)
            row[kind]={"count":len(seq),"sha256":digest.hexdigest()}
        out.append(row)
    return out


def capture(raw,pin):
    pinned(raw,pin)
    return {"format":"handoffcut-selected-logprob-contract-v1",
            "source_sha256":pin,"choices":sequences(decode(raw))}


def contract_qualify(doc):
    if not isinstance(doc,dict) or set(doc)!={"format","source_sha256","choices"} or doc["format"]!="handoffcut-selected-logprob-contract-v1":
        raise ValueError("unsupported contract")
    if not isinstance(doc["source_sha256"],str) or not HEX.fullmatch(doc["source_sha256"]):
        raise ValueError("source pin unavailable")
    choices=doc["choices"]
    if not isinstance(choices,list) or not 1<=len(choices)<=64:
        raise ValueError("choice roster")
    count=0
    for i,row in enumerate(choices):
        if not isinstance(row,dict) or set(row)!={"index","content","refusal"} or type(row["index"])!=int or row["index"]!=i:
            raise ValueError("choice order")
        for kind in ("content","refusal"):
            v=row[kind]
            if not isinstance(v,dict) or set(v)!={"count","sha256"} or type(v["count"])!=int or v["count"]<0 or not isinstance(v["sha256"],str) or not HEX.fullmatch(v["sha256"]):
                raise ValueError("sequence declaration")
            count+=v["count"]
            if count>20000:raise ValueError("record budget")
    return choices


def review(contract,received,pin):
    pinned(contract,pin)
    a=contract_qualify(decode(contract))
    b=sequences(decode(received))
    evidence=[]
    for i in range(max(len(a),len(b))):
        for kind in ("content","refusal"):
            x=a[i][kind] if i<len(a) else None
            y=b[i][kind] if i<len(b) else None
            evidence.append({"index":i,"channel":kind,"matches":x==y,
                             "approved_count":x["count"] if x else None,"observed_count":y["count"] if y else None})
    return {"matches":all(row["matches"] for row in evidence),"contract_sha256":pin,
            "received_sha256":sha(received),"channels":evidence,
            "scope":"selected token/bytes/score sequence digests; not authentication, stream completeness or top alternatives"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="operation",required=True)
    c=sub.add_parser("capture");c.add_argument("approved",type=Path);c.add_argument("--require-source-sha256",required=True);c.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify");v.add_argument("contract",type=Path);v.add_argument("observed",type=Path);v.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        if a.operation=="capture":
            contract=encode(capture(read(a.approved),a.require_source_sha256))+b"\n"
            with a.out.open("xb") as stream:stream.write(contract)
            result={"contract_sha256":sha(contract),"contract_bytes":len(contract),"output_created":True}
            status=0
        else:
            result=review(read(a.contract),read(a.observed),a.require_contract_sha256)
            status=int(not result["matches"])
    except (ValueError,OSError,ArithmeticError,RecursionError,TypeError):
        p.exit(2,"token sequence contract unavailable\n")
    print(json.dumps(result,sort_keys=True));return status


if __name__=="__main__":raise SystemExit(main())
