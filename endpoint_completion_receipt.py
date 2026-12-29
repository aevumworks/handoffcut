"""Compare an explicitly approved text-stream endpoint contract with captured wire evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

MAX_BYTES=1024*1024
MAX_WIRE_BYTES=2*1024*1024
MAX_EVENTS=4096

def sha(raw):return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def reject(_):raise ValueError("non-JSON value")

def load(raw):
    if type(raw) is not bytes or not 0<len(raw)<=MAX_BYTES:raise ValueError("bounded bytes required")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)

def endpoint(url):
    if type(url) is not str or len(url)>256:raise ValueError("literal endpoint required")
    u=urlsplit(url)
    # Strict literal lowercase DNS hostname, HTTPS, no extra URI components.
    if (u.scheme!="https" or not u.hostname or u.netloc!=u.hostname
        or not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*",u.hostname)
        or u.path!="/v1/chat/completions" or u.query or u.fragment
        or url!="https://"+u.hostname+"/v1/chat/completions"):
        raise ValueError("unsupported exact endpoint")
    return url

def review(approved,observed,pin):
    if sha(approved)!=pin:raise ValueError("approved contract digest")
    p=load(approved);o=load(observed)
    if type(p) is not dict or set(p)!={"url","max_completion_tokens","store_policy","cache_key_policy"}:
        raise ValueError("explicit endpoint contract required")
    url=endpoint(p["url"]);limit=p["max_completion_tokens"]
    if (type(limit) is not int or not 0<limit<=1000000 or p["store_policy"] not in ("explicit_false","absent")
        or p["cache_key_policy"] not in ("present","absent","either")):
        raise ValueError("unsupported contract policy")
    if type(o) is not dict or set(o)!={"url","request_fields","cache_key_present","terminal","sdk_final"}:
        raise ValueError("explicit observed request and completion evidence")
    endpoint(o["url"])
    f=o["request_fields"];t=o["terminal"]
    if type(f) is not dict or set(f)-{"max_tokens","max_completion_tokens","stream_options","store","stream"}:
        raise ValueError("unsupported projected request fields")
    if type(o["cache_key_present"]) is not bool or type(o["sdk_final"]) is not bool:
        raise ValueError("explicit Boolean evidence")
    if (type(t) is not dict or set(t)!={"finish_reasons","done","usage_seen"} or type(t["done"]) is not bool
        or type(t["usage_seen"]) is not bool or type(t["finish_reasons"]) is not list or len(t["finish_reasons"])>1000):
        raise ValueError("explicit terminal evidence required")
    for event in t["finish_reasons"]:
        if (type(event) is not dict or set(event)!={"index","reason"} or type(event["index"]) is not int
            or type(event["reason"]) is not str):
            raise ValueError("invalid finish observation")
    request_errors=[]
    if o["url"]!=url:request_errors.append("endpoint")
    if "max_tokens" in f or type(f.get("max_completion_tokens")) is not int or f["max_completion_tokens"]!=limit:
        request_errors.append("token_field")
    if (type(f.get("stream_options")) is not dict or set(f["stream_options"])!={"include_usage"}
        or f["stream_options"]["include_usage"] is not True or f.get("stream") is not True):
        request_errors.append("stream_usage_request")
    if (p["store_policy"]=="explicit_false" and f.get("store") is not False) or (p["store_policy"]=="absent" and "store" in f):
        request_errors.append("store_policy")
    if p["cache_key_policy"]!="either" and o["cache_key_present"]!=(p["cache_key_policy"]=="present"):
        request_errors.append("cache_key_policy")
    terminal_qualified=(t["finish_reasons"]==[{"index":0,"reason":"stop"}] and t["done"] and t["usage_seen"])
    ready=not request_errors and terminal_qualified and o["sdk_final"]
    return {"request_matched":not request_errors,"request_differences":request_errors,
            "terminal_qualified":terminal_qualified,"sdk_final":o["sdk_final"],
            "sdk_final_without_required_terminal":o["sdk_final"] and not terminal_qualified,
            "completion_ready":ready,"approved_sha256":pin,"observed_sha256":sha(observed),
            "dispatch_authorized":False,"retry_authorized":False}


def wire_summary(wire):
    """Narrow, framed, single literal text-choice SSE capture. No content is reported."""
    if type(wire) is not bytes or not 0<len(wire)<=MAX_WIRE_BYTES:raise ValueError("bounded wire bytes required")
    text=wire.decode("utf-8-sig").replace("\r\n","\n")
    if "\r" in text or "\0" in text:raise ValueError("unsupported SSE line ending or NUL")
    lines=text.split("\n")
    pending=[];frames=[];errors=set()
    # The last split member is never a complete line. A single terminal LF
    # finishes a line, not a blank-line event delimiter.
    for line in lines[:-1]:
        if line=="":
            if pending:
                frames.append("\n".join(pending));pending=[]
                if len(frames)>MAX_EVENTS:raise ValueError("SSE event budget")
        elif line.startswith(":"):
            continue
        elif line.startswith("data:"):
            value=line[5:]
            pending.append(value[1:] if value.startswith(" ") else value)
        elif line=="data":
            pending.append("")
        else:
            raise ValueError("unsupported SSE field")
    if pending or lines[-1]:errors.add("truncated_frame")
    identity=None;reasons=[];done=False;used=False;choices_seen=False
    for payload in frames:
        if done:errors.add("frame_after_done")
        if payload=="[DONE]":
            if done:errors.add("duplicate_done")
            if not reasons or not used:errors.add("done_before_required_evidence")
            done=True;continue
        obj=load(payload.encode("utf8"))
        if (type(obj) is not dict or obj.get("object")!="chat.completion.chunk"
            or type(obj.get("id")) is not str or not obj["id"]
            or type(obj.get("model")) is not str or not obj["model"]
            or type(obj.get("choices")) is not list or len(obj["choices"])>1):
            raise ValueError("unsupported chat chunk")
        current=(obj["id"],obj["model"])
        if identity is None:identity=current
        elif identity!=current:errors.add("response_identity_changed")
        choices=obj["choices"];usage=obj.get("usage")
        if choices:
            c=choices[0]
            if (type(c) is not dict or type(c.get("index")) is not int or c["index"]!=0
                or "finish_reason" not in c or type(c.get("delta")) is not dict
                or set(c["delta"])-{"content","role"}
                or c["delta"].get("content") is not None and type(c["delta"]["content"]) is not str
                or c["delta"].get("role") not in (None,"assistant")):
                raise ValueError("unsupported text choice")
            choices_seen=True
            if reasons:errors.add("choice_after_finish")
            reason=c["finish_reason"]
            if reason is not None:
                if type(reason) is not str:raise ValueError("invalid finish reason")
                reasons.append({"index":0,"reason":reason})
                if reason!="stop":errors.add("non_stop_finish")
                if len(reasons)>1:errors.add("duplicate_finish")
        if usage is not None:
            if choices:errors.add("usage_with_choice")
            if used:errors.add("duplicate_usage")
            if not reasons:errors.add("usage_before_finish")
            if (type(usage) is not dict or any(type(usage.get(k)) is not int or usage[k]<0
                for k in ("prompt_tokens","completion_tokens","total_tokens"))
                or usage["total_tokens"]!=usage["prompt_tokens"]+usage["completion_tokens"]):
                raise ValueError("unsupported usage observation")
            used=True
        elif not choices:
            errors.add("empty_chunk_without_usage")
    if not choices_seen:errors.add("missing_choice")
    if reasons!=[{"index":0,"reason":"stop"}]:errors.add("missing_exact_stop")
    if not used:errors.add("missing_usage")
    if not done:errors.add("missing_done")
    return {"finish_reasons":reasons,"done":done,"usage_seen":used},sorted(errors)


def review_wire(approved,observed,pin,wire,wire_pin):
    if sha(wire)!=wire_pin:raise ValueError("wire capture digest")
    result=review(approved,observed,pin)
    summary,errors=wire_summary(wire)
    projected_matches=summary==load(observed)["terminal"]
    result.update({"wire_sha256":wire_pin,"wire_errors":errors,
                   "wire_projection_matched":projected_matches,
                   "wire_qualified":not errors and projected_matches})
    result["completion_ready"]=result["completion_ready"] and result["wire_qualified"]
    return result

def read(path):
    with path.open("rb") as f:return f.read(MAX_BYTES+1)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    p.add_argument("--wire-capture",type=Path)
    p.add_argument("--require-wire-sha256")
    a=p.parse_args()
    try:
        if bool(a.wire_capture)!=bool(a.require_wire_sha256):raise ValueError("wire capture and digest required together")
        approved,observed=read(a.approved),read(a.observed)
        if a.wire_capture is not None:
            with a.wire_capture.open("rb") as f:wire=f.read(MAX_WIRE_BYTES+1)
            r=review_wire(approved,observed,a.require_approved_sha256,wire,a.require_wire_sha256)
        else:r=review(approved,observed,a.require_approved_sha256)
    except (ValueError,OSError,UnicodeError,RecursionError):p.exit(2,"endpoint evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["completion_ready"])

if __name__=="__main__":raise SystemExit(main())
