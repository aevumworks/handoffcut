# A stream failure can hide answer tokens already received

The public [Antigravity Python SDK issue #314](https://github.com/google-antigravity/antigravity-sdk-python/issues/314)
reports that its streaming example drains the thoughts cursor before
reading the answer cursor. On a normal stream that waits to display
text until EOF. We tested an additional boundary: what if a stream
fails after delivering text?

## Real local package, invented gated events

Python 3.12.16 with published `google-antigravity==0.1.24`; the real
`ChatResponse`, `Text`, and `Thought` classes are exercised without
constructing an Agent or making any model or service request. The
synthetic Thought marker is invented, not actual model reasoning.
The stream yields a thought marker and answer A, stops at a local
event gate, yields B after release, then ends or raises an invented
error.

| Display method | Termination | Answer before gate opens | Answer displayed in total | Failure reported |
|---|---|---|---|---|
| Sequential thought then text | EOF | none | A, B | no |
| Sequential thought then text | error | none | none | yes |
| Single raw chunk loop | EOF | A | A, B | no |
| Single raw chunk loop | error | A | A, B (partial, failed) | yes |

Two actual executions produced identical result lines. The sequential
render path on the deliberate error never reaches its answer loop;
this is display behavior, not proof that the SDK buffer lost text.
The raw loop preserves partial display and explicitly reports the
failure; it does not claim that the incomplete answer is successful
or safe to retry. The example intentionally does not display raw
reasoning; it records an invented marker as a control. It does not
measure live model latency, task execution, multi-agent scheduling,
or terminal UI performance.

## Reproduce

Install `google-antigravity==0.1.24` in an isolated Python environment
and run the following entirely offline replay. The script imports
the public response types only.

```python
"""Offline gated synthetic chunks using real Antigravity ChatResponse."""
import asyncio
import json
from importlib.metadata import version
from google.antigravity.types import ChatResponse, Text, Thought


async def case(mode, fail):
    ready, release = asyncio.Event(), asyncio.Event()
    trace=[]
    async def source():
        yield Thought(step_index=0,text="synthetic thought")
        yield Text(step_index=0,text="A")
        ready.set()
        await release.wait()
        yield Text(step_index=1,text="B")
        trace.append("FAIL" if fail else "EOF")
        if fail:
            raise RuntimeError("synthetic stream failure")
    response=ChatResponse(source(),conversation=None)

    async def thoughts():
        async for _ in response.thoughts:
            trace.append("thought")
    async def answer():
        async for t in response:
            trace.append(t)
    async def render():
        try:
            if mode=="sequential":
                await thoughts()
                await answer()
            elif mode=="unified":
                async for chunk in response.chunks:
                    if isinstance(chunk,Text):
                        trace.append(chunk.text)
                    elif isinstance(chunk,Thought):
                        trace.append("thought")
            else:
                await asyncio.gather(thoughts(),answer())
        except RuntimeError:
            trace.append("reported-failure")
    task=asyncio.create_task(render())
    await asyncio.wait_for(ready.wait(),5)
    # Multiple cursors may be scheduled after the producer reaches its gate.
    for _ in range(5):
        await asyncio.sleep(0)
    before=list(trace)
    release.set()
    await asyncio.wait_for(task,5)
    displayed=[entry for entry in trace if entry in ("A","B")]
    if mode=="sequential":
        assert "A" not in before
        assert displayed==([] if fail else ["A","B"])
    else:
        assert "A" in before and displayed==["A","B"],(mode,before,trace)
    assert ("reported-failure" in trace)==fail
    print(json.dumps({"mode":mode,"failure":fail,"before_release":before,
                      "displayed_answer":displayed,"trace":trace}))


async def main():
    print(json.dumps({"sdk":version("google-antigravity")}))
    for mode in ("sequential","unified"):
        for fail in (False,True):
            await case(mode,fail)


if __name__=="__main__":
    asyncio.run(main())
```
