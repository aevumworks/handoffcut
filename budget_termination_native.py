"""Use actual SDK model and exception constructors on invented local objects."""
from importlib.metadata import version
import itertools
import json
from openai import LengthFinishReasonError
from openai.types.chat import ChatCompletion
from openai.types.responses import Response
from budget_termination_receipt import review


def experiment():
    counts={"chat":0,"responses":0,"budget":0,"non_budget":0,"contradictory":0,
            "constructors_preserving_original":0}
    reasons=("stop","length","tool_calls","content_filter","function_call")
    for a,b in itertools.product(reasons,repeat=2):
        model=ChatCompletion.model_validate({"object":"chat.completion","id":"synthetic","model":"fixture","created":0,
             "choices":[{"index":i,"finish_reason":r,"message":{"role":"assistant","content":"invented"}}
                        for i,r in enumerate((a,b))]})
        projected={"kind":"chat","choices":[{"index":c.index,"finish_reason":c.finish_reason} for c in model.choices]}
        r=review(projected)
        expected=[i for i,value in enumerate((a,b)) if value=="length"]
        if r["budget_limited"]!=expected:raise RuntimeError("chat terminal classification")
        if LengthFinishReasonError(completion=model).completion is not model:raise RuntimeError("exception identity")
        counts["chat"]+=1;counts["constructors_preserving_original"]+=1
        counts["budget" if expected else "non_budget"]+=1
    for status,reason in itertools.product(("completed","failed","in_progress","cancelled","queued","incomplete"),(None,"max_output_tokens","content_filter")):
        model=Response.model_validate({"object":"response","id":"synthetic","model":"fixture","created_at":0,
             "output":[],"parallel_tool_calls":False,"tool_choice":"none","tools":[],
             "status":status,"incomplete_details":None if reason is None else {"reason":reason}})
        projected={"kind":"responses","status":model.status,
                   "incomplete_reason":model.incomplete_details.reason if model.incomplete_details else None}
        r=review(projected)
        expected=status=="incomplete" and reason=="max_output_tokens"
        if bool(r["budget_limited"])!=expected:raise RuntimeError("response terminal classification")
        if LengthFinishReasonError(completion=model).completion is not model:raise RuntimeError("exception identity")
        counts["responses"]+=1;counts["constructors_preserving_original"]+=1
        counts["budget" if expected else "non_budget"]+=1
        counts["contradictory"]+=r["contradictory"]
    return {"openai":version("openai"),"counts":counts,
            "network_requests":0,"exception_raised":False,"content_accepted":False,"retry_authorized":False}


if __name__=="__main__":print(json.dumps(experiment(),sort_keys=True,indent=2))
