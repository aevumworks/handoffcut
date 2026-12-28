# Closing an outer async generator does not prove connection release

Public [openai-python issue #4567](https://github.com/openai/openai-python/issues/4567)
reports an abandoned async stream holding a connection until cyclic
garbage collection, and supplies an upstream candidate patch. This
independent replay does not apply that patch or submit competing work.

Run in an isolated Python 3.12 environment:

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2 pydantic==2.14.4
python -B examples/openai-async-stream-release-replay.py
```

The actual SDK sends requests exclusively to a temporary loopback HTTP/1.1
server that reads the full request and supplies a fictional SSE chunk.
The connection pool has a single slot. The first stream is either
abandoned after reading a chunk, explicitly closed, closed through its
context manager, or consumed through the terminal frame. The receiver
independently counts accepted requests and observes the first socket
closing. A weak reference records whether the original SDK object
remains alive. Cyclic GC is temporarily disabled to make the control
repeatable; it is restored afterwards.

| First stream | First socket closed before probe | Probe before GC | Probe after GC |
| --- | --- | --- | --- |
| Outer wrapper closed only | No | PoolTimeout | OK |
| Wrapper enters SDK async context | Yes | OK | OK |
| Explicit SDK close | Yes | OK | OK |
| Terminal frame consumed | Yes | OK | OK |

The first request yields the same fictional content for every case.
The abandoned outer wrapper closes normally, yet the server sees only
one accepted request before GC, versus two with each positive control.
Three repeated runs reproduced identical observations in the isolated
local environment. The workaround keeps the actual stream inside the
wrapper's context rather than depending on disposal timing:

```python
async def tokens(client, **request):
    stream = await client.chat.completions.create(**request, stream=True)
    async with stream:
        async for chunk in stream:
            yield chunk
```

A consumer must still close or exhaust its own wrapper. This narrow
test is not a claim about production timing, every HTTP transport,
default pool saturation, or an upstream fix. It does not send any
request to a hosted API, use credentials, or measure tokens.
