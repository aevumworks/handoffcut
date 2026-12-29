# Schema-valid function references can select a different identity

[OpenAI Node #3385](https://github.com/openai/openai-node/issues/3385)
reports function definitions being sent in reference positions. Its
reporter already reproduced the declaration issue. This separate local
study checks **approved identity and operation**, even when a reference
has the allowed shape.

The published [function reference shape](https://github.com/openai/openai-openapi/blob/62d7cac5fbb5ed2cc44ebe113812ed4b490a18a4/openapi.yaml#L90076-L90093)
has type, name, optional namespace, and no additional fields. We restrict
the local receipt to function references in `tools.remove` and
`tools.add[].reference` only. Other kinds of tool or addition definitions
are not assessed; this is not a full OpenAPI validator. The independently
reviewed local update additionally pins exact operation, namespace
presence/spelling, name, and order within each operation.

Actual Node SDK 7.82.1 stable and beta Responses calls (13 cases each)
send all 26 supplied tool updates unchanged to an injected fixture
fetch. No network, service behavior, tool execution, or real key.
The fictional approved update removes `alpha.lookup` and adds
`beta.lookup` by reference.

| Observed tool update | Bounded function-reference shape | Approved roster |
| --- | --- | --- |
| Exact | yes | yes |
| Namespace omitted, switched, or name changed | yes | no |
| Add/remove swapped | yes | no |
| Extra definition fields | no | no |
| Explicit null namespace | no | no |
| Duplicate, missing or extra reference | yes | no |
| Explicitly approved unqualified reference | yes | yes |
| Reordered approved remove list | yes | no (ordered policy) |
| Object field order alone changed | yes | yes |

Across both endpoints, six exact controls match, sixteen
structurally valid substitutions or roster changes do not, and four
unsupported shapes do not. A missing namespace has never been assumed
to resolve to a default namespace or to be equivalent to every tool
with that name; this receipt says nothing about real provider resolution.

## Reproduce and use

In an isolated checkout:

```sh
npm install --no-save --ignore-scripts openai@7.82.1
node examples/openai-function-reference-replay.mjs
python -S -B -m unittest test_function_reference_receipt -v
```

The second command sends actual SDK requests only to injected fetch and
runs the independent Python receipt. The third requires no SDK and
checks all [recorded captures](openai-function-reference-observed.json).

For your own already captured tool-update object, specify a separate
approved reference-only object, retain its original SHA-256, and run:

```sh
python -S -B function_reference_receipt.py approval.json observed.json \
  --require-approval-sha256 INDEPENDENTLY_APPROVED_SHA256
```

It reads the two JSON inputs, refuses duplicate JSON members, bounds
size and roster, preserves exact identity without normalizing text,
and outputs only counts and verdicts (not names or arguments).
Exit 0 exact, 1 observed mismatch/unsupported, 2 approved evidence
unavailable. Even a matching receipt does not authorize dispatch,
prove provenance, validate a definition, or change a remote tool
configuration. No upstream PR or issue was created by this replay.
