"""Local HTTP mock only; compare explicit Content boundaries with helper pre-conversion."""
import json
import httpx
from google import genai
from google.genai import types,_transformers
from gemini_content_boundary import adapt,accept

def model(text):
    return {"role":"model","parts":[{"text":text}]}
def user(text):
    return {"role":"user","parts":[{"text":text}]}
def function(name):
    return types.Part.from_function_call(name=name,args={"value":1})

CASES=[
 ["first",model("mid"),"second"],
 ["first",user("mid"),"second"],
 [model("start"),"first",model("mid"),"second"],
 ["first",model("m1"),model("m2"),"second"],
 ["first",model("mid"),"second",user("u2"),"third"],
 [function("local_fixture"),user("mid"),"second"],
 [types.Part(text="first"),model("mid"),types.Part(text="second")],
 [model("start"),"first",user("end")],
]

def txt(role,text):
    return dict(role=role,parts=[dict(text=text)])

def u(text): return txt("user",text)
def m(text): return txt("model",text)

EXPECTED=[
 [u("first"),m("mid"),u("second")],
 [u("first"),u("mid"),u("second")],
 [m("start"),u("first"),m("mid"),u("second")],
 [u("first"),m("m1"),m("m2"),u("second")],
 [u("first"),m("mid"),u("second"),u("u2"),u("third")],
 [dict(role="model",parts=[dict(functionCall=dict(name="local_fixture",args={"value":1}))]),u("mid"),u("second")],
 [u("first"),m("mid"),u("second")],
 [m("start"),u("first"),u("end")],
]

def typed(items):
    return adapt(items)

def run():
    captures=[]
    def handler(req):
        if req.url.host!="local.invalid":
            raise ValueError("unexpected host")
        captures.append(json.loads(req.content)["contents"])
        return httpx.Response(200,json={"candidates":[{"content":{"role":"model","parts":[{"text":"fixture"}]},"finishReason":"STOP"}]})
    options=types.HttpOptions(base_url="https://local.invalid",httpx_client=httpx.Client(transport=httpx.MockTransport(handler),trust_env=False),httpx_async_client=httpx.AsyncClient(transport=httpx.MockTransport(handler),trust_env=False))
    rows=[]
    with genai.Client(api_key="fictional-local-only",http_options=options) as client:
        for i,items in enumerate(CASES):
            for route,value in (("typed",typed(items)),("raw",items),("helper_raw",_transformers.t_contents(items)),("helper_typed",_transformers.t_contents(typed(items)))):
                before=len(captures)
                response=client.models.generate_content(model="fixture-model",contents=value)
                if response.text!="fixture" or len(captures)!=before+1:
                    raise ValueError("fixture transport")
                matched=accept(EXPECTED[i],captures[-1])["matched"]
                if matched!=(route!="helper_raw"):
                    raise ValueError(f"wire boundary mismatch for route {route}")
                rows.append(dict(case=i,route=route,contents=captures[-1]))
    return dict(version=genai.__version__,cases=rows)

if __name__=="__main__":
    data=run()
    print(json.dumps(data,ensure_ascii=True,indent=2))
