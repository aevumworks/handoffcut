# A requested long poll interval may become a one-millisecond timer

[OpenAI Node #3373](https://github.com/openai/openai-node/issues/3373) describes explicit timeout overflow and proposes a fallback. This independent replay expands it across the actual public Assistants run, vector-store file, and vector-store file-batch polling helpers using OpenAI Node 7.82.1 and Node 24. Injected fetch only, two fictional GET responses maximum per call. No live polling or paid API.

Seven interval/hint cases × three public helpers × baseline or local fallback wrapper = 42 actual helper invocations and 75 mock requests. The test observes SDK abortable polling timers through a temporary test-local global timer wrapper that still calls Node's actual timer implementation; the recorded internal Node _idleTimeout is an implementation observation, not a public API contract. Timers at the valid maximum or default 5000 ms are cancelled immediately via AbortController after registration, not waited out. The runtime overflow warning is suppressed only for this controlled replay.

| Caller option | Native scheduled wait | Header | Local wrapper wait |
| --- | ---: | --- | ---: |
| Infinity, max+1, 30 days; 7 ms server hint | 1 ms | explicit invalid value | 7 ms; omit custom header |
| Infinity; no server hint | 1 ms | Infinity | default 5000 ms; omit header |
| 2,147,483,647 ms | 2,147,483,647 ms | same | unchanged; abort |
| Explicit 0 | 1 ms | 0 | unchanged |
| NaN, 7 ms server hint | 7 ms | NaN | unchanged in this proposed scope |

The guarded variant is a narrowly tested **caller-side** fallback wrapper applying the reporter's proposed policy; no change to the SDK. Fallback avoids overflow but does not preserve a requested 30-day delay; an application requiring that delay must choose a separate policy. The receipt distinguishes explicit zero from overflow, records forwarded overflow, and never authorizes polling, retries or live requests. No exact elapsed-time or provider traffic claim, no duplicate PR or issue.

```sh
node --disable-warning=TimeoutOverflowWarning examples/openai-poll-interval-replay.mjs
node --test test/poll-interval-receipt.test.mjs
```

[Observed native mock results](openai-poll-interval-observed.json).
