"""Local HTTPX2 mock transport exercising raw-before-parse SDK gate."""
import json
from openai import OpenAI,__version__
import httpx2
from response_envelope_gate import request_once
from response_envelope_native import fixtures


def main():
    rows=[]
    for kind in ("chat","responses"):
        for name,status,raw,want in fixtures(kind):
            calls=[]
            def handler(request):
                if request.url.host!="local.invalid":
                    raise ValueError("unexpected host")
                calls.append(request.url.path)
                return httpx2.Response(status,content=raw,headers={"Content-Type":"application/json"})
            # Deliberately leave caller default retries at 2 to prove wrapper
            # sets zero for every mock call, including the HTTP error.
            with OpenAI(api_key="fictional-local",base_url="https://local.invalid/v1",
                        http_client=httpx2.Client(transport=httpx2.MockTransport(handler),trust_env=False)) as c:
                kwargs={"model":"fixture"}
                if kind=="chat":
                    kwargs["messages"]=[{"role":"user","content":"fixture"}]
                else:
                    kwargs["input"]="fixture"
                verdict,parsed=request_once(c,kind,**kwargs)
            if verdict["outcome"]!=want or (parsed is not None)!=(want=="content_envelope") or len(calls)!=1:
                raise ValueError(f"mock gate contract {kind}/{name}: {verdict}, {len(calls)}")
            if parsed is not None and getattr(parsed,"id",None)!="fixture":
                raise ValueError("parsed identity")
            rows.append(dict(kind=kind,case=name,parsed=parsed is not None,calls=len(calls),**verdict))
    print(json.dumps(dict(version=__version__,cases=rows),indent=2))


if __name__=="__main__":
    main()
