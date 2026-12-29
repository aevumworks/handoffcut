# A successful JSON edit request is not the approved reference plan

[OpenAI Python #4578](https://github.com/openai/openai-python/issues/4578)
documents that the Python SDK currently tries to extract direct-valued
mask and markup objects as uploads, before JSON transport. A documented
workaround in that discussion is to pass the reference in `extra_body`.
Even then, the outgoing image order and overlay declaration need their
own acceptance check: extra fields can replace caller-supplied values.

CPython 3.12.16, openai 3.76.1 and httpx2 2.18.2. The offline replay calls
the actual SDK sync/async image-edit methods on fictional references and
a mock transport. An audit hook refuses socket connections and DNS. The
mock returns a fixed fictional reply; no image retrieval, generation,
provider validation, actual account data or paid API use.

| Construction (each tested sync and async) | SDK requests | Scoped reference receipt |
| --- | ---: | --- |
| Plain ordered references | 2 | match |
| Direct reference-valued mask or markup | 0 | no request, mismatch |
| Independent mask or markup in extra body | 4 | match |
| Both overlays | 2 | unsupported declaration |
| Reversed or replaced images in extra body | 4 | wrong order/identity |
| Explicit null mask or two selectors in one mask | 4 | unsupported declaration |

20 SDK calls in all, 16 captured requests and 6 matching approved plans.
The result illustrates the difference between transport success and
literal intent. It does not establish how the service would handle any
of these requests or propose a competing upstream binding PR.

## Verify a captured request without an API call

Example approved contract:

```json
{
  "schema":"handoffcut.image-edit-references.v1",
  "references":{
    "images":[{"file_id":"file-original"},{"image_url":"https://example.invalid/second.png"}],
    "mask":{"file_id":"file-mask"}
  }
}
```

The capture is a list of independently observed JSON request records,
each containing exact `content_type` and parsed `body`, e.g.
`[{"content_type":"application/json","body":{"images":[{"file_id":"file-original"},{"image_url":"https://example.invalid/second.png"}],"mask":{"file_id":"file-mask"}}}]`.
Capture source and complete observation scope must be trusted. No
network is involved in the verifier. Its independently pinned contract
contains exact ordered literal references and optional single overlay.

```sh
python -S -B image_edit_reference_receipt.py approved.json observed.json \
  --require-contract-sha256 APPROVED_SHA256
```

Exit 0 = exactly one JSON request with matching scoped references;
1 = mismatch or absent/ambiguous request; 2 = unavailable contract or
capture. One literal `file_id` or HTTPS `image_url` per reference;
mask and markup together, explicit null, and legacy upload are outside
this deliberately narrow contract. It does not resolve URLs, validate
file ownership, inspect the image or mask, verify other request fields,
attest complete provider schema conformance, or authorize dispatch.
No reference values appear in the receipt.

```sh
python -m pip install openai==3.76.1 httpx2==2.18.2
python -B examples/openai-image-edit-references/replay.py
python -S -B -m unittest test_image_edit_reference_receipt -v
```

[Native observed receipt](observed.json).
