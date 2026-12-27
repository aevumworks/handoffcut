"""Actual OpenAI Python public raw/helper API, synthetic offline chunk layouts."""
import asyncio
import argparse
import hashlib
import json
from pathlib import Path
import sys
import openai
import httpx2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from logprob_sequence_receipt import assess

def choice(i,token=None,score=-0.5,channel="content",finish=None):
    record={"token":token,"bytes":list(token.encode("utf-8")) if token is not None else None,"logprob":score,"top_logprobs":[]}
    return {"index":i,"delta":({"role":"assistant"} if token is None and finish is None else
                               {} if finish else {channel:token}),
            "finish_reason":finish,"logprobs":{channel:[record]} if token is not None else None}

def raw_body(groups):
    return ("".join("data: "+json.dumps({"id":"fixture","object":"chat.completion.chunk",
                 "created":1,"model":"fixture","choices":g})+"\n\n" for g in groups)+"data: [DONE]\n\n").encode()

def fixtures():
    end=[choice(i,finish="stop") for i in range(3)]
    a,b,c=choice(0,"A",-0.8),choice(1,"B",-0.5),choice(2,"C",-0.2)
    # Legitimate repetitions are intentionally identical token and score.
    return {
        "together":[[a,b,c],end],
        "later_pair_same_chunk":[[a],[b,c],end],
        "later_pair_separate_chunks":[[a],[b],[c],end],
        "role_first":[[choice(i) for i in range(3)],[a],[b],[c],end],
        "legitimate_repeat":[[a,b,c],[b],end],
        "late_refusal":[[a],[choice(1,"no",-0.5,"refusal"),c],end],
    }

def empty():
    return {i:{"index":i,"content":[],"refusal":[]} for i in range(3)}
def entry(seq):
    return [{"token":r.token,"bytes":r.bytes,"logprob":r.logprob} for r in seq or []]
def add(result,chunk):
    for c in chunk.choices:
        if c.logprobs is not None:
            for kind in ("content","refusal"):
                result[c.index][kind].extend(entry(getattr(c.logprobs,kind,None)))
def final(result):
    out=empty()
    for c in result.choices:
        if c.logprobs:
            for kind in ("content","refusal"):out[c.index][kind]=entry(getattr(c.logprobs,kind,None))
    return out
def pack(obj):
    return json.dumps({"choices":[obj[i] for i in sorted(obj)]},sort_keys=True).encode()
def summarize(a,b):
    raw,obs=pack(a),pack(b)
    receipt=assess(raw,obs,hashlib.sha256(raw).hexdigest())
    sums=lambda d:[round(sum(x["logprob"] for ch in ("content","refusal") for x in d[i][ch]),6) for i in sorted(d)]
    return {"matches":receipt["matches"],"raw_counts":[sum(len(a[i][k]) for k in ("content","refusal")) for i in sorted(a)],
            "final_counts":[sum(len(b[i][k]) for k in ("content","refusal")) for i in sorted(b)],
            "raw_score_sums":sums(a),"final_score_sums":sums(b)}
ARGS={"model":"fixture","n":3,"logprobs":True,"messages":[{"role":"user","content":"fictional"}]}

def sync(raw):
    with openai.OpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,
         http_client=httpx2.Client(transport=httpx2.MockTransport(lambda req:httpx2.Response(200,headers={"content-type":"text/event-stream"},content=raw)))) as cli:
        a=empty()
        with cli.chat.completions.create(**ARGS,stream=True) as st:
            for chunk in st:add(a,chunk)
        with cli.chat.completions.stream(**ARGS) as st:b=final(st.get_final_completion())
    return summarize(a,b)

async def asynchronous(raw):
    async def serve(req):return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=raw)
    async with openai.AsyncOpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,
         http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve))) as cli:
        a=empty()
        async with await cli.chat.completions.create(**ARGS,stream=True) as st:
            async for chunk in st:add(a,chunk)
        async with cli.chat.completions.stream(**ARGS) as st:b=final(await st.get_final_completion())
    return summarize(a,b)

async def main(candidate=False):
    cases={}
    for label,groups in fixtures().items():
        raw=raw_body(groups)
        s=sync(raw);a=await asynchronous(raw)
        assert a==s,(label,s,a)
        assert s["matches"]==(candidate or label in ("together","role_first","legitimate_repeat")),(label,s)
        cases[label]=s
    assert cases["later_pair_same_chunk"]["raw_score_sums"][1]>cases["later_pair_same_chunk"]["raw_score_sums"][0]
    pair=cases["later_pair_same_chunk"]
    if candidate:
        assert pair["final_score_sums"]==pair["raw_score_sums"]
    else:
        assert pair["final_score_sums"][1]<pair["final_score_sums"][0]
    assert cases["legitimate_repeat"]["raw_counts"][1]==cases["legitimate_repeat"]["final_counts"][1]==2
    print(json.dumps({"sdk":openai.__version__,"actual_mock_calls":24,"cases":cases,"network_requests":0},sort_keys=True))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-candidate",action="store_true",help="require all layouts to match in the isolated candidate test")
    asyncio.run(main(parser.parse_args().expect_candidate))
