# Session-load errors need independent outcome classification

[Gemini CLI #31186](https://github.com/google-gemini/gemini-cli/issues/31186)
reports a generic internal error for a missing session. Its pinned source
[d27a931](https://github.com/google-gemini/gemini-cli/blob/d27a9316881a8e3d9d63bdfc8576422b0cd0a9d1/packages/cli/src/acp/acpSessionManager.ts#L242)
passes selector errors through. We tested the actual ACP TypeScript SDK
0.16.1 with an entirely fictional in-process agent over NDJSON streams,
not Gemini CLI itself. [ACP overview](https://agentclientprotocol.com/protocol/v1/overview)
defines result/error envelopes.

Six selected calls capture the actual wire response IDs and codes checked
against the SDK client result. A generic missing-fixture exception becomes
internal error (-32603), whereas the explicit resource-not-found response
is -32002. An unrelated synthetic read failure must remain internal, not
be converted broadly into a missing-resource answer. Two of the six
differ from their independently specified outcome. Invalid parameters
(-32602) and successful result controls agree. This does not establish
that a real missing-session condition can be distinguished from storage
or parsing failures by the current Gemini selector; do not blindly
convert every failure or automatically retry.

```sh
python -S -B acp_session_outcome_receipt.py examples/acp-session-outcome-plan.json examples/acp-session-outcome-observed.json --require-plan-sha256 e7b8b9fcb8e4ed070d348f75c41f369e70b64f56a61f3c8602ccfb20fdf3fac8
python -O -S -B -m unittest test_acp_session_outcome_receipt -v
```

The receipt accepts already-admitted selected response projections
(`{"responses":[{"id":1,"code":-32002}]}`; code zero denotes result,
not a JSON-RPC error code). It checks exact IDs and categories against a
pinned plan; missing, extra and changed results differ. Exit 0 = selected
comparison matched; 1 = difference; 2 = invalid or unsupported evidence.
It does not validate full wire messages, establish provenance, authorize
retry, touch actual sessions, or call a model. Native replay:
`node examples/acp-session-outcome-replay.mjs /path/to/sdk/dist/acp.js`
with SDK 0.16.1 and Zod 4.1.12. [Native capture](acp-session-outcome-observed.json).
