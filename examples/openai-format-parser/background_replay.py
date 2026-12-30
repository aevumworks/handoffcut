"""Pinned offline SDK background parse/retrieve evidence, no provider calls."""
import asyncio, json, ssl, sys
from pathlib import Path
import openai, httpx2
from openai._base_client import get_platform
from pydantic import BaseModel, ConfigDict
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from response_format_receipt import review
class Answer(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    answer:str
    number:int
FORMAT={"type":"json_schema","name":"Answer","strict":True,"schema":{"type":"object","title":"Answer","additionalProperties":False,"properties":{"answer":{"type":"string","title":"Answer"},"number":{"type":"integer","title":"Number"}},"required":["answer","number"]}}
def msg(id,phase,raw,status="completed"):
    return {"id":id,"type":"message","role":"assistant","phase":phase,"status":status,"content":[{"type":"output_text","text":raw,"annotations":[],"logprobs":[]}]}
good=msg("msg_final","final_answer",'{"answer":"approved","number":17}')
draft=msg("msg_draft","commentary","Draft note.")
def fixture(case):
    return {
      "single":[good],"comment-before":[draft,good],"comment-after":[good,draft],"two-comments":[draft,good,dict(draft,id="msg_draft2")],
      "two-finals":[good,dict(good,id="msg_other")],"no-final":[draft],"incomplete-final":[dict(good,status="incomplete")],
      "type-mismatch":[msg("msg_final","final_answer",'{"answer":"approved","number":"17"}')],
      "extra-field":[msg("msg_final","final_answer",'{"answer":"approved","number":17,"extra":true}')],
      "duplicate-member":[msg("msg_final","final_answer",'{"answer":"draft","answer":"approved","number":17}')],
      "wrong-response":[good],"incomplete-response":[good],
    }[case]
def response(status,output,rid="resp_fixture"):
    return {"id":rid,"object":"response","created_at":0,"model":"fixture","status":status,"output":output,"parallel_tool_calls":True,"tool_choice":"auto","tools":[]}
get_platform()
TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def block(event,args):
    if event in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")
def handler(case,seen):
    def serve(req):
        if req.method=="POST":
            assert req.url.path=="/v1/responses"
            body=json.loads(req.content); assert body["background"] is True and body["text"]["format"]==FORMAT
            seen.append(("post",body["text"]["format"]))
            return httpx2.Response(200,json=response("queued",[]))
        assert req.method=="GET" and req.url.path=="/v1/responses/resp_fixture"
        seen.append("get")
        return httpx2.Response(200,json=response("incomplete" if case=="incomplete-response" else "completed",fixture(case),"resp_other" if case=="wrong-response" else "resp_fixture"))
    return serve
def verdict(init,received,seen):
    assert init.status=="queued" and init.output_parsed is None and len(seen)==2 and seen[0][0]=="post" and seen[1]=="get"
    has_parsed=hasattr(received,"output_parsed")
    try: naive=Answer.model_validate_json(received.output_text).model_dump(mode="json")=={"answer":"approved","number":17}
    except ValueError: naive=False
    try:
        if received.id!=init.id or received.status!="completed":raise ValueError("wrong response or state")
        ids=[m.id for m in received.output]
        if len(ids)!=len(set(ids)):raise ValueError("ambiguous identity")
        finals=[m for m in received.output if m.type=="message" and m.phase=="final_answer"]
        if len(finals)!=1:raise ValueError("final count")
        m=finals[0]
        if m.status!="completed" or m.role!="assistant" or len(m.content)!=1 or m.content[0].type!="output_text":raise ValueError("final state")
        raw=m.content[0].text
        parsed=Answer.model_validate_json(raw).model_dump(mode="json")
        if not review(FORMAT,seen[0][1],raw,parsed,exact_decimal=True)["matched"]:raise ValueError("projection mismatch")
        accepted=True
    except ValueError:accepted=False
    return {"retrieve_output_parsed":has_parsed,"aggregate_parse_matches":naive,"explicit_bound_final_accepted":accepted}
def sync(case):
    seen=[]
    with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(handler(case,seen)),verify=TLS,trust_env=False)) as c:
        init=c.responses.parse(model="fixture",input="fictional",text_format=Answer,background=True)
        return verdict(init,c.responses.retrieve(init.id),seen)
async def async_case(case):
    seen=[]
    serve=handler(case,seen)
    async def handle(req):return serve(req)
    async with openai.AsyncOpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle),verify=TLS,trust_env=False)) as c:
        init=await c.responses.parse(model="fixture",input="fictional",text_format=Answer,background=True)
        return verdict(init,await c.responses.retrieve(init.id),seen)
async def main():
    sys.addaudithook(block)
    cases=["single","comment-before","comment-after","two-comments","two-finals","no-final","incomplete-final","type-mismatch","extra-field","duplicate-member","wrong-response","incomplete-response"]
    report={}
    for i,case in enumerate(cases):
        a,b=sync(case),await async_case(case)
        assert a==b,(case,a,b)
        assert a["explicit_bound_final_accepted"]==(i<4),(case,a)
        report[case]=a
    print(json.dumps({"sdk":openai.__version__,"calls":len(cases)*4,"cases":report},indent=2,sort_keys=True))
if __name__=="__main__":
    asyncio.run(main())
