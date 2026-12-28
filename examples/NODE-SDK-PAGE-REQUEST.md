# All list items can arrive without every page's request ID

[OpenAI Node #3362](https://github.com/openai/openai-node/issues/3362)
describes the page-object request-ID distinction. The released
OpenAI Node 7.82.1 SDK was tested using an injected fictional fetch
transport only: three pages, five approved file IDs, one distinct
`x-request-id` per response. No credentials, hosted endpoint or model
calls are used.

Calling `withResponse()` on the first list promise yields that request's
ID. Iterating the page objects with `iterPages()` delivers all items in
order, but no public `_request_id` on these page objects. Subsequent page
promises are not exposed by this iterator. For this explicit cursor
endpoint, separate public list calls preserve the per-call header:

```js
let after = null;
do {
  const {data: page, request_id} = await client.files.list({
    limit: 2, ...(after === null ? {} : {after})
  }).withResponse();
  // Record the cursor, request_id, ordered item IDs, and hasNextPage().
  const ids = page.data.map(item => item.id);
  if (!page.hasNextPage()) break;
  if (!ids.length) throw Error("missing progress");
  after = ids.at(-1);
} while (true);
```

This is a provenance option, not an obligation to replace normal SDK
automatic pagination. In 5 native scenarios all five item IDs arrive
exactly: automatic (two page associations missing), explicitly captured
per page (pass), missing second header, repeated second header, and
swapped page associations. The last three are deliberately invented
faults, not observations of a live service. The explicit application
policy requires distinct nonempty request IDs in this one-run trace;
it is not a universal API promise about request IDs.

[Native observations](node-sdk-page-request-observed.json).

## Offline receipt

```sh
node page_request_receipt.mjs approved-ids.json transport-pages.json consumer-pages.json APPROVED_IDS_SHA256
```

The approved ID roster is an independently retained ordered JSON array
of unique strings. Transport pages come from independent receiver
observations and consumer pages from the application; each array row
is `{"after":null,"request_id":"req-1","has_more":true,"ids":["file-1"]}`.
The receipt checks exact ordered roster, cursor chain/terminal, nonempty
distinct per-page transport IDs and the consumer's exact association.
It does not authenticate headers, discover missing rows without an
independent roster, attest the server snapshot, or infer retries.
Bounded inputs only; exit 0 match, 1 mismatch, 2 invalid.

```sh
node --test test/page-request-receipt.test.mjs
# With installed openai@7.82.1:
node examples/node-sdk-page-request-replay.mjs
```
