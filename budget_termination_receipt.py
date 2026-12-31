"""Classify explicitly observed output-budget terminals across two SDK response shapes."""
import argparse
import json
from pathlib import Path

MAX_BYTES=1024*1024
MAX_CHOICES=1024


def review(event):
    if type(event) is not dict:
        raise ValueError("explicit projected terminal required")
    kind=event.get("kind")
    result={"kind":kind,"budget_limited":[],"content_filtered":[],"normal_stop":[],
            "other":[],"contradictory":False,"content_accepted":False,"retry_authorized":False}
    if kind=="chat":
        if set(event)!={"kind","choices"} or type(event["choices"]) is not list or not 1<=len(event["choices"])<=MAX_CHOICES:
            raise ValueError("explicit choice roster")
        seen=set()
        for c in event["choices"]:
            if (type(c) is not dict or set(c)!={"index","finish_reason"} or
                type(c["index"]) is not int or not 0<=c["index"]<MAX_CHOICES or c["index"] in seen or
                type(c["finish_reason"]) is not str or not 1<=len(c["finish_reason"])<=128):
                raise ValueError("explicit unique choice index and finish reason")
            i=c["index"];seen.add(i)
            field={"length":"budget_limited","content_filter":"content_filtered","stop":"normal_stop"}.get(c["finish_reason"],"other")
            result[field].append(i)
    elif kind=="responses":
        if set(event)!={"kind","status","incomplete_reason"}:
            raise ValueError("explicit response terminal")
        status,reason=event["status"],event["incomplete_reason"]
        if status is not None and (type(status) is not str or not 1<=len(status)<=128):
            raise ValueError("invalid status")
        if reason is not None and (type(reason) is not str or not 1<=len(reason)<=128):
            raise ValueError("invalid incomplete reason")
        if status!="incomplete" and reason is not None:
            result["contradictory"]=True;result["other"].append(0)
        elif status=="incomplete":
            field={"max_output_tokens":"budget_limited","content_filter":"content_filtered"}.get(reason,"other")
            result[field].append(0)
        elif status=="completed":
            result["normal_stop"].append(0)
        else:result["other"].append(0)
    else:raise ValueError("unsupported projected response kind")
    for field in ("budget_limited","content_filtered","normal_stop","other"):
        result[field].sort()
    return result


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON field")
        d[k]=v
    return d


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path);a=p.parse_args()
    try:
        with a.capture.open("rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("bounded capture")
        report=review(json.loads(raw.decode("utf8"),object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,UnicodeError,RecursionError):
        p.exit(2,"termination evidence unavailable\n")
    print(json.dumps(report,sort_keys=True));return 0


if __name__=="__main__":raise SystemExit(main())
