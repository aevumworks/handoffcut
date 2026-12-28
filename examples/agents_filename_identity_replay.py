"""Actual Agents SDK and local mock transport; no account, remote requests, or real files."""
import asyncio
from importlib.metadata import version
import json
import logging
import os
import tempfile

from filename_identity_receipt import display_name, encode_roster, verify_roster


async def run_case(names, mode):
    import httpx2
    from openai import AsyncOpenAI
    from agents import Agent, OpenAIResponsesModel, Runner, SQLiteSession, function_tool, set_tracing_disabled
    set_tracing_disabled(True)
    messages = []
    def output():
        if mode == "raw":
            return "\n".join(n.decode("utf-8","surrogateescape") for n in names)
        if mode == "escaped":
            return "\n".join(display_name(n) for n in names)
        return encode_roster(names)

    @function_tool
    def list_items() -> str:
        """List the synthetic filenames."""
        return output()

    def receive(request):
        payload = json.loads(request.content)
        messages.append(payload["input"])
        number = len(messages)
        if number == 1:
            items = [{"type":"function_call","id":"fc_1","call_id":"call_1","name":"list_items","arguments":"{}"}]
        else:
            items = [{"type":"message","id":f"msg_{number}","role":"assistant","status":"completed",
                      "content":[{"type":"output_text","text":"done","annotations":[]}]}]
        return httpx2.Response(200,json={"id":f"resp_{number}","object":"response","created_at":0,
            "model":"fixture","output":items,"parallel_tool_calls":True,"tool_choice":"auto","tools":[]})

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(receive)) as client:
        model = OpenAIResponsesModel("fixture",AsyncOpenAI(api_key="fixture",http_client=client))
        agent = Agent(name="fixture",model=model,tools=[list_items])
        session = SQLiteSession("trial")
        outcomes=[]
        try:
            for prompt in ("list","next","again"):
                try:
                    await Runner.run(agent,prompt,session=session)
                    outcomes.append("completed")
                except UnicodeEncodeError:
                    outcomes.append("unicode-error")
            saved=await session.get_items()
            persisted=[item["output"] for item in saved if item.get("type")=="function_call_output"]
            observed=[item["output"] for batch in messages if isinstance(batch,list) for item in batch
                      if item.get("type")=="function_call_output"]
            return {"mode":mode,"outcomes":outcomes,"requests":len(messages),
                    "display_collision":len(set(display_name(n) for n in names))!=len(names),
                    "saved_tool_output":len(persisted),
                    "receiver_exact_roster":bool(observed) and all(verify_roster(v,names) for v in observed),
                    "saved_exact_roster":len(persisted)==1 and verify_roster(persisted[0],names)}
        finally:
            session.close()


async def main():
    logging.disable(logging.CRITICAL)
    names=[b"caf\xe9.pdf",b"caf\\udce9.pdf",b"normal.pdf"]
    # Real native byte names on POSIX, no private directory inspection.
    if os.name=="posix":
        with tempfile.TemporaryDirectory() as td:
            for name in names:
                path=os.path.join(os.fsencode(td),name)
                with open(path,"xb"):pass
            observed=os.listdir(os.fsencode(td))
            if set(observed)!=set(names):
                raise RuntimeError("native roster mismatch")
    cases=[await run_case(names,mode) for mode in ("raw","escaped","identity")]
    return {"versions":{p:version(p) for p in ("openai-agents","openai","httpx2")},
            "native_byte_names":os.name=="posix","cases":cases}


if __name__=="__main__":
    print(json.dumps(asyncio.run(main()),sort_keys=True))
