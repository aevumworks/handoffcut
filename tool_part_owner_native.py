"""Run actual ADK with a local fake model; no model endpoint or auth."""
import asyncio,json
from importlib.metadata import version
from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.multimodal_tool_results_plugin import MultimodalToolResultsPlugin
from google.adk.runners import InMemoryRunner
from google.adk.tools.load_artifacts_tool import load_artifacts_tool
from google.genai import types
from tool_part_owner_receipt import review

MARKER="CHART-MARKER-01"
async def scenario(mode,artifact_order):
    calls=[]
    class Fake(BaseLlm):
        model:str="fake"
        async def generate_content_async(self,llm_request,stream=False):
            calls.append([c.model_dump(mode="json",exclude_none=True) for c in llm_request.contents])
            if len(calls)==1:
                chart=types.Part(function_call=types.FunctionCall(id="chart-id",name="render_chart",args={}))
                load=types.Part(function_call=types.FunctionCall(id="artifact-id",name="load_artifacts",args={"artifact_names":["notes.txt"]}))
                parts=[chart] if artifact_order=="none" else ([chart,load] if artifact_order=="last" else [load,chart])
                yield LlmResponse(content=types.Content(role="model",parts=parts))
            else:yield LlmResponse(content=types.Content(role="model",parts=[types.Part(text="done")]))
    def render_chart():
        """Return a fictional chart marker."""
        return types.Part(text=MARKER)
    agent=LlmAgent(name="a",model=Fake(),instruction="Offline fixture.",tools=[render_chart,load_artifacts_tool])
    runner=InMemoryRunner(agent=agent,app_name="app",plugins=[MultimodalToolResultsPlugin(retention=mode)])
    s=await runner.session_service.create_session(app_name="app",user_id="u")
    await runner.artifact_service.save_artifact(app_name="app",user_id="u",session_id=s.id,filename="notes.txt",artifact=types.Part.from_text(text="NOTES-MARKER"))
    async for _ in runner.run_async(user_id="u",session_id=s.id,new_message=types.Content(role="user",parts=[types.Part(text="hi")])):pass
    ids=["chart-id"] if artifact_order=="none" else (["chart-id","artifact-id"] if artifact_order=="last" else ["artifact-id","chart-id"])
    plan={"response_ids":ids,"texts":[MARKER]}
    return {"mode":mode,"order":artifact_order,"plan":plan,"contents":calls[1],"receipt":review(plan,calls[1])}

async def run():
    rows=[]
    for mode in ("next_model_call","session"):
        for order in ("none","last","first"):
            rows.append(await scenario(mode,order))
    return {"adk":version("google-adk"),"genai":version("google-genai"),"rows":rows}

if __name__=="__main__":print(json.dumps(asyncio.run(run()),sort_keys=True,separators=(",",":")))
