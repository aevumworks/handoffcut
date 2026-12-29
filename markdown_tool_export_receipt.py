"""Check selected tool blocks in the narrow Gemini chat-share Markdown format."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=1024*1024
MARKERS={"**Tool Command**:":"functionCall","**Tool Response**:":"functionResponse"}
ROLES={"MODEL ✨":"model","USER 🧑‍💻":"user"}


def pairs(items):
    result={}
    for k,v in items:
        if k in result:
            raise ValueError("duplicate JSON member")
        result[k]=v
    return result


def reject(_):
    raise ValueError("nonfinite JSON number")


def decode(raw):
    return json.loads(raw,object_pairs_hook=pairs,parse_float=Decimal,parse_constant=reject)


def typed(v):
    if v is None or type(v) is bool:
        return (type(v).__name__,v)
    if type(v) in (int,Decimal):
        return ("number",Decimal(v))
    if isinstance(v,str):
        v.encode("utf-8")
        return ("text",v)
    if isinstance(v,list):
        return ("array",tuple(typed(x) for x in v))
    if isinstance(v,dict):
        return ("object",tuple((typed(k),typed(x)) for k,x in sorted(v.items())))
    raise ValueError("unsupported JSON value")


def expected(source):
    history=decode(source.decode("utf-8"))
    if not isinstance(history,list) or not 1<=len(history)<=4096:
        raise ValueError("bounded conversation required")
    rows=[];roles=[]
    for i,turn in enumerate(history):
        if not isinstance(turn,dict) or turn.get("role") not in ROLES.values() or not isinstance(turn.get("parts"),list):
            raise ValueError("unsupported history turn")
        roles.append(turn["role"])
        text=[]
        for part in turn["parts"]:
            if not isinstance(part,dict) or len(part)!=1:
                raise ValueError("unsupported mixed history part")
            if "text" in part and isinstance(part["text"],str):
                text.append(part["text"])
                continue
            kind=next(iter(part))
            if kind not in MARKERS.values() or not isinstance(part[kind],dict):
                raise ValueError("unsupported history part")
            rows.append((i,kind,typed(part[kind])))
            if len(rows)>4096:
                raise ValueError("tool part budget")
        joined="".join(text)
        if any(marker in joined for marker in list(MARKERS)+list(ROLES)):
            raise ValueError("ambiguous source prose markers")
    return roles,rows


def observed(markdown):
    from markdown_it import MarkdownIt
    text=markdown.decode("utf-8")
    normalized=text.replace("\r\n","\n").replace("\r","\n")
    lines=normalized.split("\n")
    tokens=MarkdownIt("commonmark").parse(normalized)
    roles=[];rows=[];errors=0
    for i,t in enumerate(tokens):
        if t.type!="inline":
            continue
        if i>=1 and tokens[i-1].type=="heading_open" and tokens[i-1].tag=="h2" and tokens[i-1].level==0 and t.content in ROLES:
            roles.append(ROLES[t.content])
            continue
        if t.content not in MARKERS:
            continue
        if not roles or i<1 or tokens[i-1].type!="paragraph_open" or tokens[i-1].level!=0 or i+2>=len(tokens) or tokens[i+1].type!="paragraph_close":
            errors+=1;continue
        fence=tokens[i+2]
        if fence.type!="fence" or fence.level!=0 or fence.markup!="```" or fence.info.strip()!="json" or not fence.map:
            errors+=1;continue
        lo,hi=fence.map
        if hi<=lo+1 or lines[lo].strip()!="```json" or lines[hi-1].strip()!="```":
            errors+=1;continue
        try:
            value=decode(fence.content)
            if not isinstance(value,dict):
                raise ValueError("tool object required")
            rows.append((len(roles)-1,MARKERS[t.content],typed(value)))
        except (ValueError,ArithmeticError,RecursionError):
            errors+=1
    return roles,rows,errors


def review(source,markdown,pin):
    if len(source)>MAX_BYTES or len(markdown)>MAX_BYTES or not re.fullmatch(r"[0-9a-f]{64}",pin) or hashlib.sha256(source).hexdigest()!=pin:
        raise ValueError("unbounded or unpinned export evidence")
    roles,rows=expected(source)
    received_roles,received_rows,errors=observed(markdown)
    return {"matched":roles==received_roles and rows==received_rows and errors==0,
            "source_sha256":pin,"markdown_sha256":hashlib.sha256(markdown).hexdigest(),
            "expected_turns":len(roles),"observed_turns":len(received_roles),
            "expected_tools":len(rows),"observed_tools":len(received_rows),
            "invalid_tool_blocks":errors,"scope":"selected_turn_and_tool_block_identity_only"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("markdown",type=Path)
    p.add_argument("--require-source-sha256",required=True)
    a=p.parse_args()
    def read(p):
        with p.open("rb") as f:
            return f.read(MAX_BYTES+1)
    try:
        r=review(read(a.source),read(a.markdown),a.require_source_sha256)
    except (ValueError,OSError,TypeError,ImportError,ArithmeticError,RecursionError):
        p.exit(2,"selected Markdown export evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
