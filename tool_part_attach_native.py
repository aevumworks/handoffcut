"""Actual ADK runner, fake LLM; trusted explicit per-invocation plan."""
import asyncio,json
from importlib.metadata import version
from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.runners import InMemoryRunner
from google.adk.tools.load_artifacts_tool import load_artifacts_tool
from google.genai import types
from tool_part_attach import attach_adk_request
from tool_part_owner_receipt import review

async def scenario(order):
    ids=["chart-id"] if order=="none" else (["chart-id","artifact-id"] if order=="last" else ["artifact-id","chart-id"])
    plan={"response_ids":ids,"texts":["CHART-MARKER-01"]}
    calls=[];receipts=[]
    class ExplicitCurrent(BasePlugin):
        def __init__(self):super().__init__("explicit_current")
        async def before_model_callback(self,*,callback_context,llm_request):
            if not any(p.function_response and p.function_response.id in ids for c in llm_request.contents for p in c.parts or []):return None
            original=[c.model_dump(mode="json",exclude_none=True) for c in llm_request.contents]
            identities=[id(c) for c in llm_request.contents]
            receipt=attach_adk_request(plan,llm_request)
            again=attach_adk_request(plan,llm_request)
            assert receipt==again and receipt["matched"]
            after=[c.model_dump(mode="json",exclude_none=True) for c in llm_request.contents]
            assert all(x==y for i,(x,y) in enumerate(zip(original,after)) if i!=receipt["owner"])
            assert identities==[id(c) for c in llm_request.contents]
            receipts.append(receipt)
    class Fake(BaseLlm):
        model:str="fake"
        async def generate_content_async(self,llm_request,stream=False):
            calls.append([c.model_dump(mode="json",exclude_none=True) for c in llm_request.contents])
            if len(calls)==1:
                chart=types.Part(function_call=types.FunctionCall(id="chart-id",name="render_chart",args={}))
                load=types.Part(function_call=types.FunctionCall(id="artifact-id",name="load_artifacts",args={"artifact_names":["notes.txt"]}))
                parts=[chart] if order=="none" else ([chart,load] if order=="last" else [load,chart])
                yield LlmResponse(content=types.Content(role="model",parts=parts))
            else:yield LlmResponse(content=types.Content(role="model",parts=[types.Part(text="done")]))
    def render_chart():
        """Return a fictional chart marker."""
        return types.Part(text="CHART-MARKER-01")
    runner=InMemoryRunner(agent=LlmAgent(name="a",model=Fake(),instruction="Offline fixture.",tools=[render_chart,load_artifacts_tool]),app_name="app",plugins=[ExplicitCurrent()])
    s=await runner.session_service.create_session(app_name="app",user_id="u")
    await runner.artifact_service.save_artifact(app_name="app",user_id="u",session_id=s.id,filename="notes.txt",artifact=types.Part.from_text(text="NOTES-MARKER"))
    async for _ in runner.run_async(user_id="u",session_id=s.id,new_message=types.Content(role="user",parts=[types.Part(text="hi")])):pass
    result=review(plan,calls[1])
    assert result["matched"] and receipts==[result]
    return {"order":order,"receipt":result,"contents":calls[1]}
async def run():
    return {"adk":version("google-adk"),"genai":version("google-genai"),"rows":[await scenario(o) for o in ("none","first","last")]}
if __name__=="__main__":print(json.dumps(asyncio.run(run()),sort_keys=True,separators=(",",":")))
