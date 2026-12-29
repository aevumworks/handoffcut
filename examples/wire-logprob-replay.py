"""Replay exact wire bytes against actual SDK helper results (offline)."""
import itertools,json,hashlib,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wire_logprob_receipt import review
import httpx2
from openai import OpenAI

def chunk(items,finish=False):
    choices=[]
    for i,j in items:
        # Repeated token is intentional. Distinct scores test exact ordering.
        token=chr(65+i)
        lp=dict(token=token,bytes=[ord(token)],logprob=-0.25*(j+1),top_logprobs=[])
        choices.append(dict(index=i,delta={} if finish else dict(role="assistant",content=token),
            finish_reason="stop" if finish else None,
            logprobs=None if finish else {"content":[lp]}))
    return "data: "+json.dumps(dict(id="chatcmpl-fixture",object="chat.completion.chunk",created=1,model="gpt-4o",choices=choices))+"\n\n"

def run(layout):
    raw="".join(chunk(g) for g in layout)+chunk([(0,0),(1,0),(2,0)],True)+"data: [DONE]\n\n"
    transport=httpx2.MockTransport(lambda req:httpx2.Response(200,headers={"content-type":"text/event-stream"},content=raw))
    with OpenAI(api_key="offline-fixture",base_url="https://fixture.invalid/v1",max_retries=0,http_client=httpx2.Client(transport=transport,trust_env=False)) as c:
        with c.chat.completions.stream(model="gpt-4o",n=3,logprobs=True,messages=[{"role":"user","content":"fixture"}]) as s:
            final=s.get_final_completion()
    projection=json.dumps({"choices":[{"index":choice.index,"content":[{"token":x.token,"bytes":x.bytes,"logprob":x.logprob} for x in choice.logprobs.content],"refusal":[]} for choice in final.choices]}).encode()
    receipt=review(raw.encode(),projection,3,hashlib.sha256(raw.encode()).hexdigest())
    return receipt["matches"], [x.message.content for x in final.choices]

# Ordered first appearances avoid SDK's separate nonconsecutive-index issue.
cases=[]
for layout in (
    [[(0,0),(1,0),(2,0)],[(0,1),(1,1),(2,1)]],
    [[(0,0)],[(1,0),(2,0)],[(0,1),(1,1),(2,1)]],
    [[(0,0),(1,0)],[(2,0)],[(0,1),(1,1),(2,1)]],
    [[(0,0)],[(1,0)],[(2,0)],[(0,1),(1,1),(2,1)]],
):
    for order in itertools.permutations(range(3)):
        g=layout[:-1]+[[(i,1)] for i in order]
        cases.append(g)
passed=0
for case in cases:
    actual,text=run(case)
    assert text==['AA','BB','CC'],text
    passed+=actual
assert passed==6 and len(cases)==24
print(json.dumps({'exact':passed,'mismatches':len(cases)-passed,'text_correct':len(cases),'network_requests':0}))
