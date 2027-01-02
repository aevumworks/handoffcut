# Guarded JSON projection of parsed output models

The [native comparison](OPENAI-OUTPUT-REUSE.md) shows that generic model dumps can carry SDK-local parsed fields and an extra async_ alias. When persisting an output for later reuse, an independently retained original raw output list gives a way to check a narrow projection rather than assuming a model_dump matches it.

For a bounded list of message (output text/refusal parts) and function-call objects, project(approved,dump) copies the dump, removes parsed only at the output-text part and parsed_arguments only on a function-call item. It normalizes async_ only when the independently approved raw field exists; two aliases must agree exactly, including JSON kind, or it refuses. It then checks entire ordered output equality against the original raw list. It never searches arbitrary nested objects or text/argument strings for these field names. It does not restore missing fields, discard unknown extras, silently merge conflicting fields, or accept raw reserved-field ambiguity. A true original raw response is needed for this contract. Do not derive it from the generic dump.

```sh
python -S -B openai_output_projection.py openai-projection-demo/approved.json openai-projection-demo/dump.json --sha256 014b1a0522b98fe7d51b600c0e1cfeb534b2c10341a6561530f942c0bc38a7e4
```

CLI is a read-only acceptance receipt (0 accepted, 2 refused), not a serializer for Decimal values. The function returns the checked projection of the supplied dump; caller handles later application-owned storage and requests. For runtime SDK models use exclude_unset=True with by_alias=True; supported non-alias dumps are checked as well. Neither static type-checking nor provider acceptance is guaranteed.

Actual openai 3.76.1 and 3.77.0 with HTTP mock + network audit: 18 fictional parse responses per release vary absent/null/final phase, absent/empty logprobs, absent/true/false async. Both alias dump conventions per fixture, 72 follow-up request captures; each checked projection matched the independently supplied raw fixture exactly, including literal strings containing the same reserved names. No real model, provider, or tool was called. Seven offline tests cover conflicting aliases/kinds, explicit null loss, text change, unknown extras, raw reserved field and reordered output.
