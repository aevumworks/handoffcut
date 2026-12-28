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
The initial experiment does not establish Chat, streaming, or real-model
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


## Expand to actual streaming and a source-scoped candidate

The existing reporter suggested flushing accumulated adjacent parts before
appending the explicit dict Content. The candidate replay verifies the
exact installed `t_contents` function source SHA-256
`0ec4c3f579ef2e4f2afe51cef9fc9eaf2333ec629219b12518c4c2c1587d735d`
and adds exactly that one call in the dict branch. It uses a private
in-process replacement only; the installed SDK and upstream are not edited.

Six layouts × JSON/SSE transport × sync/async × three variants
(original dict, original explicitly typed, candidate dict) yield
72 public invocations, 144 mocked HTTP requests. All initial requests
match. Original dict has **16/24 continuation mismatches**;
original typed and candidate dict match all 24 cases each, with exact
ordered wire receipt equality. The basic original 24-invocation study
still independently replays. The installed SDK's 29 supplied
`test_t_contents.py` unit tests pass both before and after the isolated
candidate, using pytest 8.4.2 and no integration conftest.

```sh
python -B examples/genai-afc-stream-candidate.py
python -m pip install pytest==8.4.2
python -B examples/genai-afc-stream-candidate.py --upstream-unit
```

[Recorded expanded native replay](genai-afc-stream-candidate-observed.json).
Mock SSE tests use one response event per request (not a latency,
fragmentation or actual speech-stream test). Chat, arbitrary inputs,
real model responses, provider-side state and live APIs remain outside
the demonstrated scope. No duplicate upstream PR.

## Try the receipt without installing an SDK

From the development source, run:

```sh
python -S -B examples/try-turn-prefix.py
```

Ten invented CLI cases exercise exact matching, benign object-key
reordering, merged/reordered conversation turns, wrong tool argument
type, changed/missing tool result, wrong initial request, wrong
approval pin and duplicate JSON keys. Expected return codes:
`0,0,1,1,1,1,1,1,2,2`. All inputs remain unchanged; nothing is
sent or dispatched, and no network or provider SDK is used.
[Recorded CLI verdicts](try-turn-prefix-observed.json). This is a
local receipt introduction rather than a substitute for the separate
actual mock-transport replay and candidate checks.
