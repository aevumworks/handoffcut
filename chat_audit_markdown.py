"""Generate deterministic per-turn JSON evidence blocks from pinned chat export.

Read-only CLI: emits bytes to stdout, never executes conversation text.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MAX_SOURCE=8*1024*1024
MAX_RENDER=64*1024*1024
MAX_TURNS=10000
WS=re.compile(r"[ \t\r\n]*")

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON field")
        result[k]=v
    return result

def bad_constant(_):raise ValueError("nonfinite JSON")

# Preserve exact numeric lexemes during validation; no floating-point decode
# or reserialization is necessary to render the original source slices.
DECODER=json.JSONDecoder(object_pairs_hook=unique,parse_int=lambda x:("int",x),
                        parse_float=lambda x:("float",x),parse_constant=bad_constant)

def turn_slices(raw,pin):
    if not isinstance(raw,bytes) or len(raw)>MAX_SOURCE or not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("source pin or size mismatch")
    text=raw.decode("utf-8-sig")
    def skip(i):return WS.match(text,i).end()
    i=skip(0)
    if i>=len(text) or text[i]!="[":raise ValueError("expected JSON history array")
    i=skip(i+1);rows=[]
    if i<len(text) and text[i]=="]":i+=1
    else:
        while True:
            start=i;value,i=DECODER.raw_decode(text,i)
            if type(value) is not dict or len(rows)>=MAX_TURNS:raise ValueError("expected bounded turn objects")
            rows.append(text[start:i]);i=skip(i)
            if i>=len(text):raise ValueError("unfinished array")
            if text[i]=="]":i+=1;break
            if text[i]!=",":raise ValueError("invalid array delimiter")
            i=skip(i+1)
    if skip(i)!=len(text):raise ValueError("unexpected trailing input")
    return rows

def render(raw,pin):
    rows=turn_slices(raw,pin)
    chunks=["# Chat history audit\n\nSource SHA-256: `"+pin+"`\n"]
    for j,record in enumerate(rows,1):
        # Backticks only occur inside JSON strings. Escape them lexically so
        # data cannot close or open a Markdown code fence. Original numbers,
        # escapes, whitespace and key order otherwise remain untouched.
        escaped=record.replace("`","\\u0060")
        if DECODER.decode(escaped)!=DECODER.decode(record):raise ValueError("record changed")
        chunks.append(f"\n## Turn {j}\n\n```json\n{escaped}\n```\n")
    out="".join(chunks).encode("utf-8")
    if len(out)>MAX_RENDER:raise ValueError("render byte budget")
    return out

def verify(source,pin,delivered):
    expected=render(source,pin)
    if not isinstance(delivered,bytes) or len(delivered)>MAX_RENDER:raise ValueError("delivered byte budget")
    return {"matched":expected==delivered,"expected_turns":len(turn_slices(source,pin)),
            "source_sha256":pin,"expected_markdown_sha256":hashlib.sha256(expected).hexdigest(),
            "delivered_markdown_sha256":hashlib.sha256(delivered).hexdigest()}

def read(path,limit):
    with Path(path).open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file byte budget")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=["render","verify"])
    p.add_argument("source");p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--delivered");a=p.parse_args()
    if (a.mode=="verify")!=(a.delivered is not None):p.error("verify requires --delivered only")
    try:
        raw=read(a.source,MAX_SOURCE)
        if a.mode=="render":
            sys.stdout.buffer.write(render(raw,a.require_source_sha256));return 0
        r=verify(raw,a.require_source_sha256,read(a.delivered,MAX_RENDER))
    except (OSError,ValueError,TypeError,RecursionError,UnicodeError):p.exit(2,"unavailable or invalid pinned chat export\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
