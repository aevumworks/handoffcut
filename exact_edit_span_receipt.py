"""Verify explicitly approved old-line spans against proposed matching ranges.

Read-only precondition check, not a semantic-code equivalence proof.
"""
import hashlib
import re

MAX_BYTES=1024*1024

def review(source,plan,observed):
    if not isinstance(source,bytes) or len(source)>MAX_BYTES or not isinstance(plan,dict) or set(plan)!={"source_sha256","spans"}:
        raise ValueError("bounded source and explicit plan required")
    pin=plan["source_sha256"]
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin):raise ValueError("invalid source pin")
    if hashlib.sha256(source).hexdigest()!=pin:raise ValueError("source pin mismatch")
    text=source.decode("utf-8").replace("\r\n","\n")
    if "\r" in text:raise ValueError("bare CR unsupported")
    lines=text.split("\n")
    if text.endswith("\n"):lines.pop()
    spans=plan["spans"]
    if not isinstance(spans,list) or not 1<=len(spans)<=1024:raise ValueError("bounded approved ranges required")
    expected=[];checks=[];last=0
    for row in spans:
        if not isinstance(row,dict) or set(row)!={"start","end","old_lines"}:raise ValueError("invalid approved span")
        a,b=row["start"],row["end"];old=row["old_lines"]
        if (type(a) is not int or type(b) is not int or not last<a<=b<=len(lines)
            or not isinstance(old,list) or len(old)!=b-a+1
            or any(type(x) is not str or "\n" in x or "\r" in x for x in old)):
            raise ValueError("invalid approved range")
        expected.append({"start":a,"end":b})
        checks.append(lines[a-1:b]==old);last=b
    if not isinstance(observed,list) or len(observed)>1024:raise ValueError("invalid observed roster")
    for row in observed:
        if not isinstance(row,dict) or set(row)!={"start","end"} or any(type(row[k]) is not int for k in row) or not 1<=row["start"]<=row["end"]<=len(lines):
            raise ValueError("invalid observed range")
    return {"matched":all(checks) and expected==observed,"source_matches":True,
            "approved_ranges":len(expected),"observed_ranges":len(observed),
            "literal_span_mismatches":sum(not c for c in checks),"range_roster_matches":expected==observed}
