# Verify the modality advertised to a local Pi model

[Linger #2133](https://github.com/simplexai-labs/linger/issues/2133)
reports a BYOK text-only endpoint advertised with image input.
The current reviewed public main revision is
`15c0f6c078246d839bd737df97bf9660f7b52630`.
Its [BYOK capability method](https://github.com/simplexai-labs/linger/blob/15c0f6c078246d839bd737df97bf9660f7b52630/apps/computer/local-daemon/internal/localmodels/pi_capabilities.go#L230-L248)
sets Vision true, while the
[profile method](https://github.com/simplexai-labs/linger/blob/15c0f6c078246d839bd737df97bf9660f7b52630/apps/computer/local-daemon/internal/localmodels/pi_profile.go#L786-L793)
adds image to text when Vision is true.

This offline experiment compiles those two exact pinned upstream
Go methods inside a deliberately minimal harness. Unrelated
collaborators (reasoning, token limits and adapter metadata) are
typed stand-ins; we observe only the emitted Input field.
No actual server, provider, model credentials or Linger/Pi runtime
are invoked. The trusted modality intention is independently
specified for each invented model.

For 36 generated entries across three protocol labels, three
thinking-control settings and both text-only/vision intentions,
the 9 text-only BYOK entries advertise an extra image input.
The 9 intended vision BYOK entries match, and all 18 direct
managed-capability controls match. The latter calls the pure
profile method with an explicit Vision value; it is not a
claim that all managed Linger paths behave correctly.
This evidence narrows the static source mismatch, not a full
reproduction of session failure or the correct upstream fix.
Unconditionally disabling image would break the vision controls.

[Actual generated input roster and comparisons](pi-modality-observed.json).

## Check a local generated models.json without changing it

Specify your independently approved model identities and modality
inputs as JSON, for example:

```json
[{"provider":"localmodels-byok","id":"example-text-model","expected_input":["text"]}]
```

```sh
python -S -B pi_modality_receipt.py approved.json models.json --require-approved-sha256 APPROVED_PLAN_SHA256
```

The reader checks only the explicitly listed provider/model
identities and advertised input type sets. It reports missing
or extra types, missing entries or ambiguity, and does not print
other config data (including endpoint or key fields). It does not
infer the true model capability, contact the server, change the
config, remove attachments, or retry failed requests. Exit 0
matches, 1 differs, 2 means unavailable evidence. Input files
remain unchanged. Use only files you are authorized to read.
The separate [failed-turn history receipt](FAILED-TURN-RECEIPT.md)
addresses the history publication boundary, not model discovery.

## Replay the isolated native output

```sh
curl -fsSL https://raw.githubusercontent.com/simplexai-labs/linger/15c0f6c078246d839bd737df97bf9660f7b52630/apps/computer/local-daemon/internal/localmodels/pi_capabilities.go -o pi_capabilities.go
curl -fsSL https://raw.githubusercontent.com/simplexai-labs/linger/15c0f6c078246d839bd737df97bf9660f7b52630/apps/computer/local-daemon/internal/localmodels/pi_profile.go -o pi_profile.go
python -S -B pi_modality_native.py pi_capabilities.go pi_profile.go --go /path/to/go
python -S -B -m unittest test_pi_modality_receipt
```

The replay rejects wrong source hashes and compiles a temporary
harness using Go's standard library only with module fetching off.
