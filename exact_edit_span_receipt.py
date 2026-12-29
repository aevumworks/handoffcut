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


def review_delivery(source, plan, candidate):
    """Compare a complete delivered byte sequence with one exact line-splice plan.

    Uniform LF/CRLF UTF-8 only; preserve source newline style and terminal
    newline for nonempty output. An empty replacement list deletes the range.
    No edit execution, semantic inference or history attestation.
    """
    if not isinstance(source, bytes) or not 1 <= len(source) <= MAX_BYTES:
        raise ValueError("bounded nonempty source required")
    if not isinstance(candidate, bytes) or len(candidate) > MAX_BYTES:
        raise ValueError("bounded candidate required")
    if not isinstance(plan, dict) or set(plan) != {"source_sha256", "spans"}:
        raise ValueError("explicit delivery plan required")
    raw = source.decode("utf-8")
    if "\r" in raw.replace("\r\n", "") or ("\r\n" in raw and "\n" in raw.replace("\r\n", "")):
        raise ValueError("mixed or bare CR line endings unsupported")
    sep = "\r\n" if "\r\n" in raw else "\n"
    terminated = raw.endswith(sep)
    lines = raw.split(sep)
    if terminated:
        lines.pop()
    rows = plan["spans"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1024:
        raise ValueError("bounded approved ranges required")
    old_rows, roster = [], []
    new_bytes = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"start", "end", "old_lines", "new_lines"}:
            raise ValueError("explicit old and new lines required")
        new = row["new_lines"]
        if not isinstance(new, list) or len(new) > MAX_BYTES:
            raise ValueError("bounded replacement lines required")
        for line in new:
            if type(line) is not str or "\n" in line or "\r" in line:
                raise ValueError("invalid replacement line")
            new_bytes += len(line.encode("utf-8")) + len(sep)
            if new_bytes > MAX_BYTES:
                raise ValueError("replacement budget exceeded")
        old_rows.append({k: row[k] for k in ("start", "end", "old_lines")})
        roster.append({k: row[k] for k in ("start", "end")})
    pre = review(source, {"source_sha256": plan["source_sha256"], "spans": old_rows}, roster)
    if not pre["matched"]:
        return {"matched": False, "approved_source_matches": False, "output_matches": False}
    output, cursor = [], 0
    for row in rows:
        output.extend(lines[cursor:row["start"]-1])
        output.extend(row["new_lines"])
        cursor = row["end"]
    output.extend(lines[cursor:])
    expected = (sep.join(output) + (sep if output and terminated else "")).encode("utf-8")
    if len(expected) > MAX_BYTES:
        raise ValueError("expected output budget exceeded")
    matches = expected == candidate
    return {"matched": matches, "approved_source_matches": True, "output_matches": matches,
            "expected_sha256": hashlib.sha256(expected).hexdigest(),
            "candidate_sha256": hashlib.sha256(candidate).hexdigest()}
