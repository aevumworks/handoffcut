"""Observe the exact selected user-message sequence of an initial request."""
import hashlib
import json

def digest(messages):
    if not isinstance(messages,list) or not messages or len(messages)>64:
        raise ValueError("invalid message roster")
    if any(not isinstance(m,str) for m in messages):
        raise ValueError("expected plain text messages")
    if sum(len(m.encode("utf-8")) for m in messages)>64*1024:
        raise ValueError("message budget")
    return hashlib.sha256(json.dumps(messages,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()

def compare(approved,observed):
    a,b=digest(approved),digest(observed)
    return {"matches":approved==observed,"approved_sha256":a,"observed_sha256":b,
            "approved_count":len(approved),"observed_count":len(observed),"dispatch_authorized":False}
