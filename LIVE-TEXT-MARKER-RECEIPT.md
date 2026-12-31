# Tool-like transcription is not a structured call

[Google GenAI issue #3635](https://github.com/googleapis/python-genai/issues/3635)
reports a rare Live model behavior: a function-like marker appears in
output transcription, and no structured tool call is observed. The report
does not establish that it was spoken. This local diagnostic deliberately
does **not** parse arguments, reconstruct calls, dispatch a tool, retry a
request, or infer intent from transcription.

Provide one separately approved roster of declared ASCII identifier names,
and the caller's **one-turn** ordered projection of actual received events:
`output_fragment` (incremental output transcription text or null),
`structured_names` (function-call names or null if an event lacks a name),
`turn_complete` and `interrupted` booleans. Do not merge unrelated turns
or pass cumulative snapshots as incremental fragments. The documented
literal `call:name{` prefix is detected across fragment boundaries
only for declared names; a marker mentioned in ordinary prose can still
be flagged. Its presence is not evidence of tool intent or execution.
A matching named event elsewhere in the same turn also does not prove
association, successful execution, or that the text was spoken.

```json
{"declared_names":["demo_lookup"]}
```

```json
[{"output_fragment":"call:demo_lookup{invented}","structured_names":[],"turn_complete":false,"interrupted":false}]
```

```sh
python -S -B live_text_marker_receipt.py approved.json captured.json --plan-sha256 APPROVED_SHA256
python -S -B -m unittest test_live_text_marker_receipt
```

The report contains only counts and flags, never the arguments, raw
transcript or matched names. It is diagnostic: exit 0 means a valid
report was generated, not that a call happened or a turn succeeded;
exit 2 means evidence was unavailable. An unfinished capture is not a
confirmed timeout or model error. The roster is a diagnostic filter,
not an authorization policy. Collect actual live traces only within
your own approved environment and keep private content local.

In the actual Google GenAI 3.12.0 message-model classes, we parsed 486
invented JSON messages across 216 local single-turn cases: 27 split
positions × eight distinct routes. These include same-name structured
events, differently named or unnamed structured events, input-only
transcription, ordinary structured calls, interruption and two
text-only terminal states. All expected diagnostic distinctions held.
This is an offline projection control, **not** reproduction of the
reported model fault, an audio test or a live API call.

```sh
python -B live_text_marker_native.py
```

[Captured synthetic result](live-text-marker-observed.json).
