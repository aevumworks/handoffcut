"""Check selected JSON output format and exact raw-to-parsed projection.

Opt-in literal JSON projection only; not JSON Schema validation or provider proof.
"""
import json

MAX_BYTES=1024*1024

def reject_constant(x):raise ValueError("nonfinite JSON")
def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON key")
        result[k]=v
    return result

def canonical(value):
    def check(v,depth=0):
        if depth>64:raise ValueError("JSON depth budget")
        if type(v) is dict:
            if any(type(k) is not str for k in v):raise ValueError("JSON keys must be strings")
            for child in v.values():check(child,depth+1)
        elif type(v) is list:
            for child in v:check(child,depth+1)
        elif type(v) not in (str,int,float,bool,type(None)):raise ValueError("non-JSON value")
    check(value)
    raw=json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")
    if len(raw)>MAX_BYTES:raise ValueError("JSON byte budget")
    return raw

def review(approved_format,transmitted_format,raw_text,parsed):
    if type(approved_format) is not dict or approved_format.get("type") not in ("text","json_schema"):
        raise ValueError("explicit supported output format required")
    wire_matches=canonical(approved_format)==canonical(transmitted_format)
    if raw_text is None: # response did not reach receiver result
        return {"matched":False,"wire_matches":wire_matches,"result_available":False,
                "parsed_matches_raw":None}
    if type(raw_text) is not str or len(raw_text.encode("utf-8"))>MAX_BYTES:raise ValueError("text byte budget")
    if approved_format["type"]=="text":
        matched=parsed is None
    else:
        decoded=json.loads(raw_text,object_pairs_hook=unique,parse_constant=reject_constant)
        if type(decoded) is not dict:raise ValueError("expected literal JSON object")
        matched=type(parsed) is dict and canonical(decoded)==canonical(parsed)
    return {"matched":wire_matches and matched,"wire_matches":wire_matches,
            "result_available":True,"parsed_matches_raw":matched}
