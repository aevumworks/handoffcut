# Do not let partial streamed arguments trigger an automatic local call

[Google GenAI SDK issue #3603](https://github.com/googleapis/python-genai/issues/3603)
describes incompatible chat streaming and automatic function calling (AFC).
The real SDK 3.12.0 was exercised through its sync and async chat classes with
in-process mocked model streams. There are no real model requests or external
tools. The synthetic callable only appends a label to a local list.

When a streamed argument arrives in three chunks, the unguarded async chat
calls that synthetic function three times with its default argument and commits
three function responses to history. The unguarded sync path sends a model
request but executes no tool and raises no error. With the independently
projected preflight, both incompatible paths reject before the first mocked
model request and no local callable is invoked.

Across 28 native scenarios (guarded/baseline, sync/async, disabled AFC, zero
remote-call budget, complete arguments, and effective per-message overrides),
the 24 compatible controls retained the same request/dispatch/history counts.
The four incompatible baseline/guarded cases differ as intended.

## Explicit preflight before a new chat stream

```python
from chat_stream_preflight import review
effective = {
    "streamed_arguments": True,
    "afc_disabled": False,
    "max_remote_calls": None,
    "local_callable_tools": True,
}
assert not review(effective)["matched"]
```

The caller must project the **effective per-message** config, not a stale
chat default. Explicit disable or nonpositive remote-call limit removes
this selected AFC conflict. A missing or wrong-typed field is refused.
The projection deliberately does not resolve all SDK tool types, infer
configuration precedence, assemble partial arguments, authorize execution,
or implement a tool dispatcher.

```sh
python -S -B chat_stream_preflight.py effective.json --require-config-sha256 APPROVED_SHA256
```

Exit 0: no selected conflict; 1: selected conflict; 2: unavailable/invalid
evidence. Even exit 0 never authorizes a tool invocation.
Use explicit local approval and complete arguments before effects.

Replay (no model API): install google-genai 3.12.0, then run
`python -B examples/gemini-chat-stream-preflight-replay.py`.
Eight combinations of booleans and five remote-call limits are tested
independently without dependencies. The SDK replay blocks socket connections
and DNS resolution with an audit hook, and all model streams are mocked.

## Avoid reusing an already-checked mutable message config

A preflight applied to an earlier config is not a guarantee for subsequent
dispatch. In eight real SDK mocked chat trials, toggling the original
`disable` flag or increasing its zero remote-call budget after preflight
caused six unintended default-argument calls across two unguarded async
trials. A detached, checked copy retained the earlier safe settings and
executed no local functions in either case.

For a narrowly scoped caller-owned explicit SDK message config with an
ordinary Python-function roster:

```python
from examples.gemini_chat_config_snapshot import prepare
safe_config, receipt = prepare(effective_sdk_message_config)
# Use safe_config as the explicit per-message config; do not mutate or
# share it, reuse an earlier receipt, or fall back to the chat default.
```

The adapter rejects other explicit fields, mixed/tool declaration objects,
callable instances, absent configuration and the incompatible combination.
It deep-copies the approved container, preserves ordinary function identity,
and checks the resulting copy, not the original mutable object. It is not a
general SDK config wrapper, an atomic concurrent snapshot of a writer-owned
object, or proof of function purity. Caller must have exclusive ownership
while preparing the config and separately authorize any actual tool.
No request is sent by the helper.

Native replay:
`python -B -m examples.gemini_chat_config_snapshot_replay`.
