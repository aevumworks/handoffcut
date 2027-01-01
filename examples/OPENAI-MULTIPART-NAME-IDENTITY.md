# File name identity is independent of transmitted bytes

Matching file bytes does not prove that an independently assigned upload
name survived an encoding boundary. Actual OpenAI 3.76.1 / httpx2 2.18.4
sync and async clients were tested with **in-memory MockTransport only**,
a dummy destination, and eight invented distinct JSONL payloads. The
local standard-library MIME receiver observed one filename change and
two source occurrences converging to the same filename in each mode.
Every digest and declared media type matched. This is an observed
transport/receiver representation, not a security claim or evidence of a
provider's remote storage or filename handling.

An explicit frozen-batch mapping from stable source occurrence IDs to
unique ASCII wire aliases, such as `batch-000001.jsonl`, avoids relying
on name decoding. `compile_aliases(source)` produces a deterministic
local mapping of original names, digests, types and wire aliases for the
approved roster. Keep that mapping separately; assigning IDs after
receipt or changing the roster can change the mapping. It does not
perform an upload. All 16 actual alias control calls returned individually
correct names, digests and MIME types.

```sh
python -S multipart_name_receipt.py examples/multipart-name-demo/alias-plan.json examples/multipart-name-demo/alias-observed.json --plan-sha256 c3a1157c3959647bd6a144095461e7ebf318fe17f458c85f1e0887e956b4ea20
```

The receiver evidence must be keyed by independently tracked request
occurrence, not by a potentially colliding filename. The receipt checks
names, SHA-256 digests, media types, missing/unexpected IDs and duplicate
received names. It reports IDs and field names only, not filenames or
payloads. The source mapping can be sensitive: keep it local. Exit 0
matches, 1 differs, 2 invalid/unavailable evidence. The contract is
limited to explicit JSONL filename identities; it does not guess remote
decoding, sanitize arbitrary filenames, replay requests, or verify
upload authorization.

Reproduce offline with `python -B examples/multipart_name_native.py`
from the repository root with the pinned versions and repository on
PYTHONPATH. No real account, API key, network call, or user data is used.
