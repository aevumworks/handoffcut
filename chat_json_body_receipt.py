"""Qualify a bounded captured non-streaming Chat Completions JSON envelope."""
import hashlib
import json

LIMIT=4*1024*1024
FINISH={"stop","length","tool_calls","content_filter","function_call"}

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate key")
        d[k]=v
    return d

def invalid_constant(_):raise ValueError("non-JSON constant")

def review(body,status,content_type,expected_choices):
    if type(body) is not bytes or type(status) is not int or not isinstance(content_type,str):
        raise ValueError("captured bytes, status, content type required")
    if type(expected_choices) is not int or not 1<=expected_choices<=128:
        raise ValueError("explicit expected choice count required")
    if len(body)>LIMIT:raise ValueError("captured body exceeds receipt budget")
    reason=None
    if status!=200:reason="http_status"
    elif content_type.split(";",1)[0].strip().lower()!="application/json":reason="content_type"
    else:
        try:obj=json.loads(body.decode("utf8"),object_pairs_hook=unique,parse_constant=invalid_constant)
        except (ValueError,UnicodeError,RecursionError):reason="invalid_json"
        else:
            if type(obj) is not dict:reason="not_object"
            elif "error" in obj:reason="error_member"
            elif (obj.get("object")!="chat.completion" or not isinstance(obj.get("id"),str) or not obj["id"]
                  or not isinstance(obj.get("model"),str) or not obj["model"]
                  or type(obj.get("created")) is not int or obj["created"]<0):
                reason="identity"
            else:
                choices=obj.get("choices")
                if type(choices) is not list or len(choices)!=expected_choices:reason="choice_count"
                else:
                    indices=[]
                    for choice in choices:
                        if (type(choice) is not dict or type(choice.get("index")) is not int
                                or not isinstance(choice.get("finish_reason"),str) or choice["finish_reason"] not in FINISH
                                or type(choice.get("message")) is not dict or choice["message"].get("role")!="assistant"):
                            reason="choice_shape";break
                        if "content" in choice["message"] and type(choice["message"]["content"]) not in (str,type(None)):
                            reason="choice_shape";break
                        indices.append(choice["index"])
                    if reason is None and sorted(indices)!=list(range(expected_choices)):reason="choice_identity"
    return {"envelope_qualified":reason is None,"reason":reason,"body_sha256":hashlib.sha256(body).hexdigest(),
            "business_completion_verified":False,"retry_authorized":False}

def main():
    import argparse
    import os
    from pathlib import Path
    import stat
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("body",type=Path)
    p.add_argument("--status",type=int,required=True)
    p.add_argument("--content-type",required=True)
    p.add_argument("--expected-choices",type=int,required=True)
    p.add_argument("--require-body-sha256",required=True)
    a=p.parse_args()
    try:
        initial=a.body.lstat()
        if not stat.S_ISREG(initial.st_mode) or initial.st_size>LIMIT:
            raise ValueError("bounded regular capture required")
        with a.body.open("rb") as f:
            opened=os.fstat(f.fileno())
            if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(initial,opened):
                raise ValueError("capture identity changed")
            body=f.read(LIMIT+1)
        if hashlib.sha256(body).hexdigest()!=a.require_body_sha256:
            raise ValueError("capture pin mismatch")
        result=review(body,a.status,a.content_type,a.expected_choices)
    except (ValueError,OSError,UnicodeError,RecursionError) as error:
        p.exit(2,"captured envelope unavailable ("+type(error).__name__+")\n")
    print(json.dumps(result,sort_keys=True));return int(not result["envelope_qualified"])

if __name__=="__main__":raise SystemExit(main())
