# Measure cancellation across CJS and ESM module copies

[OpenAI Node issue #3383](https://github.com/openai/openai-node/issues/3383)
describes provider cancellation classification across module copies.
This fixture independently tests the published 7.82.1 npm package on
Node 24, using public Vertex and Bedrock bearer-token providers,
fictional token callbacks and injected in-memory fetch. It does not
claim the open issue is fixed or change either SDK or provider.

32 actual calls: two providers, four client/provider module-format
combinations and four outcomes (already cancelled, cancel during
credential resolution, unrelated provider failure, success). Six
synthetic observer controls test lookalike name, wrong cause, cause
accessor, un-aborted signal, incomplete capture and observed dispatch.

| Actual outcomes | Client copy `instanceof` | Known-class + exact signal cause |
| --- | ---: | ---: |
| 16 cancellations, no mock fetch | 8 recognized | 16 correlated |
| 8 unrelated provider failures | 0 recognized | 0 correlated |
| 8 successful calls | 0 recognized | 0 correlated |

The exact reason is preserved in the 16 cancellations. Both module
copies are explicitly loaded by the trusted fixture; the helper
does not broaden matching to error names or arbitrary brands.
A cause getter is not executed. Neither error classification nor
zero observed dispatch independently proves the absence of a remote
effect; the caller must establish complete and correctly scoped
transport capture. If capture is incomplete or dispatch is observed,
the local classification states that explicitly.

This is a cooperative local adapter observation, **not a security
boundary** against crafted/proxied errors or untrusted constructors.
Do not pass arbitrary classes from an untrusted source. The helper
never changes the exception, authorizes retry, cancels remotely, or
declares a provider outcome. It only reports facts of its admitted
local context. No credentials or external network calls.

```sh
npm install --no-save --ignore-scripts openai@7.82.1
node examples/openai-provider-cancellation-identity.cjs
node --test test/cancellation-identity-receipt.test.mjs
```

The replay saves no exception message, tokens, input, credential,
or cause value. See [observed outcomes](openai-provider-cancellation-identity-observed.json).
