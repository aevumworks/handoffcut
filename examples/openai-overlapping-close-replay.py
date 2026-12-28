"""Native SDK close overlap under a controlled suspended mock transport."""
import asyncio
from contextlib import suppress
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shared_close import SharedClose
import httpx2
import openai

CHUNK = {"id": "fictional", "object": "chat.completion.chunk", "created": 1, "model": "fixture",
         "choices": [{"index": 0, "delta": {"content": "x"}, "finish_reason": None}]}
DATA = ("data: " + json.dumps(CHUNK) + "\n\n").encode()


class Held(httpx2.AsyncByteStream):
    def __init__(self):
        self.entered = asyncio.Event()
        self.gate = asyncio.Event()
        self.released = False
        self.calls = 0
        self.cancelled = 0

    async def __aiter__(self):
        yield DATA
        await asyncio.Event().wait()

    async def aclose(self):
        self.calls += 1
        self.entered.set()
        try:
            await self.gate.wait()
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        self.released = True


async def case(policy, cancel):
    h = Held()
    async def handler(req):
        if req.url.host != "fixture.invalid":
            raise RuntimeError("unexpected request")
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, stream=h)
    async with openai.AsyncOpenAI(api_key="offline", base_url="https://fixture.invalid/v1", max_retries=0,
                http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler), trust_env=False)) as client:
        s = await client.chat.completions.create(model="fixture", stream=True,
                messages=[{"role": "user", "content": "fictional"}])
        await s.__anext__()
        owner = SharedClose(s.close)
        async def shared():
            await owner.wait(2)
        closer = s.close if policy == "direct" else shared
        first = asyncio.create_task(closer())
        second = None
        try:
            await asyncio.wait_for(h.entered.wait(), 1)
            second_entered = asyncio.Event()
            async def wait_second():
                second_entered.set()
                await closer()
                return h.released
            second = asyncio.create_task(wait_second())
            await asyncio.wait_for(second_entered.wait(), 1)
            # Direct SDK close returns before the mock permits release. In
            # the shared-task control the second waiter must stay pending.
            await asyncio.sleep(0)
            second_early = second.done()
            result = {"policy": policy, "cancel_first_waiter": cancel,
                      "second_returned_before_release_gate": second_early,
                      "receiver_released_before_gate": h.released,
                      "response_closed_flag_before_gate": s.response.is_closed,
                      "close_attempts_before_gate": h.calls}
            if cancel:
                first.cancel()
                with suppress(asyncio.CancelledError):
                    await first
                result.update(receiver_after_first_cancel=h.released,
                              response_flag_after_first_cancel=s.response.is_closed)
            h.gate.set()
            if not cancel:
                await first
            second_observation = await asyncio.wait_for(second, 1)
            result["second_return_observed_release"] = second_observation
            if cancel and policy == "direct":
                # Explicit retained-owner recovery only, not automatic retry.
                await s.close()
            result.update(final_receiver_released=h.released, close_attempts=h.calls,
                          cancelled_transport_closes=h.cancelled)
            return result
        finally:
            h.gate.set()
            for task in (first, second):
                if task is not None and not task.done():
                    with suppress(Exception, asyncio.CancelledError):
                        await asyncio.wait_for(task, 2)
            if policy == "shared" and owner.status != "not_started":
                await owner.wait(2)
            await s.close()


async def run():
    rows = []
    for policy in ("direct", "shared"):
        for cancel in (False, True):
            for _ in range(4):
                r = await case(policy, cancel)
                if (r["second_returned_before_release_gate"] != (policy == "direct")
                        or r["second_return_observed_release"] != (policy == "shared")
                        or r["receiver_released_before_gate"] or not r["final_receiver_released"]
                        or r["close_attempts"] != (2 if cancel and policy == "direct" else 1)):
                    raise RuntimeError("unexpected native close lifecycle")
                rows.append(r)
    return {"sdk": openai.__version__, "httpx2": httpx2.__version__, "cases": rows,
            "premature_direct_returns": sum(r["second_returned_before_release_gate"] for r in rows)}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), sort_keys=True, indent=2))
