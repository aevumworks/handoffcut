"""Native SDK local-only parsed output reuse with guarded projection."""
import copy,json,ssl,sys
import openai,httpx2
from pydantic import BaseModel
from openai._base_client import get_platform
from openai_output_projection import project
from a2a_value_receipt import differences
class Answer(BaseModel):
    answer:str
    parsed:str
class Tool(BaseModel):
    n:int
    parsed_arguments:str

get_platform();TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def block(e,args):
    if e in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")
def fixture(phase,prob,alias):
    part=dict(type="output_text",text='{"answer":"一","parsed":"literal"}',annotations=[])
    if prob!="absent":part["logprobs"]=[] if prob=="empty" else None
    message=dict(id="msg_1",type="message",role="assistant",status="completed",content=[part])
    if phase!="absent":message["phase"]=None if phase=="null" else "final_answer"
    call=dict(id="fc_1",type="function_call",name="Tool",call_id="call_1",arguments='{"n":12,"parsed_arguments":"literal"}',status="completed")
    if alias!="absent":call["async"]=alias=="true"
    return [message,call]
def run():
    sys.addaudithook(block);rows=[]
    for phase in ("absent","null","final"):
        for prob in ("absent","empty"):
            for alias in ("absent","true","false"):
                raw=fixture(phase,prob,alias);seen=[]
                def response(items):return dict(id="resp",object="response",created_at=0,model="fixture",status="completed",output=items,parallel_tool_calls=True,tool_choice="auto",tools=[])
                def serve(req):
                    seen.append(json.loads(req.content));return httpx2.Response(200,json=response(raw))
                with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(serve),verify=TLS,trust_env=False)) as c:
                    r=c.responses.parse(model="fixture",input="fictional",text_format=Answer,tools=[openai.pydantic_function_tool(Tool)])
                    for by_alias in (False,True):
                        dump=[i.model_dump(mode="json",exclude_unset=True,by_alias=by_alias) for i in r.output]
                        before=copy.deepcopy(dump);clean=project(raw,dump)
                        assert dump==before and not differences(raw,clean)
                        c.responses.create(model="fixture",input=clean)
                        actual=seen[-1]["input"];assert not differences(raw,actual)
                        rows.append(dict(phase=phase,logprobs=prob,alias=alias,by_alias=by_alias,accepted=True))
                assert len(seen)==3
    return dict(sdk=openai.__version__,observations=rows)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
