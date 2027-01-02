import json,ssl,sys
from a2a_value_receipt import differences
import openai,httpx2
from pydantic import BaseModel
from openai._base_client import get_platform
class Answer(BaseModel):answer:str
class Tool(BaseModel):n:int
get_platform(); TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def block(e,args):
 if e in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")
sys.addaudithook(block)
msg=dict(id="msg_1",type="message",role="assistant",phase="final_answer",status="completed",content=[dict(type="output_text",text='{"answer":"ok"}',annotations=[])])
call=dict(id="fc_1",type="function_call",name="Tool",call_id="call_1",arguments='{"n":12}',status="completed",**{"async":False})
output=[msg,call]
def response(items):return dict(id="resp",object="response",created_at=0,model="fixture",status="completed",output=items,parallel_tool_calls=True,tool_choice="auto",tools=[])
seen=[]
def handle(req):
 seen.append(json.loads(req.content));return httpx2.Response(200,json=response(output))
with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(handle),verify=TLS,trust_env=False)) as c:
 r=c.responses.parse(model="fixture",input="fictional",text_format=Answer,tools=[openai.pydantic_function_tool(Tool)])
 observations=[]
 for mode,inp in [('direct',r.output),('default',[i.model_dump(mode="json") for i in r.output]),('unset',[i.model_dump(mode="json",exclude_unset=True) for i in r.output]),('alias',[i.model_dump(mode="json",exclude_unset=True,by_alias=True) for i in r.output])]:
  c.responses.create(model="fixture",input=inp)
  actual=seen[-1]["input"];diff=differences(output,actual);assert (not diff)==(mode=="direct")
  observations.append(dict(mode=mode,accepted=not diff,differences=diff,actual=actual))
print(json.dumps(dict(sdk=openai.__version__,approved=output,observations=observations),sort_keys=True,separators=(",",":")))
