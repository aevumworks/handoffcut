# Audio choice handoff receipt

[openai-go #1259](https://github.com/openai/openai-go/issues/1259) concerns
the loss of audio data/identity and a late expiry chunk resetting a
completion's terminal reason. It is possible to have a complete-looking
stream and still lose the state needed to continue an audio conversation.
The reporter has proposed a patch; the experiment here is an independent
receiver check, not a competing upstream PR.

The local CLI compares an independently approved choice contract against
a settled observed choice snapshot. It is **not** a speech recognition
or playback test. For each unique numeric choice index, explicitly pin
the audio ID, continuation ID, terminal reason, expiry timestamp,
transcript UTF-8 SHA-256, decoded audio SHA-256 and byte count.
The observed JSON must contain the same metadata, plus
`transcript` and `audio_base64` instead of the three digest/size fields.
All data in the supplied controls are invented fixture bytes, not audio
recordings or credentials.

```sh
python -S -B examples/audio-choice-receipt.py approved.json observed.json --require-approved-sha256 APPROVED_PIN
python -S -B examples/audio-choice-checks.py
```

The checker is read-only, at most 8 MiB per JSON file, at most 128
choices, rejects duplicate keys/indices and invalid or noncanonical base64.
It reports mismatch counts per field, missing/extra choices and no raw
text or bytes. Exit 0 exact, 1 known mismatch, 2 evidence unavailable.
Order does not matter because choice identity is explicit. This only
checks the final declared contract; it does not infer ordering of chunks,
container format, audible output, server behavior, or whether an ID is
actually reusable with a provider.

## Actual newer Go SDK replay

The original issue tested v3.99.0. The included Go module isolates the
published v4.16.1 accumulator using real typed chunk deserialization
and `AddChunk`, not a live request. The native replay generates 44
histories by varying 11 split positions, one versus two interleaved
choices, and expiry in the terminal chunk versus a subsequent chunk.
Across 66 selected choices, all 66 lose the exact audio ID, transcript,
data, expiry and continuation ID in the accumulator; terminal reason
matches 33/33 without a late expiry and 0/33 with a late expiry. The
report is [here](go-audio-accumulator/observed-v4.json). The payload is
nine invented bytes per choice; split base64 concatenation is an
explicit fixture contract, not an assumption about all provider chunks.
This does not test a real network stream or multiple autonomous agents.

```sh
cd examples/go-audio-accumulator
go mod download
GOPROXY=off go run -mod=readonly .
```

The actual replay was run with Go 1.27.5 on Linux. Dependency downloads
are ordinary Go module downloads; the program itself does not use
authentication, HTTP, or external services.

## Offline assembly for an explicitly captured stream

For a bounded, already captured single stream, the independent
`audio-choice-assemble.py` tool reconstructs the selected choice
snapshots before applying the receipt. It accepts a UTF-8 NDJSON file
of raw ChatCompletionChunk-shaped events plus a separate final
`{"done":true}` record added by the caller **only after** observing
the actual stream completion. The user must pin that original capture
and specify all expected choice indices. Use raw events, not typed
SDK reserialization that may have already dropped fields.

```sh
python -S -B examples/audio-choice-assemble.py capture.ndjson --choice 0 --choice 1 --require-source-sha256 APPROVED_CAPTURE_PIN > local-observed.json
python -S -B examples/audio-choice-receipt.py approved.json local-observed.json --require-approved-sha256 APPROVED_CONTRACT_PIN
```

The assembler emits the observed payload locally; **do not publish this
output**, which may contain private text/audio. It assumes an explicit
contract where data fragments concatenate to one canonical base64
string per choice, and supports a late expiry-only update after
`stop` without clearing the reason. It refuses missing completion,
conflicting or reused audio identity, changed expiry, payload after
terminal reason, unsupported roles/tool/refusal/content fields,
unknown or duplicate choice indices, duplicate terminal reason and
invalid aggregate base64. Exit 2 means no output/unsupported evidence.
It does not infer a lost chunk, reconstruct absent speech, validate an
audio codec or prove actual server-side continuation. The independent
receipt is still required to check completeness and exact content.

```sh
python -S -B examples/audio-choice-assemble-checks.py
```

The test covers 66 synthetic histories (11 split points, one or two
choices, both choice orders and late/terminal expiry), 12 failure
controls and two actual CLI controls. All output is invented data;
no provider or live audio playback.

### Current source and multiple choices in a single chunk

A separate replay at exact upstream Go source
`71e293c5586d0795f7007dddbf339e4565099f08` exercises a new boundary:
one, two, or three choices **in one chunk**, ascending or descending
choice order, expiry in the terminal chunk or a later expiry-only chunk.
The fixture declares one exact transcript, three invented bytes, audio
ID, terminal reason, expiry and continuation ID for each choice. It also
deserializes an independent ordinary non-streamed completion as a control.
No model, API, real recording or network stream is used.

The actual Go 1.26.12 replay has 12 histories, 42 accepted chunks and
24 selected choices. Direct completion controls match the independent
audio-choice receipt 12/12. The accumulator matches none of 12 histories;
all 24 choices lose audio ID, transcript, data, expiry and continuation ID.
12/24 preserve terminal reason (those without a later expiry-only chunk).
This confirms the earlier v4.16.1 finding on the newer source and with
multi-choice chunks, not a new upstream issue or a general statement about
every provider's audio protocol.

```sh
# From the exact upstream SDK checkout, with public modules already downloaded:
GOTOOLCHAIN=local GOPROXY=off go run -mod=readonly /path/to/handoffcut/examples/go-audio-accumulator/current-main/main.go > captured.json
python -S -B /path/to/handoffcut/examples/go-audio-accumulator/current-main/review.py captured.json
```

The reviewer reuses the existing independent JSON choice contract. The
recorded aggregate is [observed.json](go-audio-accumulator/current-main/observed.json);
it compares only synthetic payload identities, not audible rendering or
actual continuation with a provider. CI compiles against the pinned SDK
source. No patch to the SDK is claimed.
