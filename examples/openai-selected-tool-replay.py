"""Actual mock SDK: unscoped helper done events do not identify a selected choice."""
import asyncio
import json
from pathlib import Path
import sys

import openai
import httpx2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tool_owner_receipt import digest
from selected_tool_receipt import selected_review

ARGS = '{"query":"图😀"}'
PLAN = {"choices": [0, 1], "calls": [
    {"choice": i, "tool": 0, "id": f"call_{i}", "name": "lookup",
     "arguments_sha256": digest(ARGS)} for i in (0, 1)
]}
CONTRACT = {"selected_choice": 0, "plan": PLAN}


def chunk(choice, delta, finish=None):
    return {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
            "model": "fixture", "choices": [{"index": choice, "delta": delta,
                                              "finish_reason": finish}]}


def start(choice, ident):
    return chunk(choice, {"role": "assistant", "tool_calls": [
        {"index": 0, "id": ident, "type": "function",
         "function": {"name": "lookup", "arguments": ARGS[:7]}}]})


def end_args(choice):
    return chunk(choice, {"tool_calls": [{"index": 0, "function": {"arguments": ARGS[7:]}}]})


def finish(choice, reason="tool_calls"):
    return chunk(choice, {}, reason)


def wire(order, ids=("call_0", "call_1"), late=False, wrong_finish=False):
    chunks = [start(0, ids[0]), start(1, ids[1]), end_args(0), end_args(1)]
    chunks.extend(finish(i, "length" if wrong_finish and i == 0 else "tool_calls") for i in order)
    if late:
        chunks.append(chunk(0, {"tool_calls": [{"index": 0, "function": {"arguments": " "}}]}))
    return b"".join(("data: " + json.dumps(c, ensure_ascii=False) + "\n\n").encode("utf-8")
                    for c in chunks) + b"data: [DONE]\n\n"


CASES = {
    "both_selected_first": wire([0, 1]),
    "both_sibling_first": wire([1, 0]),
    "selected_only_finished": wire([0]),
    "sibling_only_finished": wire([1]),
    "swapped_call_ids": wire([0, 1], ("call_1", "call_0")),
    "duplicate_call_ids": wire([0, 1], ("call_0", "call_0")),
    "selected_wrong_finish": wire([0, 1], wrong_finish=True),
    "selected_late_fragment": wire([0, 1], late=True),
}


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
        assert request.url.host == "fixture.invalid" and json.loads(request.content)["n"] == 2
        return httpx2.Response(200, headers={"content-type": "text/event-stream"},
                               stream=(Async if asynchronous else Sync)(parts))
    return httpx2.MockTransport(handle)


def observe(events):
    raw = []
    done = []
    for event in events:
        if event.type == "tool_calls.function.arguments.done":
            done.append([event.index, event.name, digest(event.arguments)])
        if event.type != "chunk":
            continue
        for choice in event.chunk.choices:
            for t in choice.delta.tool_calls or []:
                raw.append({"kind": "delta", "choice": choice.index, "tool": t.index,
                            "id": t.id, "name": t.function.name, "fragment": t.function.arguments or ""})
            if choice.finish_reason is not None:
                raw.append({"kind": "finish", "choice": choice.index,
                            "reason": choice.finish_reason})
    report = selected_review(CONTRACT, {"lifecycle": "iteration_returned", "raw": raw})
    return {"done_projection_sha256": digest(json.dumps(done, separators=(",", ":"))),
            "done_count": len(done), "finished_choices": [e["choice"] for e in raw if e["kind"] == "finish"],
            "selected_receipt": report}


def sync(parts):
    with httpx2.Client(transport=mock(parts), trust_env=False) as http:
        with openai.OpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                           http_client=http, max_retries=0) as client:
            with client.chat.completions.stream(model="fixture", messages=[], n=2) as stream:
                return observe(list(stream))


async def asynchronous(parts):
    async with httpx2.AsyncClient(transport=mock(parts, True), trust_env=False) as http:
        async with openai.AsyncOpenAI(api_key="fictional-offline", base_url="https://fixture.invalid/v1",
                                      http_client=http, max_retries=0) as client:
            async with client.chat.completions.stream(model="fixture", messages=[], n=2) as stream:
                return observe([e async for e in stream])


async def main():
    results = {}
    expected = {
        "both_selected_first": (True, True),
        "both_sibling_first": (True, True),
        "selected_only_finished": (True, False),
        "sibling_only_finished": (False, False),
        "swapped_call_ids": (False, False),
        "duplicate_call_ids": (False, False),
        "selected_wrong_finish": (False, False),
        "selected_late_fragment": (False, False),
    }
    for name, data in CASES.items():
        observed = []
        for n in (len(data), 1):
            parts = [data[i:i+n] for i in range(0, len(data), n)]
            observed.extend([sync(parts), await asynchronous(parts)])
        assert observed == [observed[0]] * 4, name
        results[name] = observed[0]
        receipt = observed[0]["selected_receipt"]
        assert (receipt["selected_matches"], receipt["whole_stream_matches"]) == expected[name], name
    for left, right in [
        ("both_selected_first", "both_sibling_first"),
        ("selected_only_finished", "sibling_only_finished"),
        ("both_selected_first", "swapped_call_ids"),
        ("both_selected_first", "duplicate_call_ids"),
    ]:
        assert results[left]["done_projection_sha256"] == results[right]["done_projection_sha256"]
    return {"openai": openai.__version__, "httpx2": httpx2.__version__,
            "mock_runs": 4 * len(CASES), "live_requests": 0, "cases": results}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(main()), indent=2, sort_keys=True))
