# Named scalar tool binding without synthetic factory keys

The [default-factory evidence](DEFAULT-FACTORY-RECEIPT.md) showed
that a decorator can advertise the correct optional argument yet pass
synthetic keys into the factory. This adapter uses the public
`pydantic_function_tool` binding and a dynamically created explicit
model with the callback's real argument names, so callers do not
need a duplicate handwritten model for this narrow profile.

```python
from pydantic import Field
from named_tool_binding import bind_named_tool

def label(title: str, display: str = Field(default_factory=lambda d: d["title"])):
    return display

tool = bind_named_tool(label)
assert tool({"title": "夜雨"}) == "夜雨"
```

Supported: trusted synchronous Python functions with 1–64
keyword-compatible parameters annotated directly as str, int, float
or bool; scalar defaults and named FieldInfo factories, no alias.
Explicit model forbids extras and validates defaults. Reject
positional-only, variadic, asynchronous, untyped, aliased or reserved
names rather than attempting a general decorator replacement.
Factories and handlers run locally with ordinary Pydantic semantics;
this is not a sandbox, API service or credentialed agent invocation.
No claim about arbitrary schemas, SDK versions or factory purity.

Actual OpenAI 3.77.0 / Pydantic 2.14.4: 54 valid tool invocations,
including empty Unicode titles, explicit overrides, chained defaults,
keyword-only caption and integer count; all match and call once.
Four invalid invocations reject before the handler. Five unsupported
function signatures reject before binding. Schema fields remain
title/display/caption/count and only title is required.

```sh
python -m pip install openai==3.77.0 pydantic==2.14.4
python -B named_tool_binding_native.py
```

Native capture is independently compared in CI. No endpoint is called.
