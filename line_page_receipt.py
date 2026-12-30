"""Check a captured line-range result against an independently pinned UTF-8 source."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=4*1024*1024
MAX_LINES=100000
MAX_PAGES=256
MAX_REPORTED_SPANS=16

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

def source_lines(source,pin):
    if len(source)>MAX_BYTES or not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or sha(source)!=pin:
        raise ValueError("source pin/budget")
    text=source.decode("utf8")
    # Scope is plain UTF-8 LF or CRLF; not BOM or other newline conventions.
    if text.startswith("\ufeff") or "\r" in text.replace("\r\n",""):
        raise ValueError("unsupported text convention")
    lines=text.replace("\r\n","\n").split("\n")
    if len(lines)>MAX_LINES:raise ValueError("line count budget")
    lengths=[0]
    for line in lines:lengths.append(lengths[-1]+len(line))
    return lines,lengths


def evaluate(lines,lengths,o,start=None,end=None,page_limit=2000):
    total=len(lines)
    if not integer(page_limit) or start is not None and not integer(start) or end is not None and not integer(end):
        raise ValueError("explicit line range/budget")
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
    # Compare character extent before joining to avoid repeatedly materializing
    # a huge claimed interval with a short capture in a multi-page roster.
    exact=(range_matches and len(o["content"])==lengths[last]-lengths[first-1]+last-first
           and o["content"]=="\n".join(lines[first-1:last]))
    # Empty text in a declared empty line can be exact; zero bytes alone is
    # not evidence of no logical line progress.
    next_line=last+1 if exact and last<total else None
    continuation_matches=o["suggested_next"]==next_line
    state=("request_out_of_range" if not valid else "range_mismatch" if not range_matches
           else "content_differs" if not exact else "more_lines" if next_line is not None else "end_of_source")
    return {"matched":bool(exact and continuation_matches),"source_lines":total,"expected_range":[first,last] if valid else None,
            "reported_range":observed_range,"reported_range_valid":range_valid,"range_matches":bool(range_matches),
            "selected_text_exact":bool(exact),"declared_truncated":o["isTruncated"],"observed_next":o["suggested_next"],
            "expected_next":next_line,"continuation_matches":continuation_matches,"state":state,
            "scope":"selected UTF-8 LF/CRLF line interval only; not full file coverage, byte-level wire or tool authorization"}


def review(source,observation,pin,start=None,end=None,page_limit=2000):
    if len(observation)>MAX_BYTES:raise ValueError("capture byte budget")
    lines,lengths=source_lines(source,pin)
    return dict(evaluate(lines,lengths,load_json(observation),start,end,page_limit),
                source_sha256=pin,observation_sha256=sha(observation))


def review_sequence(source,sequence,pin):
    if len(sequence)>MAX_BYTES:raise ValueError("sequence byte budget")
    lines,lengths=source_lines(source,pin)
    roster=load_json(sequence)
    if (not isinstance(roster,dict) or set(roster)!={"capture_complete","pages"} or type(roster["capture_complete"]) is not bool
            or not isinstance(roster["pages"],list) or len(roster["pages"])>MAX_PAGES):
        raise ValueError("bounded explicit capture roster required")
    total=len(lines);delta={1:0,total+1:0}
    nonexact=continuations=0;next_order=1;ordered=True
    for p in roster["pages"]:
        if not isinstance(p,dict) or set(p)!={"start_line","end_line","page_limit","observation"}:
            raise ValueError("explicit requested page and capture required")
        r=evaluate(lines,lengths,p["observation"],p["start_line"],p["end_line"],p["page_limit"])
        if r["selected_text_exact"]:
            lo,hi=r["expected_range"]
            delta[lo]=delta.get(lo,0)+1;delta[hi+1]=delta.get(hi+1,0)-1
            ordered=ordered and lo==next_order
            next_order=hi+1
        else:
            nonexact+=1;ordered=False
        continuations+=int(not r["continuation_matches"])
    # Only page endpoints change coverage. Sweep constant-multiplicity
    # intervals rather than allocating a counter for every source line.
    # Adjacent intervals with the same missing/duplicate classification
    # must still merge even when the actual multiplicity changes.
    missing=duplicates=0;active=0
    missing_spans=[];duplicate_spans=[];missing_span_count=duplicate_span_count=0
    old_missing=old_duplicate=False
    previous=1
    for end in sorted(delta):
        if end>previous:
            m=active==0;d=active>1
            width=end-previous
            if m:
                missing+=width
                if not old_missing:
                    missing_span_count+=1
                    if len(missing_spans)<MAX_REPORTED_SPANS:missing_spans.append([previous,end-1])
                elif missing_span_count<=MAX_REPORTED_SPANS:missing_spans[-1][1]=end-1
            if d:
                duplicates+=width
                if not old_duplicate:
                    duplicate_span_count+=1
                    if len(duplicate_spans)<MAX_REPORTED_SPANS:duplicate_spans.append([previous,end-1])
                elif duplicate_span_count<=MAX_REPORTED_SPANS:duplicate_spans[-1][1]=end-1
            old_missing,old_duplicate=m,d
        active+=delta[end]
        previous=end
    exact_once=missing==0 and duplicates==0 and nonexact==0
    return {"matched":roster["capture_complete"] and exact_once and continuations==0,
            "source_sha256":pin,"sequence_sha256":sha(sequence),"capture_complete":roster["capture_complete"],
            "source_lines":total,"pages":len(roster["pages"]),"verified_lines":total-missing,"missing_lines":missing,
            "duplicate_lines":duplicates,"nonexact_pages":nonexact,"continuation_mismatches":continuations,
            "supplied_content_complete":missing==0,"supplied_content_exact_once":exact_once,
            "observed_order_contiguous":ordered and next_order==total+1,
            "first_missing_spans":missing_spans,"first_duplicate_spans":duplicate_spans,
            "missing_span_count":missing_span_count,"duplicate_span_count":duplicate_span_count,
            "locations_truncated":missing_span_count>MAX_REPORTED_SPANS or duplicate_span_count>MAX_REPORTED_SPANS,
            "scope":"supplied selected line pages and explicit capture coverage; not proof of omitted captures, wire bytes or reread authorization"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("observation");p.add_argument("--require-source-sha256",required=True);p.add_argument("--start-line",type=int);p.add_argument("--end-line",type=int);p.add_argument("--page-limit",type=int,default=None);p.add_argument("--sequence",action="store_true",help="review explicit multi-page request/capture roster");a=p.parse_args()
    try:
        if a.sequence:
            if a.start_line is not None or a.end_line is not None or a.page_limit is not None:raise ValueError("sequence provides its own ranges and page limits")
            r=review_sequence(read(a.source),read(a.observation),a.require_source_sha256)
        else:r=review(read(a.source),read(a.observation),a.require_source_sha256,a.start_line,a.end_line,2000 if a.page_limit is None else a.page_limit)
    except (ValueError,TypeError,OSError,RecursionError,UnicodeError):p.exit(2,"line-range evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
