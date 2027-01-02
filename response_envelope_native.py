"""Local HTTPX2 mock only: status and body success are different contracts."""
import json
from openai import OpenAI,__version__
import httpx2
from response_envelope_receipt import classify

from response_envelope_fixtures import fixtures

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
