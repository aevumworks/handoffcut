"""Check selected JSON output format and exact raw-to-parsed projection.

Opt-in literal JSON projection only; not JSON Schema validation or provider proof.
"""
import json
from decimal import Decimal, InvalidOperation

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

def exact_decimal_values(raw_text, serialized_projection):
    """Compare mathematical decimal values of serialized JSON, not float bits.

    Integer and noninteger JSON token classes remain distinct. Decimal
    scale and exponent spelling are not part of this value-level verdict.
    """
    def parse_decimal(token):
        try:return Decimal(token)
        except InvalidOperation as exc:raise ValueError("decimal token unsupported") from exc
    def decode(text):
        return json.loads(text,object_pairs_hook=unique,parse_constant=reject_constant,parse_float=parse_decimal)
    def equal(a,b,depth=0):
        if depth>64:raise ValueError("JSON depth budget")
        if type(a) is not type(b):return False
        if type(a) is dict:return a.keys()==b.keys() and all(equal(a[k],b[k],depth+1) for k in a)
        if type(a) is list:return len(a)==len(b) and all(equal(x,y,depth+1) for x,y in zip(a,b))
        return a==b
    return equal(decode(raw_text),decode(serialized_projection))

def review(approved_format,transmitted_format,raw_text,parsed,*,exact_decimal=False):
    if type(exact_decimal) is not bool:raise ValueError("explicit decimal mode required")
    if type(approved_format) is not dict or approved_format.get("type") not in ("text","json_schema"):
        raise ValueError("explicit supported output format required")
    wire_matches=canonical(approved_format)==canonical(transmitted_format)
    decimal_match=None
    if raw_text is None: # response did not reach receiver result
        result={"matched":False,"wire_matches":wire_matches,"result_available":False,
                "parsed_matches_raw":None}
        if exact_decimal:result["decimal_value_matches_raw"]=None
        return result
    if type(raw_text) is not str or len(raw_text.encode("utf-8"))>MAX_BYTES:raise ValueError("text byte budget")
    if approved_format["type"]=="text":
        matched=parsed is None
    else:
        decoded=json.loads(raw_text,object_pairs_hook=unique,parse_constant=reject_constant)
        if type(decoded) is not dict:raise ValueError("expected literal JSON object")
        projected=canonical(parsed) if type(parsed) is dict else None
        matched=projected is not None and canonical(decoded)==projected
        if exact_decimal:
            decimal_match=projected is not None and exact_decimal_values(raw_text,projected)
    result={"matched":wire_matches and matched and decimal_match is not False,
            "wire_matches":wire_matches,"result_available":True,"parsed_matches_raw":matched}
    if exact_decimal:result["decimal_value_matches_raw"]=decimal_match
    return result
