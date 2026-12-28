"""Conservative offline assembly of one captured audio-choice stream."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

LIMIT=8*1024*1024


def unique(items):
    result={}
    for k,v in items:
        if k in result:raise ValueError("duplicate field")
        result[k]=v
    return result


def assemble(raw,pin,expected):
    if len(raw)>LIMIT or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("file budget or source pin mismatch")
    if not expected or len(set(expected))!=len(expected) or any(type(i) is not int or not 0<=i<128 for i in expected):
        raise ValueError("invalid expected choices")
    expected=set(expected)
    states={}
    stream_id=None
    done=False
    lines=raw.decode("utf8").split("\n")
    if len(lines)>100001:raise ValueError("event budget")
    for line in lines:
        if not line.strip():continue
        if done:raise ValueError("event after completion")
        event=json.loads(line,object_pairs_hook=unique)
        if type(event) is dict and set(event)=={"done"} and event["done"] is True:
            done=True
            continue
        if type(event) is not dict or event.get("object")!="chat.completion.chunk" or not isinstance(event.get("id"),str) or not event["id"] or type(event.get("choices")) is not list:
            raise ValueError("unsupported event")
        if stream_id is None:stream_id=event["id"]
        if event["id"]!=stream_id:raise ValueError("mixed stream identities")
        if not event["choices"]:
            # A caller may include only a usage-only final chunk.
            if type(event.get("usage")) is not dict:raise ValueError("empty non-usage chunk")
            continue
        chunk_choices=set()
        for choice in event["choices"]:
            if type(choice) is not dict or type(choice.get("index")) is not int or choice["index"] not in expected or choice["index"] in chunk_choices:
                raise ValueError("unapproved or duplicate choice")
            i=choice["index"];chunk_choices.add(i)
            if set(choice)-{"index","delta","finish_reason","logprobs"} or type(choice.get("delta")) is not dict or choice.get("logprobs") is not None:
                raise ValueError("unsupported choice fields")
            delta=choice["delta"]
            if set(delta)-{"role","audio","content","refusal"} or delta.get("role") not in (None,"assistant") or delta.get("content") not in (None,"") or delta.get("refusal") not in (None,""):
                raise ValueError("unsupported non-audio payload")
            state=states.setdefault(i,{"id":None,"parts":[],"text":[],"expires":None,"finish":None})
            audio=delta.get("audio")
            finish=choice.get("finish_reason")
            if finish is not None and (type(finish) is not str or not finish or finish!="stop"):
                raise ValueError("only explicit stop completion supported")
            if audio is not None:
                if type(audio) is not dict or set(audio)-{"id","data","transcript","expires_at"}:
                    raise ValueError("unsupported audio fields")
                for k in ("id","data","transcript"):
                    if k in audio and (type(audio[k]) is not str or (k=="id" and not audio[k])):
                        raise ValueError("invalid audio string")
                if "expires_at" in audio and (type(audio["expires_at"]) is not int or audio["expires_at"]<=0):
                    raise ValueError("invalid expiry")
                if state["finish"] and (audio.get("data") or audio.get("transcript")):
                    raise ValueError("payload after terminal reason")
                if "id" in audio:
                    if state["id"] is not None and state["id"]!=audio["id"]:raise ValueError("audio identity conflict")
                    state["id"]=audio["id"]
                if "expires_at" in audio:
                    if state["expires"] is not None and state["expires"]!=audio["expires_at"]:raise ValueError("expiry conflict")
                    state["expires"]=audio["expires_at"]
                state["parts"].append(audio.get("data",""))
                state["text"].append(audio.get("transcript",""))
            if finish:
                if state["finish"]:raise ValueError("duplicate terminal reason")
                state["finish"]=finish
    if not done or set(states)!=expected:
        raise ValueError("completion/choice missing")
    rows=[]
    ids=set()
    for i,state in sorted(states.items()):
        data="".join(state["parts"])
        text="".join(state["text"])
        if not state["id"] or not state["expires"] or state["finish"]!="stop" or not data:
            raise ValueError("incomplete audio choice")
        if state["id"] in ids:raise ValueError("audio identity reused across choices")
        ids.add(state["id"])
        raw_audio=base64.b64decode(data,validate=True)
        if base64.b64encode(raw_audio).decode()!=data:
            raise ValueError("noncanonical aggregate base64")
        text.encode("utf8","strict")
        rows.append({"index":i,"audio_id":state["id"],"continuation_id":state["id"],"finish_reason":state["finish"],
                     "expires_at":state["expires"],"transcript":text,"audio_base64":data})
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--choice",type=int,action="append",required=True)
    a=p.parse_args()
    try:
        with a.capture.open("rb") as f:raw=f.read(LIMIT+1)
        rows=assemble(raw,a.require_source_sha256,a.choice)
    except (OSError,ValueError,TypeError):
        p.exit(2,"audio capture incomplete, unapproved or unsupported\n")
    # stdout contains actual user-selected payloads. Callers must keep local.
    print(json.dumps(rows,ensure_ascii=True,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
