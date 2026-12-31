# An output-limit exception does not prove an output-limit terminal

[OpenAI Python #4591](https://github.com/openai/openai-python/issues/4591)
requests typing support for a Responses object in the existing
length-limit exception. The author already supplied a candidate patch.
The SDK constructor's ability to retain an object is separate from
whether the actual response shows exhaustion of its output budget.

A read-only local diagnostic identifies explicit Chat Completion
choice indexes with `finish_reason: length`, and a Responses object
with both `status: incomplete` and `incomplete_details.reason:
max_output_tokens`. Content-filter and normal termination are
different observations; a Responses incomplete reason present with a
different status is marked contradictory. Missing/unknown reason
is unqualified. None of these observations authorizes a retry or
establishes the quality or completeness of any partial content.

Example independently captured projection (never include private output):

```json
{"kind":"responses","status":"incomplete","incomplete_reason":"max_output_tokens"}
```

For Chat Completion, retain every actual choice index and reason:

```json
{"kind":"chat","choices":[{"index":0,"finish_reason":"stop"},{"index":1,"finish_reason":"length"}]}
```

```sh
python -S -B budget_termination_receipt.py captured.json
python -S -B -m unittest test_budget_termination_receipt
```

Exit 0 means a diagnostic report was generated, not that an output was
complete or settled; exit 2 means invalid/unavailable evidence.
The helper does not authenticate who captured the status, inspect
content, raise the SDK exception, invoke a request, or suggest retrying.

In the actual OpenAI Python 3.76.1 model classes, we validated 25
invented two-choice Chat Completion objects and 18 Responses objects
covering six statuses and three incomplete-reason states. The runtime
exception constructor retained the object identity in all 43 cases,
including 33 cases that did not meet the explicit budget criterion.
Ten contradictory Responses combinations were detected. This does
not propose an upstream typing change or claim a real endpoint
returned those combinations; there were no network requests.

```sh
python -B budget_termination_native.py
```

[Recorded actual SDK constructor controls](budget-termination-observed.json).
