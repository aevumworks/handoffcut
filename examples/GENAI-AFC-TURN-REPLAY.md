# Automatic function continuation can change earlier conversation turns

Existing [googleapis/python-genai #3613](https://github.com/googleapis/python-genai/issues/3613)
reports reordering in the private t_contents helper. A maintainer has
reproduced that helper issue and another contributor is interested in
fixing it. This separate replay examines the public wire boundary
rather than filing a duplicate.

Actual google-genai 3.12.0 and HTTPX2 2.18.2, mock-only sync and async
Models.generate_content with a pure fictional function:
six input layouts, two representations (dict or validated Content),
two modes, 24 invocations and 48 captured HTTP requests.

* The first request matches the independently specified initial turns
  in all 24 invocations.
* Four of six dict layouts reorder or merge initial turns in the
  **second** request, after the automatic local tool call (8 of 12
  dict invocations across sync/async). Both still return the mock
  success result.
* Converting explicit complete content dictionaries to typed
  Content objects before the call preserves all six tested layouts
  in both modes, including the expected appended tool call/response.
  This is a narrow caller-side control, not an upstream patch.

Direct AFC through Models.generate_content is itself documented by
the SDK warning as not recommended; Chat.send_message is suggested.
This experiment does not establish Chat, streaming, or real-model
behavior, and executes no provider calls or paid API requests.
The mock's only function echoes a fictional value.

Independently compare the exact initial and expected appended turns
against two complete captured content arrays, preserving both array
order and turn boundaries. Full JSON objects are compared canonically,
including tool arguments; only digests, counts and first-difference
indexes are reported. Use settled bounded JSON files. A receipt
does not establish actual capture provenance or action authorization.

```sh
python -S -B turn_prefix_receipt.py approved.json observed.json --require-contract-sha256 PIN
```

Approved schema: `{"schema":"handoffcut.turn-prefix.v1","initial":[...],"continuation":[...]}`.
Observed schema: `{"requests":[[...],[...]]}`, each list containing exact
Gemini user/model role and parts objects. A matching receipt exits 0,
mismatch 1, invalid evidence 2.

```sh
python -m pip install google-genai==3.12.0 httpx2==2.18.2 google-auth==2.63.7 pydantic==2.14.4
python -B examples/genai-afc-turn-replay.py
python -S -B -m unittest test_turn_prefix_receipt
```

[Recorded actual mock-transport replay](genai-afc-turn-observed.json).
