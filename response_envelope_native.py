"""Local HTTPX2 mock only: status and body success are different contracts."""
import json
from openai import OpenAI,__version__
import httpx2
from response_envelope_receipt import classify

def encode(x):
    return json.dumps(x,separators=(",",":")).encode()

def fixtures(kind):
    chat=kind=="chat"
    ident={"id":"fixture","object":"chat.completion" if chat else "response"}
    normal=dict(ident,choices=[{"message":{"role":"assistant","content":"fixture"},"finish_reason":"stop","index":0}]) if chat else dict(ident,status="completed",output=[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"fixture","annotations":[]}]}],error=None)
    terminal=dict(ident,choices=[{"message":{"role":"assistant","content":"fixture"},"finish_reason":"length","index":0}]) if chat else dict(ident,status="failed",output=[],error={"code":"fixture","message":"fictional"})
    empty=dict(ident,choices=[]) if chat else dict(ident,status="completed",output=[],error=None)
    tool=dict(ident,choices=[{"message":{"role":"assistant","content":None,"tool_calls":[{"id":"fixture","type":"function","function":{"name":"fixture","arguments":"{}"}}]},"finish_reason":"tool_calls","index":0}]) if chat else dict(ident,status="completed",output=[{"type":"function_call","name":"fixture","arguments":"{}","call_id":"fixture","id":"fixture"}],error=None)
    return [
      ("empty_bytes",200,b"", "invalid_json"),
      ("whitespace",200,b"\n   ","invalid_json"),
      ("truncated",200,b'{"id":',"invalid_json"),
      ("envelope_error",200,encode({"error":{"message":"fictional","code":502}}),"provider_error"),
      ("empty_object",200,b"{}","invalid_envelope"),
      ("empty_list",200,b"[]","invalid_envelope"),
      ("http_error",429,encode({"error":{"message":"fictional"}}),"http_error"),
      ("success",200,encode(normal),"content_envelope"),
      ("terminal",200,encode(terminal),"terminal_incomplete" if chat else "terminal_failed"),
      ("empty_output",200,encode(empty),"empty_output"),
      ("tool",200,encode(tool),"tool_pending"),
    ]

def main():
    rows=[]
    for kind in ("chat","responses"):
        for name,status,raw,expected in fixtures(kind):
            calls=[]
            def handler(request):
                if request.url.host!="local.invalid":
                    raise ValueError("unexpected host")
                calls.append(request.url.path)
                return httpx2.Response(status,content=raw,headers={"Content-Type":"application/json"})
            with OpenAI(api_key="fictional-local",base_url="https://local.invalid/v1",
                        max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(handler),trust_env=False)) as c:
                try:
                    obj=(c.chat.completions.create(model="fixture",messages=[{"role":"user","content":"fixture"}])
                         if kind=="chat" else c.responses.create(model="fixture",input="fixture"))
                    sdk="returned"
                    ident=bool(getattr(obj,"id",None))
                    output=getattr(obj,"choices" if kind=="chat" else "output",None)
                    count=None if output is None else len(output)
                except Exception as exc:
                    sdk=type(exc).__name__;ident=False;count=None
            result=classify(status,raw,kind)
            if result["outcome"]!=expected or len(calls)!=1:
                raise ValueError("fixture contract")
            rows.append(dict(kind=kind,case=name,sdk=sdk,has_id=ident,output_count=count,calls=len(calls),**result))
    print(json.dumps(dict(version=__version__,cases=rows),indent=2))


if __name__=="__main__":
    main()
