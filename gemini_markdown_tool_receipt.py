"""Compare explicit Gemini history tool roster against Markdown exporter blocks.

This is a narrow serializer-format check, not a full Markdown renderer.
"""
import json
import re
MAX_BYTES=1024*1024
def canon(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError("duplicate JSON key")
        out[key]=value
    return out
def reject_constant(value):raise ValueError("nonfinite JSON")
def compare(history,markdown):
    if not isinstance(history,list) or len(history)>10000 or not isinstance(markdown,str) or len(markdown.encode("utf-8"))>MAX_BYTES:
        raise ValueError("bounded history and Markdown required")
    expected=[]
    for turn in history:
        if not isinstance(turn,dict) or not isinstance(turn.get("parts"),list):raise ValueError("invalid history turn")
        text="".join(part.get("text","") for part in turn["parts"] if isinstance(part,dict) and isinstance(part.get("text",""),str))
        if any(marker in text for marker in ("```","**Tool Command**:","**Tool Response**:")):
            raise ValueError("plain text contains reserved export syntax")
        for part in turn["parts"]:
            if not isinstance(part,dict) or ("text" in part and not isinstance(part["text"],str)):raise ValueError("invalid history part")
            if part.get("text") and ("functionCall" in part or "functionResponse" in part):raise ValueError("ambiguous mixed part")
            for key,kind in (("functionCall","Command"),("functionResponse","Response")):
                if key in part:
                    if not isinstance(part[key],dict):raise ValueError("invalid tool object")
                    expected.append((kind,canon(part[key])))
    if len(expected)>10000:raise ValueError("tool roster budget")
    lines=markdown.splitlines()
    heading=re.compile(r"^\*\*Tool (Command|Response)\*\*:$")
    observed=[];invalid=0;index=0
    # Ignore standalone generic fences, so unrelated user code isn't a tool block.
    while index<len(lines):
        h=heading.fullmatch(lines[index])
        if h and index+1<len(lines) and lines[index+1]=="```json":
            end=index+2
            while end<len(lines) and lines[end]!="```":end+=1
            if end>=len(lines):invalid+=1;break
            try:
                raw=json.loads("\n".join(lines[index+2:end]),object_pairs_hook=unique,parse_constant=reject_constant)
                if not isinstance(raw,dict):raise ValueError("not object")
                observed.append((h.group(1),canon(raw)))
            except (ValueError,TypeError,RecursionError):invalid+=1
            index=end+1
        elif lines[index].startswith("```"):
            end=index+1
            while end<len(lines) and lines[end]!="```":end+=1
            index=end+1
        else:index+=1
    return {"matched":not invalid and observed==expected,"expected_tools":len(expected),
            "parsed_tool_blocks":len(observed),"invalid_tool_blocks":invalid,
            "ordered_roster_matches":observed==expected}
