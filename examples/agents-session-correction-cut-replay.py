import asyncio,json,sys
from pathlib import Path
from importlib.metadata import version
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from first_request_receipt import compare
from agents import Agent,RunConfig,RunInputQueue,Runner,function_tool,set_tracing_disabled,SQLiteSession
from tempfile import TemporaryDirectory
from agents.testing import ScriptedModel
from openai.types.responses import ResponseOutputMessage,ResponseOutputText,ResponseFunctionToolCall
from agents.tracing.setup import set_trace_provider
from agents.tracing.provider import DefaultTraceProvider
set_trace_provider(DefaultTraceProvider())
set_tracing_disabled(True)

async def trial(mode,streamed,guarded,db):
    q=RunInputQueue(); effects=[]; seen=[]; withheld=[]
    @function_tool
    def draft(color:str)->str:
        """Record the color in a fictional local draft list."""
        if guarded and (not compare(["red","blue"],seen[0])["matches"] or color!="blue"):
            withheld.append(color)
            return "withheld pending review"
        effects.append(color)
        return "recorded"
    def colors(call):
        return [i["content"] for i in call.input if isinstance(i,dict) and i.get("role")=="user" and isinstance(i.get("content"),str)]
    def first(call):
        current=colors(call);seen.append(current)
        return [ResponseFunctionToolCall(id="fc_1",call_id="call_1",name="draft",arguments=json.dumps({"color":"red" if mode=="folded_wrong_arg" else current[-1]}),type="function_call",status="completed")]
    def finish(call):
        seen.append(colors(call))
        return [ResponseOutputMessage(id=f"m_{len(seen)}",role="assistant",type="message",status="completed",content=[ResponseOutputText(text="done",type="output_text",annotations=[])])]
    model=ScriptedModel([{"responder":first},{"responder":finish},{"responder":finish}])
    agent=Agent(name="Fixture",model=model,tools=[draft])
    if mode=="pre_steer":q.steer("blue")
    elif mode=="pre_add":q.add_input("blue")
    initial=[{"role":"user","content":"red"},{"role":"user","content":"blue"}] if mode in ("folded","folded_wrong_arg") else "red"
    if mode=="folded_duplicate":initial=[{"role":"user","content":x} for x in ("red","blue","blue")]
    session=SQLiteSession("fixture",db)
    try:
        kwargs=dict(max_turns=4,run_config=RunConfig(input_queue=q,tracing_disabled=True),session=session)
        if streamed:
            result=Runner.run_streamed(agent,initial,**kwargs)
            async for _ in result.stream_events():pass
        else:result=await Runner.run(agent,initial,**kwargs)
    finally:session.close()
    reopened=SQLiteSession("fixture",db)
    try:history=await reopened.get_items()
    finally:reopened.close()
    order=[]
    for item in history:
        if item.get("role")=="user":order.append("user:"+str(item["content"]))
        elif item.get("type")=="function_call":order.append("call:"+json.loads(item["arguments"])["color"])
        elif item.get("type")=="function_call_output":order.append("result")
        else:order.append("assistant")
    return {"mode":mode,"streamed":streamed,"guarded":guarded,"withheld":withheld,"persisted_order":order,"model_inputs":seen,"local_drafts":effects,"pending":q.pending_input,"final":result.final_output,"receipt":compare(["red","blue"],seen[0])}




if __name__=="__main__":
    if version("openai-agents")!="0.30.0" or version("openai")!="3.76.1":raise RuntimeError("wrong SDK versions")
    rows=[]
    for stream in (False,True):
        for mode in ("pre_steer","pre_add","folded","folded_wrong_arg"):
            for guarded in (False,True):
                for _ in range(4):
                    with TemporaryDirectory() as d:
                        row=asyncio.run(trial(mode,stream,guarded,Path(d)/"fixture.db"))
                    folded=mode.startswith("folded")
                    safe=mode=="folded"
                    color="blue" if safe else "red"
                    expected_order=["user:red","user:blue","call:"+color,"result","assistant"] if folded else ["user:red","call:red","result","user:blue","assistant"]
                    if (row["persisted_order"]!=expected_order or row["pending"] or row["final"]!="done"
                        or row["local_drafts"]!=([color] if safe or not guarded else [])
                        or row["withheld"]!=([color] if guarded and not safe else [])
                        or row["receipt"]["matches"]!=folded or row["receipt"]["dispatch_authorized"]):
                        raise RuntimeError(row)
                    rows.append(row)
    print(json.dumps({"native_runs":len(rows),"model_calls":sum(len(r["model_inputs"]) for r in rows),
                      "local_effects":sum(len(r["local_drafts"]) for r in rows),"withheld_effects":sum(len(r["withheld"]) for r in rows),
                      "reopened_sessions":len(rows),"sample_rows":rows[::4]},indent=2))
