# A worker error can lose its identity while crossing a process boundary

[OpenAI Python issue #2629](https://github.com/openai/openai-python/issues/2629)
reports SDK exceptions failing to reconstruct during serialization.
A [later comment](https://github.com/openai/openai-python/issues/2629#issuecomment-8002174136)
already observed a broken ProcessPoolExecutor with a rate-limit error.
This independent replay extends that observation to a finite error
classification experiment, not an SDK patch or a new upstream report.

With an isolated environment containing `openai==3.76.1` (and its
ordinary dependencies) and Python 3.12, run:

```sh
python examples/python-worker-error-replay.py
node cli.mjs audit examples/python-worker-error-cases.json
node cli.mjs audit examples/python-worker-error-cases.json poolUsable
node cli.mjs audit examples/python-worker-error-cases.json workerType
```

The optional Python replay constructs synthetic SDK exceptions and
runs them in a real spawned ProcessPoolExecutor. No SDK client,
actual API request, credential, private data or model is involved.
Each of eight trials uses a fresh pool of one process and probes it
with a harmless second task. The raw worker raises the exception;
the other worker catches it and returns a deliberately bounded
primitive diagnostic record.

Observed on CPython 3.12.16 and SDK 3.76.1 (HTTPX2), with the
standard local process-pool transport:

| Worker error | Raw parent observation | Raw pool usable? | Primitive record | Record pool usable? |
| --- | --- | --- | --- | --- |
| APITimeoutError | BrokenProcessPool | no | APITimeoutError / no HTTP status | yes |
| AuthenticationError | BrokenProcessPool | no | AuthenticationError / 401 | yes |
| RateLimitError | BrokenProcessPool | no | RateLimitError / 429 | yes |
| ValueError | ValueError | yes | ValueError / no HTTP status | yes |

The [actual observations](observed-python-worker-errors.json) and
the [finite classification fixture](python-worker-error-cases.json)
are saved independently. On these four cases the best deterministic
classification from the raw parent error is 2/4. Adding whether the
pool survived still gives 2/4: three distinct SDK errors all break
the pool. Adding the preserved worker class gives 4/4. The status
field also happens to suffice with the raw observation in this
particular fixture; that is not a universal claim about error kinds.

The diagnostic record is not a reconstructed exception or a
general-purpose serializer. It includes only a declared error class,
an optional HTTP status and the explicit worker-error outcome.
It intentionally excludes message, body, request, response, headers,
traceback and credentials. The caller must still inspect and handle
the outcome rather than interpreting a successful future as successful
work. It cannot settle a remote effect, grant retry permission or
infer production error frequencies. Never load pickled data from
untrusted sources; this test uses only its own ordinary local worker
objects. The optional SDK runtime is not installed by the default
Node tests, which verify the recorded fixture and classification.
