import asyncio,json,sys
from pathlib import Path
from importlib.metadata import version
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from first_request_receipt import compare
from agents import Agent,RunConfig,RunInputQueue,Runner,function_tool,set_tracing_disabled
from agents.testing import ScriptedModel
from openai.types.responses import ResponseOutputMessage,ResponseOutputText,ResponseFunctionToolCall
from agents.tracing.setup import set_trace_provider
from agents.tracing.provider import DefaultTraceProvider
set_trace_provider(DefaultTraceProvider())
set_tracing_disabled(True)

async def trial(mode):
    q=RunInputQueue(); effects=[]; seen=[]
    @function_tool
    def draft(color:str)->str:
        """Record the color in a fictional local draft list."""
        effects.append(color)
        return "recorded"
    def colors(call):
        return [i["content"] for i in call.input if isinstance(i,dict) and i.get("role")=="user" and isinstance(i.get("content"),str)]
    def first(call):
        current=colors(call);seen.append(current)
        return [ResponseFunctionToolCall(id="fc_1",call_id="call_1",name="draft",arguments=json.dumps({"color":current[-1]}),type="function_call",status="completed")]
    def finish(call):
        seen.append(colors(call))
        return [ResponseOutputMessage(id=f"m_{len(seen)}",role="assistant",type="message",status="completed",content=[ResponseOutputText(text="done",type="output_text",annotations=[])])]
    model=ScriptedModel([{"responder":first},{"responder":finish},{"responder":finish}])
    agent=Agent(name="Fixture",model=model,tools=[draft])
    if mode=="pre_steer":q.steer("blue")
    elif mode=="pre_add":q.add_input("blue")
    initial=[{"role":"user","content":"red"},{"role":"user","content":"blue"}] if mode=="folded" else "red"
    if mode=="folded_duplicate":initial=[{"role":"user","content":x} for x in ("red","blue","blue")]
    result=Runner.run_streamed(agent,initial,max_turns=4,run_config=RunConfig(input_queue=q,tracing_disabled=True))
    if mode=="active_steer":q.steer("blue")
    elif mode=="active_add":q.add_input("blue")
    async for _ in result.stream_events():pass
    return {"mode":mode,"model_inputs":seen,"local_drafts":effects,"pending":q.pending_input,"final":result.final_output,"receipt":compare(["red","blue"],seen[0])}


if __name__=="__main__":
    if version("openai-agents")!="0.30.0" or version("openai")!="3.76.1":raise RuntimeError("wrong SDK versions")
    expected={
        "pre_steer":(["red"],"red",False),
        "pre_add":(["red"],"red",False),
        "active_steer":(["red","blue"],"blue",True),
        "active_add":(["red"],"red",False),
        "folded":(["red","blue"],"blue",True),
        "folded_duplicate":(["red","blue","blue"],"blue",False),
    }
    rows=[]
    for mode,(first,chosen,matched) in expected.items():
        for _ in range(8):
            row=asyncio.run(trial(mode))
            if row["model_inputs"][0]!=first or row["local_drafts"]!=[chosen] or row["pending"] or row["final"]!="done" or row["receipt"]["matches"]!=matched or row["receipt"]["dispatch_authorized"]:
                raise RuntimeError(row)
            rows.append(row)
    print(json.dumps({"native_runs":len(rows),"model_calls":sum(len(r["model_inputs"]) for r in rows),"fictional_tool_calls":sum(len(r["local_drafts"]) for r in rows),"sample_rows":rows[::8]},indent=2))
