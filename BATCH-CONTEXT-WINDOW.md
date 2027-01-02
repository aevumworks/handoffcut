# Choose an explicit batch-stable context retention policy

[Google ADK #9140](https://github.com/google/adk-python/issues/9140)
reports that context filtering drops one invocation per later request
after the first batch. If the intended policy is batch-stable starts,
this can make the beginning of the retained history shift more often.

An opt-in local selector drops only complete invocation groups. With
N minimum retained invocations, B batch size and T current groups, it
drops `floor(max(0,T-N)/B)*B` groups from the beginning. Thus up to
N+B-1 invocations can remain, not exactly N. The caller must supply
the correct ordered group boundaries and decide whether this memory
budget is appropriate. No automatic grouping of arbitrary tool or
agent messages, system instruction removal, caching guarantee, or
model API calls. It returns references to items rather than mutating
their content.

```python
from batch_context_window import select_invocations
groups = [["q1","a1"], ["q2","call","result","a2"], ["q3"]]
contents = select_invocations(groups, keep=2, batch=3)
```

The separate read-only receipt checks the actual invocation ID roster
at every request against an independently approved, pinned plan.

```json
{"keep":2,"batch":3,"invocations":["a","b","c","d","e"]}
```

```sh
python -S -B batch_context_window.py approved.json observed.json --plan-sha256 APPROVED_DIGEST
```

The observed file is an ordered array of per-request ID arrays.
For this plan the final array should be `["d","e"]`. Exit 0 matches;
1 differs; 2 unavailable. It checks exact ordered membership, not
model content, cache hits, or token usage. Reports count every
mismatching turn and include up to 128 truncated examples.

## Actual offline ADK test

Actual Google ADK 2.17.1 plugin callbacks, 576 requests:
three keep values, four batch values, 24 turns each, plain text
and a profile with invented tool calls and responses. Compared to this
explicit stable-batch policy, native output differs on 218 requests.
The alternate selection matches independently repeated group removal
at every request, and selected full message contents match the
corresponding group suffix (including tool results). The original
history remains unchanged.

Across the same histories, native selection changes its retained start
470 times, versus 252 with the stable batch policy (~46% fewer).
The latter retains 1,902 invocation units vs 1,532 (~24% more);
this is a count, not measured token cost or actual cached tokens.
Batch size 1 gives identical behavior. These are local callbacks,
not live Gemini inference, network traffic or a claim about ADK's
intended semantics. [Actual records](batch-context-observed.json).

```sh
python -S -B -m unittest test_batch_context_window
python -m pip install google-adk==2.17.1 google-genai==3.12.0
python -B batch_context_native.py
```
