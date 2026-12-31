# Request serialization and response-parser selection

A pre-serialization property is not necessarily the encoded top-level field. This diagnostic independently checks whether a captured JSON request's top-level literal `stream: true` agrees with the observed parser mode. It does not replace the SDK's serialization observer.

On Node 24.24.0 / OpenAI Node 7.83.0, 10 ordinary synthetic request builds returned exact encoded JSON and the SDK's selected mode. All ten matched the independent JSON receipt. Two requests with an initially false enumerable root stream field selected true after serialization hooks ran. In one, a nested value's toJSON updated the root before the stream property was visited; reversing the property order kept the encoded value false. A root descriptor check by itself therefore cannot establish that the final value agrees. Boxed booleans, raw JSON, root hooks, getters, absent and nested-only fields were additional controls.

The motivation is the performance discussion in [OpenAI Node #3396](https://github.com/openai/openai-node/issues/3396). This is a semantic compatibility experiment, not a speed benchmark, optimization proposal, or observer bypass. No real request was sent; the configured fetch fails on any attempt. The SDK build method is internal and used only in this local diagnostic.

```sh
node --test serialized-stream-receipt.test.mjs
npm install --no-save --ignore-scripts openai@7.83.0
node serialized-stream-replay.mjs
```

The independent receipt expects ordinary JSON object text actually produced by the serializer, not arbitrary raw or duplicate-key JSON from an untrusted source. It does not validate the whole request schema or authorize network activity.
