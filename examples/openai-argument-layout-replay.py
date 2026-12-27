"""Native mock-only experiment: valid tool arguments can depend on SSE delta layout."""
import asyncio
import hashlib
import itertools
import json
from collections import Counter

import httpx2
import openai
from pydantic import BaseModel


class Lookup(BaseModel):
    query: str


def make_tool(typed):
    if typed:
        return openai.pydantic_function_tool(Lookup, name="lookup")
    return {"type": "function", "function": {"name": "lookup", "strict": True,
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                           "required": ["query"], "additionalProperties": False}}}


def wire(parts, role_first):
    def chunk(delta, finish=None):
        return {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
                "model": "fixture", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    chunks = [chunk({"role": "assistant"})] if role_first else []
    for i, part in enumerate(parts):
        call = {"index": 0, "function": {"arguments": part}}
        if i == 0:
            call.update(id="call_fixture", type="function")
            call["function"]["name"] = "lookup"
        delta = {"tool_calls": [call]}
        if i == 0 and not role_first:
            delta["role"] = "assistant"
        chunks.append(chunk(delta))
    chunks.append(chunk({}, "tool_calls"))
    return "".join("data: " + json.dumps(c, ensure_ascii=False) + "\n\n" for c in chunks) + "data: [DONE]\n\n"


def transport(parts, role_first):
    def handle(req):
        assert req.url.host == "fixture.invalid" and req.url.path == "/v1/chat/completions"
        return httpx2.Response(200, text=wire(parts, role_first), headers={"content-type": "text/event-stream"})
    return httpx2.MockTransport(handle)


def verify(completion, events, parts, typed):
    call = completion.choices[0].message.tool_calls[0]
    assert call.id == "call_fixture" and call.function.name == "lookup"
    assert call.function.arguments == "".join(parts)
    assert call.function.parsed_arguments == (Lookup(query="é") if typed else {"query": "é"})
    done = [event for event in events if event.type == "tool_calls.function.arguments.done"]
    assert len(done) == 1 and done[0].arguments == "".join(parts)
    assert completion.choices[0].finish_reason == "tool_calls"


def sync_run(parts, role_first, typed):
    with httpx2.Client(transport=transport(parts, role_first), trust_env=False) as http:
        with openai.OpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                           http_client=http, max_retries=0) as client:
            with client.chat.completions.stream(model="fixture", messages=[], tools=[make_tool(typed)]) as stream:
                events = list(stream)
                verify(stream.get_final_completion(), events, parts, typed)


async def async_run(parts, role_first, typed):
    async with httpx2.AsyncClient(transport=transport(parts, role_first), trust_env=False) as http:
        async with openai.AsyncOpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                                      http_client=http, max_retries=0) as client:
            async with client.chat.completions.stream(model="fixture", messages=[], tools=[make_tool(typed)]) as stream:
                events = [event async for event in stream]
                verify(await stream.get_final_completion(), events, parts, typed)


async def replay():
    assert openai.__version__ == "3.76.1"
    prefixes = {"none": "", "space": " ", "tab": "\t", "CR": "\r", "LF": "\n", "mixed": " \r\n\t"}
    results = []
    for label, prefix in prefixes.items():
        expected = prefix + '{"query":"é"}'
        assert json.loads(expected) == {"query": "é"}
        cases = {"split": [p for p in [prefix, '{"query":', '"é"}'] if p], "fused": [expected]}
        for (layout, parts), role_first, typed, async_mode in itertools.product(cases.items(), [False, True], [False, True], [False, True]):
            try:
                if async_mode:
                    await async_run(parts, role_first, typed)
                else:
                    sync_run(parts, role_first, typed)
                observed = "parsed_and_terminal"
            except ValueError as exc:
                if "EOF while parsing a value" not in str(exc):
                    raise
                observed = "partial_json_eof"
            want = "partial_json_eof" if role_first and prefix and layout == "split" else "parsed_and_terminal"
            assert observed == want, (label, layout, role_first, typed, async_mode, observed)
            results.append({"prefix": label, "layout": layout, "role_first": role_first,
                            "typed": typed, "async": async_mode,
                            "argument_sha256": hashlib.sha256(expected.encode()).hexdigest(),
                            "observed": observed})
    return {"sdk": openai.__version__, "httpx2": httpx2.__version__, "cases": results,
            "counts": dict(Counter(x["observed"] for x in results))}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(replay()), indent=2, sort_keys=True))
