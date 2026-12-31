"""Carry approved UTF-8 JSON bytes in one readable fenced Markdown block."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

MAX=2*1024*1024
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out
def reject(_):raise ValueError("nonfinite number")

def validate(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX or b"\r" in raw:
        raise ValueError("bounded UTF-8 LF JSON required")
    json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_float=Decimal,parse_constant=reject)

def encode(raw):
    validate(raw)
    fence=b"`"*max(3,1+max((len(x) for x in re.findall(rb"`+",raw)),default=0))
    if len(fence)>4096:raise ValueError("fence bound")
    return (f"JSON bytes: {len(raw)}\nSHA-256: {hashlib.sha256(raw).hexdigest()}\n\n".encode()
            +fence+b"json\n"+raw+b"\n"+fence+b"\n")

def decode(wire,approved_sha256):
    if not isinstance(wire,bytes) or len(wire)>MAX+10000:raise ValueError("envelope bound")
    m=re.match(rb"JSON bytes: ([1-9][0-9]{0,7})\nSHA-256: ([0-9a-f]{64})\n\n(`{3,4096})json\n",wire)
    if not m:raise ValueError("envelope header")
    n=int(m[1]);start=m.end();end=start+n
    if n>MAX or wire[end:]!=b"\n"+m[3]+b"\n":raise ValueError("envelope extent")
    raw=wire[start:end];digest=hashlib.sha256(raw).hexdigest()
    if digest!=approved_sha256 or digest!=m[2].decode():raise ValueError("source digest")
    if encode(raw)!=wire:raise ValueError("noncanonical envelope")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path)
    p.add_argument("--require-source-sha256",required=True);p.add_argument("--decode",action="store_true");a=p.parse_args()
    try:
        with a.source.open("rb") as f:raw=f.read(MAX+10001)
        if a.decode:result=decode(raw,a.require_source_sha256)
        else:
            if hashlib.sha256(raw).hexdigest()!=a.require_source_sha256:raise ValueError("source pin")
            result=encode(raw)
    except (OSError,ValueError,TypeError,RecursionError,ArithmeticError):p.exit(2,"JSON envelope unavailable\n")
    sys.stdout.buffer.write(result);return 0
if __name__=="__main__":raise SystemExit(main())
