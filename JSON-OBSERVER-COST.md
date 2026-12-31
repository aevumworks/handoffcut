# Measure actual local JSON request encoder observation cost

The [SDK #3396 performance discussion](https://github.com/openai/openai-node/issues/3396)
motivates an independent measure of the installed OpenAI Node 7.83.0
internal FallbackEncoder. No client or network is used. The test alone
registers a no-op observer, counts each actual callback and completion,
checks identical encoded bytes, then disposes the observer. The
unobserved route is a measurement control, not a proposed way to
disable required SDK response-parser selection.

Local Node 24.24.0, synthetic plain data, five alternating batches of
30 encoder calls per route:

| Items | Bytes | Observed callbacks per call | Unobserved median ms | Observed median ms |
|---|---:|---:|---:|---:|
| 16 | 12,206 | 132 | 0.0415 | 0.1416 |
| 128 | 97,635 | 1,028 | 0.3365 | 0.5180 |
| 512 | 391,395 | 4,100 | 2.4115 | 2.8817 |

The callback counts scale with all visited properties and array values,
not just the stream field. Timings vary by runtime and workload and are
not a production performance guarantee. The separate
[serialized-stream receipt](SERIALIZED-STREAM-RECEIPT.md) establishes why
changing observation based on a root descriptor alone would not preserve
serialization semantics for all inputs. This is not a patch or workaround.

```sh
npm install --no-save --ignore-scripts openai@7.83.0
node json_observer_cost_replay.mjs
python -S -B -m unittest test_json_observer_cost
```

The script reads the local installed package's distributed internal
module directly for this non-network diagnostic. Hosted CI checks
exact output digests and callback counts; elapsed time is not a gate.
