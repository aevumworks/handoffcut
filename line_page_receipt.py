"""Check a captured line-range result against an independently pinned UTF-8 source."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=4*1024*1024
MAX_LINES=100000

def sha(b):return hashlib.sha256(b).hexdigest()

def load_json(b):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate member")
            d[k]=v
        return d
    return json.loads(b.decode("utf8"),object_pairs_hook=unique)

def integer(v):
    return type(v) is int and 1<=v<=MAX_LINES

def read(p):
    with Path(p).open("rb") as f:b=f.read(MAX_BYTES+1)
    if len(b)>MAX_BYTES:raise ValueError("bounded input")
    return b

def review(source,observation,pin,start=None,end=None,page_limit=2000):
    if len(source)>MAX_BYTES or len(observation)>MAX_BYTES or not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or sha(source)!=pin:
        raise ValueError("source pin/budget")
    text=source.decode("utf8")
    # Scope is plain UTF-8 LF or CRLF; not BOM or other newline conventions.
    if text.startswith("\ufeff") or "\r" in text.replace("\r\n",""):
        raise ValueError("unsupported text convention")
    lines=text.replace("\r\n","\n").split("\n")
    total=len(lines)
    if total>MAX_LINES or not integer(page_limit) or start is not None and not integer(start) or end is not None and not integer(end):
        raise ValueError("explicit line range/budget")
    o=load_json(observation)
    if not isinstance(o,dict) or set(o)!={"content","originalLineCount","linesShown","isTruncated","suggested_next"}:
        raise ValueError("capture shape")
    if not isinstance(o["content"],str) or type(o["originalLineCount"]) is not int or type(o["isTruncated"]) is not bool:
        raise ValueError("capture value")
    if not isinstance(o["linesShown"],list) or len(o["linesShown"])!=2 or any(type(v) is not int for v in o["linesShown"]):
        raise ValueError("capture range")
    if o["suggested_next"] is not None and type(o["suggested_next"]) is not int:
        raise ValueError("capture continuation")
    first=start or 1
    last=min(end if end is not None else first+page_limit-1,total)
    valid=1<=first<=last<=total
    observed_range=o["linesShown"]
    range_valid=1<=observed_range[0]<=observed_range[1]<=total
    range_matches=valid and range_valid and observed_range==[first,last] and o["originalLineCount"]==total
    expected="\n".join(lines[first-1:last]) if valid else None
    exact=range_matches and o["content"]==expected
    # Empty text in a declared empty line can be exact; zero bytes alone is
    # not evidence of no logical line progress.
    next_line=last+1 if exact and last<total else None
    continuation_matches=o["suggested_next"]==next_line
    state=("request_out_of_range" if not valid else "range_mismatch" if not range_matches
           else "content_differs" if not exact else "more_lines" if next_line is not None else "end_of_source")
    return {"matched":bool(exact and continuation_matches),"source_sha256":pin,
            "observation_sha256":sha(observation),"source_lines":total,"expected_range":[first,last] if valid else None,
            "reported_range":observed_range,"reported_range_valid":range_valid,"range_matches":bool(range_matches),
            "selected_text_exact":bool(exact),"declared_truncated":o["isTruncated"],"observed_next":o["suggested_next"],
            "expected_next":next_line,"continuation_matches":continuation_matches,"state":state,
            "scope":"selected UTF-8 LF/CRLF line interval only; not full file coverage, byte-level wire or tool authorization"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("observation");p.add_argument("--require-source-sha256",required=True);p.add_argument("--start-line",type=int);p.add_argument("--end-line",type=int);p.add_argument("--page-limit",type=int,default=2000);a=p.parse_args()
    try:r=review(read(a.source),read(a.observation),a.require_source_sha256,a.start_line,a.end_line,a.page_limit)
    except (ValueError,TypeError,OSError,RecursionError,UnicodeError):p.exit(2,"line-range evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
