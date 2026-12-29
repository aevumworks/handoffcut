"""Offline sync HTTP and WebSocket presence calibration; no provider call."""
import copy,json,ssl,sys
from pathlib import Path
import httpx2
from openai import OpenAI, BadRequestError
from openai._base_client import get_platform
from openai.resources.responses.responses import ResponsesConnection
from openai.types.responses.responses_client_event import ResponseCreate
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from json_field_presence_receipt import review

get_platform()
TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def offline(event,args):
    if event in {"socket.connect","socket.getaddrinfo"}:
        raise AssertionError("Network not allowed in fixture")
sys.addaudithook(offline)

# All cases use fictional video references; nothing is downloaded.
cases=[
 ("inherited-null",{"mode":"explicit","ttl":None},"absent"),
 ("inherited-omitted",{"mode":"explicit"},"absent"),
 ("explicit-30m",{"mode":"explicit","ttl":"30m"},"30m"),
 ("explicit-12h",{"mode":"explicit","ttl":"12h"},"12h"),
 ("outer-null",None,"null"),
 ("outer-omitted","omit","absent"),
]
class Capture:
    def send(self,message):
        self.event=json.loads(message)
def inputs(value):
    part={"type":"input_video_reference","execution":"client","video_id":"video_fixture"}
    if value!="omit":part["prompt_cache_breakpoint"]=value
    return [{"type":"message","role":"user","content":[part]}]
def plan(value,expected):
    path=["input",0,"content",0,"prompt_cache_breakpoint"]
    if type(value) is dict:
        checks=[{"path":path,"state":"object"},
                {"path":path+["mode"],"state":"string","value":"explicit"},
                {"path":path+["ttl"],"state":"absent"} if expected=="absent" else
                {"path":path+["ttl"],"state":"string","value":expected}]
    else:
        checks=[{"path":path,"state":expected}]
    return {"schema":"handoffcut.json-field-presence.v1","checks":checks}

sent=[]
def capture(request):
    assert request.method=="POST" and request.url.path=="/v1/responses"
    sent.append(json.loads(request.content))
    return httpx2.Response(400,json={"error":{"message":"fictional stop","type":"invalid_request_error"}})
rows=[]
with OpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(capture),trust_env=False,verify=TLS)) as client:
    for name,value,expected in cases:
        for transport in ["http","ws-dict","ws-model"]:
            inp=inputs(value);before=copy.deepcopy(inp)
            if transport=="http":
                sent.clear()
                try:client.responses.create(model="test",input=inp)
                except BadRequestError:pass
                else:raise AssertionError("fixture must stop HTTP response")
                if len(sent)!=1:raise AssertionError("request count")
                body=sent[0]
            else:
                socket=Capture();conn=ResponsesConnection(socket,max_retries=0)
                event={"type":"response.create","model":"test","input":inp}
                conn.send(ResponseCreate(**event) if transport=="ws-model" else event)
                body=socket.event
            if inp!=before:raise AssertionError("caller input changed")
            result=review(plan(value,expected),body)
            if result["matched"]!=(name!="inherited-null"):
                raise AssertionError((name,transport,result))
            rows.append({"case":name,"transport":transport,**result})
print(json.dumps({"cases":rows},indent=2))
