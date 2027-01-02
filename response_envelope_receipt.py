"""Read-only classification of bounded trusted non-streaming HTTP response bodies."""
import argparse
import json
from pathlib import Path

MAX=2*1024*1024


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate field")
        d[k]=v
    return d


def invalid_constant(_):
    raise ValueError("nonfinite JSON")

def classify(status,raw,kind):
    if type(status) is not int or not 100<=status<=599 or kind not in ("chat","responses") or type(raw) is not bytes or len(raw)>MAX:
        raise ValueError("response evidence profile")
    def result(label):
        return dict(outcome=label,has_content_envelope=label=="content_envelope")
    if not 200<=status<300:
        return result("http_error")
    try:
        body=json.loads(raw.decode("utf-8"),object_pairs_hook=unique,
                        parse_constant=invalid_constant)
    except (UnicodeError,ValueError,RecursionError):
        return result("invalid_json")
    if type(body) is not dict:
        return result("invalid_envelope")
    ident=body.get("id")
    # A genuine failed Responses envelope carries identity and terminal state.
    if type(ident) is not str or not ident:
        if type(body.get("error")) is dict:
            return result("provider_error")
        return result("invalid_envelope")
    if kind=="chat":
        if body.get("object")!="chat.completion":
            return result("invalid_envelope")
        if body.get("error") is not None:
            return result("provider_error")
        choices=body.get("choices")
        if type(choices) is not list:
            return result("invalid_envelope")
        if not choices:
            return result("empty_output")
        if any(type(c) is not dict or type(c.get("message")) is not dict for c in choices):
            return result("invalid_envelope")
        if any(c.get("finish_reason") in ("length","content_filter") for c in choices):
            return result("terminal_incomplete")
        if any(c.get("finish_reason") in ("tool_calls","function_call") for c in choices):
            return result("tool_pending")
        if any(c.get("finish_reason")!="stop" for c in choices):
            return result("unknown_finish")
        if all(type(c["message"].get("content")) is str and c["message"]["content"] for c in choices):
            return result("content_envelope")
        return result("empty_output")
    if body.get("object")!="response":
        return result("invalid_envelope")
    state=body.get("status")
    if state=="failed":
        return result("terminal_failed")
    if state=="incomplete":
        return result("terminal_incomplete")
    if state in ("queued","in_progress"):
        return result("pending")
    if state=="cancelled":
        return result("terminal_cancelled")
    if state!="completed" or body.get("error") is not None:
        return result("invalid_envelope")
    output=body.get("output")
    if type(output) is not list or any(type(item) is not dict for item in output):
        return result("invalid_envelope")
    if not output:
        return result("empty_output")
    if any(item.get("type") in ("function_call","custom_tool_call") for item in output):
        return result("tool_pending")
    if any(item.get("type")=="message" and type(item.get("content")) is list and
           any(type(c) is dict and c.get("type")=="output_text" and type(c.get("text")) is str and c["text"]
               for c in item["content"]) for item in output):
        return result("content_envelope")
    return result("empty_output")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("body",type=Path);p.add_argument("--status",type=int,required=True)
    p.add_argument("--kind",choices=("chat","responses"),required=True)
    a=p.parse_args()
    try:
        with a.body.open("rb") as f:
            raw=f.read(MAX+1)
        r=classify(a.status,raw,a.kind)
    except (OSError,ValueError,TypeError):
        print(json.dumps({"outcome":"unavailable","has_content_envelope":False}))
        return 2
    print(json.dumps(r,sort_keys=True))
    return 0 if r["has_content_envelope"] else 1


if __name__=="__main__":
    raise SystemExit(main())
