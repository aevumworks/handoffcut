# First-request and selected action receipt

A queue can finish with all messages consumed even though the first tool call was based on older text. A correct first request alone also does not prove the selected action's raw arguments are what a reviewer approved.

```sh
python -S -B first_action_receipt.py examples/first-action-approved.json examples/first-action-observed.json --require-contract-sha256 4ecb3a0f6dcce6412f8fa3494bf81444a988d967bea1ae0dd0d89fb9be50422a
python -S -B examples/try-first-action.py
```

The fictional contract declares an operation, request, call and tool name, the exact ordered selected user messages, and an independently retained SHA-256 of the approved **raw JSON argument string**. The capture explicitly identifies the same scope, its selected messages, raw arguments and whether the capture is complete. The approved contract's bytes must match an independently retained pin; do not regenerate that pin from an untrusted candidate. Capture completeness is asserted by the observer, not established by this tool.

Exit 0 means all selected fields and declared coverage agree. Exit 1 flags any changed field or incomplete coverage. Exit 2 means invalid shape, duplicate JSON key, out-of-budget data or an unpinned contract. Raw argument bytes are intentionally literal (equivalent reordered or reformatted JSON is different). The nested value must be a bounded JSON object. The output contains booleans, selected counts and hashes, not message text, raw values or identity strings.

The 12-command quickstart includes late/missing and duplicate correction, wrong argument value/type, equivalent reformatting, wrong request/call/tool, incomplete capture, wrong pin and duplicate argument keys. It uses the standard library, no model or provider, and does not edit the inputs. An exact match does **not** authorize dispatch, replay, or another external action; the application must independently control authorization and the scope/time of the observed request.

The [actual SDK session correction study](AGENTS-SESSION-CORRECTION-CUT.md) uses the same receipt in a fictional local effect wrapper. It captures the actual ScriptedModel responder's selected input and call fields, compares them against the independent fixture contract, and separately checks the parsed tool argument. Local operation/request IDs are fixture labels, not actual provider identities. No remote authority or causal completeness is established.
