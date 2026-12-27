"""Mock-only replay of completed SDK argument events versus raw approved fragments."""
import asyncio
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

import httpx2
import openai

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tool_owner_receipt import digest, review
from tool_terminal_receipt import terminal_review

FRAGMENTS = [('{"query":"', "图", '"}'), ('{"query":"', "😀", '"}')]
EXPECTED = ["".join(parts) for parts in FRAGMENTS]
PLAN = {"choices": [0], "calls": [
    {"choice": 0, "tool": i, "id": f"call_{i}", "name": "lookup",
     "arguments_sha256": digest(args)} for i, args in enumerate(EXPECTED)
]}
TOOLS = [{"type": "function", "function": {"name": "lookup", "strict": True,
          "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                         "required": ["query"], "additionalProperties": False}}}]


def chunk(delta, finish=None):
    return {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
            "model": "fixture", "choices": [{"index": 0, "delta": delta,
                                              "finish_reason": finish}]}


def fixtures():
    for positions in combinations(range(1, 6), 2):
        order = tuple(0 if j in {0, *positions} else 1 for j in range(6))
        yield "".join(map(str, order)), [[i] for i in order]
    yield "batched-pairs", [[0, 1], [0, 1], [0, 1]]
    yield "grouped-boundary-pair", [[0], [0], [0, 1], [1], [1]]


def body(groups):
    used = [0, 0]
    chunks = [chunk({"role": "assistant"})]
    for group in groups:
        calls = []
        for index in group:
            i = used[index]
            call = {"index": index, "function": {"arguments": FRAGMENTS[index][i]}}
            if i == 0:
                call.update(id=f"call_{index}", type="function")
                call["function"]["name"] = "lookup"
            calls.append(call)
            used[index] += 1
        chunks.append(chunk({"tool_calls": calls}))
    assert used == [3, 3]
    chunks.append(chunk({}, "tool_calls"))
    return b"".join(("data: " + json.dumps(c, ensure_ascii=False) + "\n\n").encode("utf-8")
                    for c in chunks) + b"data: [DONE]\n\n"


class Sync(httpx2.SyncByteStream):
    def __init__(self, parts):
        self.parts = parts

    def __iter__(self):
        yield from self.parts


class Async(httpx2.AsyncByteStream):
    def __init__(self, parts):
        self.parts = parts

    async def __aiter__(self):
        for part in self.parts:
            yield part


def mock(parts, asynchronous=False):
    def handle(request):
        if request.url.host != "fixture.invalid" or request.url.path != "/v1/chat/completions":
            raise AssertionError("unexpected mock request")
        return httpx2.Response(200, headers={"content-type": "text/event-stream"},
                               stream=(Async if asynchronous else Sync)(parts))
    return httpx2.MockTransport(handle)


def project_raw(chunks):
    events = []
    for c in chunks:
        for choice in c.choices:
            for tool in choice.delta.tool_calls or []:
                events.append({"kind": "delta", "choice": choice.index, "tool": tool.index,
                               "id": tool.id, "name": tool.function.name,
                               "fragment": tool.function.arguments or ""})
            if choice.finish_reason is not None:
                events.append({"kind": "finish", "choice": choice.index, "reason": choice.finish_reason})
    return events


def raw_events(chunks):
    return review(PLAN, project_raw(chunks))["matched"]


def completion_summary(events, completion):
    done = [(e.index, e.name, e.arguments) for e in events
            if e.type == "tool_calls.function.arguments.done"]
    wanted = [(i, "lookup", text) for i, text in enumerate(EXPECTED)]
    final = [(int(c.id.removeprefix("call_")), c.function.name, c.function.arguments)
             for c in completion.choices[0].message.tool_calls]
    verified = terminal_review(PLAN, {
        "lifecycle": "iteration_returned",
        "raw": project_raw([e.chunk for e in events if e.type == "chunk"]),
        "done": [{"tool": i, "name": name, "arguments": args} for i, name, args in done],
    })
    expected_match = Counter(done) == Counter(wanted)
    if not verified["raw_owner"]["matched"] or verified["matched"] != expected_match:
        raise AssertionError("receipt disagrees with independently authored argument oracle")
    return {"completed": True, "done_matches": expected_match, "terminal_receipt": verified,
            "final_matches": Counter(final) == Counter(wanted),
            "finish_matches": completion.choices[0].finish_reason == "tool_calls",
            "done": [{"tool": i, "arg_sha256": digest(args), "complete": (i, name, args) in wanted}
                     for i, name, args in done]}


def sync(parts, kind):
    with httpx2.Client(transport=mock(parts), trust_env=False) as http:
        with openai.OpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                           http_client=http, max_retries=0) as client:
            args = {"model": "fixture", "messages": [{"role": "user", "content": "fixture"}]}
            if kind == "raw":
                with client.chat.completions.create(**args, stream=True) as stream:
                    return {"raw_owner_matches": raw_events(list(stream))}
            if kind == "strict":
                args["tools"] = TOOLS
            try:
                with client.chat.completions.stream(**args) as stream:
                    events = list(stream)
                    return completion_summary(events, stream.get_final_completion())
            except json.JSONDecodeError:
                return {"completed": False, "error": "JSONDecodeError"}


async def asynchronous(parts, kind):
    async with httpx2.AsyncClient(transport=mock(parts, True), trust_env=False) as http:
        async with openai.AsyncOpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                                      http_client=http, max_retries=0) as client:
            args = {"model": "fixture", "messages": [{"role": "user", "content": "fixture"}]}
            if kind == "raw":
                async with await client.chat.completions.create(**args, stream=True) as stream:
                    return {"raw_owner_matches": raw_events([e async for e in stream])}
            if kind == "strict":
                args["tools"] = TOOLS
            try:
                async with client.chat.completions.stream(**args) as stream:
                    events = [e async for e in stream]
                    return completion_summary(events, await stream.get_final_completion())
            except json.JSONDecodeError:
                return {"completed": False, "error": "JSONDecodeError"}


async def replay():
    cases = {}
    counts = Counter()
    for name, groups in fixtures():
        data = body(groups)
        entry = {}
        for kind in ("raw", "helper", "strict"):
            observed = []
            for n in (len(data), 1):
                parts = [data[i:i+n] for i in range(0, len(data), n)]
                observed.extend([sync(parts, kind), await asynchronous(parts, kind)])
            if observed != [observed[0]] * 4:
                raise AssertionError(f"sync/async or transport split disagreement: {name}, {kind}")
            result = observed[0]
            entry[kind] = result
            counts[kind + "_runs"] += 4
            counts[kind + "_matches"] += 4 * bool(result.get("raw_owner_matches", result.get("done_matches", False)))
            if kind != "raw":
                counts[kind + "_returned"] += 4 * result["completed"]
                counts[kind + "_final_matches"] += 4 * bool(result.get("final_matches"))
        cases[name] = entry
    if counts["raw_matches"] != counts["raw_runs"]:
        raise AssertionError("raw owner receipt rejected a generated fixture")
    return {"openai": openai.__version__, "httpx2": httpx2.__version__,
            "live_requests": 0, "counts": dict(counts), "cases": cases}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(replay()), sort_keys=True, indent=2))
