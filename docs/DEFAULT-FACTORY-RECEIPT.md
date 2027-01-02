# Local tool receipt: a declared optional argument is not a verified default

A tool schema may correctly mark an argument optional even when the eventual
default is incorrect. In particular, one-argument Pydantic factories can rely
on previously validated fields. Motivation: [OpenAI Python #4599](https://github.com/openai/openai-python/issues/4599).

We compare two public beta Agents binding forms using ordinary local text
callbacks: a decorated function and an explicit Pydantic argument model.
No OpenAI client, API key, network request, tool service or privileged action is
used. The synthetic sample uses original labels, explicit overrides, empty
titles, a constant default, one dependent default, a fallback lookup and a
chained default.

On **both OpenAI Python 3.76.1 and 3.77.0**, Pydantic 2.14.4:

| Per version | Decorated function | Explicit model |
|---|---:|---:|
| Valid scenarios, exact expected output and one handler invocation | 18/30 | 30/30 |
| Silent incorrect fallback | 3 | 0 |
| Factory key error before handler | 9 | 0 |
| Invalid missing-required controls rejected | 4/4 | 4/4 |

The receipt separately checks the declared property roster/order, required
roster, returned text or explicitly identified error, and local handler
invocation count. The expected result is derived independently from the
required title and supplied overrides, not from a tool's own schema. Constant
zero-argument default and direct override controls distinguish this case
from a general validation failure. The explicit-model control illustrates
the documented adapter form only, not an upstream fix.

Reproduce in an isolated Python 3.12 environment with
`pip install openai==3.77.0 pydantic==2.14.4` (or 3.76.1), then
`python -B examples/openai-default-factory-replay.py`. Dependency-free
receipt checks: `python -S -B -m unittest test_default_factory_receipt`.
This is a narrow text callback example, not a general schema validator or
claim about all Pydantic factories, SDK adapters, or actual model calls.

For a restricted named-callback adapter, see [Named scalar tool binding](NAMED-TOOL-BINDING.md).
