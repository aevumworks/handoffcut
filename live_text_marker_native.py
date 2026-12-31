"""Exercise actual Google GenAI message-model parsing on invented offline events."""
from collections import Counter
from importlib.metadata import version
import json
from google.genai import types
from live_text_marker_receipt import review


def project(raw):
    msg=types.LiveServerMessage.model_validate_json(json.dumps(raw))
    server=msg.server_content
    names=[c.name for c in (msg.tool_call.function_calls or [])] if msg.tool_call else []
    return {"output_fragment":server.output_transcription.text if server and server.output_transcription else None,
            "structured_names":names,
            "turn_complete":bool(server and server.turn_complete),
            "interrupted":bool(server and server.interrupted)}


def text_event(fragment,done=False,cut=False):
    return {"server_content":{"output_transcription":{"text":fragment},"turn_complete":done,"interrupted":cut}}


def call_event(name):
    return {"tool_call":{"function_calls":[{"name":name,"id":"synthetic-id","args":{"field":"invented"}}]}}


def experiment():
    plan={"declared_names":["demo_lookup","other"]}
    marker="call:demo_lookup{invented}"
    cases=Counter()
    calls=0
    for split in range(len(marker)+1):
        first,second=marker[:split],marker[split:]
        routes=[
            ("text_only_unfinished",[text_event(first),text_event(second)],True,False),
            ("text_only_complete",[text_event(first),text_event(second,True)],True,True),
            ("structured_same_name",[text_event(first),call_event("demo_lookup"),text_event(second,True)],False,True),
            ("structured_other_name",[text_event(first),call_event("other"),text_event(second,True)],True,True),
            ("structured_unnamed",[text_event(first),call_event(None),text_event(second,True)],True,True),
            ("input_only",[{"server_content":{"input_transcription":{"text":first+second},"turn_complete":True}}],False,True),
            ("normal_call",[call_event("demo_lookup"),text_event("Ordinary progress.",True)],False,True),
            ("interrupted",[text_event(first),text_event(second,True,True)],True,True),
        ]
        for label,raw,flag,done in routes:
            projected=[project(x) for x in raw];calls+=len(raw)
            r=review(plan,projected)
            if r["possible_text_only_marker"]!=flag or r["turn_complete"]!=done or r["tool_execution_verified"]:
                raise RuntimeError("projection distinction failed")
            if label=="structured_unnamed" and r["unknown_structured_name_events"]!=1:
                raise RuntimeError("unnamed structured occurrence lost")
            if label=="interrupted" and not r["interrupted"]:raise RuntimeError("interruption lost")
            cases[label]+=1
    return {"google_genai":version("google-genai"),"native_model_messages":calls,
            "invented_turns":sum(cases.values()),"route_counts":dict(cases),"all_expected":True,
            "live_api_called":False,"audio_observed":False,"tools_dispatched":False}


if __name__=="__main__":print(json.dumps(experiment(),indent=2,sort_keys=True))
