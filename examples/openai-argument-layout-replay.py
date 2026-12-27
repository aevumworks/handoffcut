"""Native mock-only experiment: valid tool arguments can depend on SSE delta layout."""
import asyncio
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path
import sys

import httpx2
import openai
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tool_owner_receipt import digest, review, unique, reject_constant


class Lookup(BaseModel):
    query: str


def make_tool(typed):
    if typed:
        return openai.pydantic_function_tool(Lookup, name="lookup")
    return {"type": "function", "function": {"name": "lookup", "strict": True,
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                           "required": ["query"], "additionalProperties": False}}}


def wire(parts, role_first, *, finish="tool_calls", call_id="call_fixture"):
    def chunk(delta, finish=None):
        return {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
                "model": "fixture", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    chunks = [chunk({"role": "assistant"})] if role_first else []
    for i, part in enumerate(parts):
        call = {"index": 0, "function": {"arguments": part}}
        if i == 0:
            call.update(id=call_id, type="function")
            call["function"]["name"] = "lookup"
        delta = {"tool_calls": [call]}
        if i == 0 and not role_first:
            delta["role"] = "assistant"
        chunks.append(chunk(delta))
    if finish is not None:
        chunks.append(chunk({}, finish))
    return "".join("data: " + json.dumps(c, ensure_ascii=False) + "\n\n" for c in chunks) + "data: [DONE]\n\n"


def transport(parts, role_first, **options):
    def handle(req):
        assert req.url.host == "fixture.invalid" and req.url.path == "/v1/chat/completions"
        return httpx2.Response(200, text=wire(parts, role_first, **options), headers={"content-type": "text/event-stream"})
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


def project(chunks):
    events = []
    for chunk in chunks:
        for choice in chunk.choices:
            for call in choice.delta.tool_calls or []:
                events.append({"kind": "delta", "choice": choice.index, "tool": call.index,
                               "id": call.id, "name": call.function.name,
                               "fragment": call.function.arguments or ""})
            if choice.finish_reason is not None:
                events.append({"kind": "finish", "choice": choice.index, "reason": choice.finish_reason})
    return events


def raw_receipt(chunks, approved):
    events = project(chunks)
    wanted = {"choices": [0], "calls": [{"choice": 0, "tool": 0, "id": "call_fixture",
                                        "name": "lookup", "arguments_sha256": digest(approved)}]}
    ownership = review(wanted, events)
    fragments = [e["fragment"] for e in events if e["kind"] == "delta"]
    try:
        args = json.loads("".join(fragments), object_pairs_hook=unique, parse_constant=reject_constant)
        # Specific fixture contract, not a general JSON Schema validator.
        valid = type(args) is dict and set(args) == {"query"} and type(args["query"]) is str
    except (ValueError, TypeError):
        valid = False
    return {"accepted": ownership["matched"] and valid,
            "owner_and_finish": ownership["matched"], "fixture_schema": valid,
            "problems": ownership["problems"]}


def raw_sync(parts, role_first, typed, approved, **options):
    with httpx2.Client(transport=transport(parts, role_first, **options), trust_env=False) as http:
        with openai.OpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                           http_client=http, max_retries=0) as client:
            with client.chat.completions.create(model="fixture", messages=[], tools=[make_tool(typed)], stream=True) as stream:
                return raw_receipt(list(stream), approved)


async def raw_async(parts, role_first, typed, approved, **options):
    async with httpx2.AsyncClient(transport=transport(parts, role_first, **options), trust_env=False) as http:
        async with openai.AsyncOpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                                      http_client=http, max_retries=0) as client:
            async with await client.chat.completions.create(model="fixture", messages=[], tools=[make_tool(typed)], stream=True) as stream:
                return raw_receipt([chunk async for chunk in stream], approved)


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
            if async_mode:
                raw = await raw_async(parts, role_first, typed, expected)
            else:
                raw = raw_sync(parts, role_first, typed, expected)
            assert raw == {"accepted": True, "owner_and_finish": True, "fixture_schema": True, "problems": {}}
            results.append({"raw_receipt": raw["accepted"], "prefix": label, "layout": layout, "role_first": role_first,
                            "typed": typed, "async": async_mode,
                            "argument_sha256": hashlib.sha256(expected.encode()).hexdigest(),
                            "observed": observed})
    approved = ' {"query":"é"}'
    controls = {}
    for name, parts, options in [
        ("missing_finish", [approved], {"finish": None}),
        ("wrong_finish", [approved], {"finish": "length"}),
        ("wrong_owner", [approved], {"call_id": "call_other"}),
        ("wrong_value", [' {"query":"other"}'], {}),
        ("invalid_shape", [' {"query":1}'], {}),
        ("duplicate_key", [' {"query":"é","query":"é"}'], {}),
    ]:
        sync = raw_sync(parts, True, True, approved, **options)
        async_result = await raw_async(parts, True, True, approved, **options)
        assert sync == async_result and not sync["accepted"]
        controls[name] = sync
    return {"sdk": openai.__version__, "httpx2": httpx2.__version__, "cases": results,
            "counts": dict(Counter(x["observed"] for x in results)),
            "raw_receipt_accepts": sum(x["raw_receipt"] for x in results), "negative_controls": controls}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(replay()), indent=2, sort_keys=True))
