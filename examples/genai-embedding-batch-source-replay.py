"""Native Gemini embedding-batch request source/row admission, offline mock only."""
import asyncio
import hashlib
import json
import warnings
import httpx2
from google import genai
from google.genai import types

warnings.filterwarnings("ignore", message=r"batches\.create_embeddings\(\) is experimental", category=Warning)
FILE = {"file_name": "files/approved"}
INLINE = {"requests": {"requests": [
    {"request": {"content": {"parts": [{"text": text}], "role": "user"}, "outputDimensionality": 8}}
    for text in ("one", "two")]}}
flat = {"inlined_requests": {"contents": ["one", "two"], "config": {"output_dimensionality": 8}}}
cases = [
    ("file_typed", types.EmbeddingsBatchJobSource(file_name="files/approved"), None, FILE, True, True),
    ("file_dict", {"file_name": "files/approved"}, None, FILE, True, True),
    ("doc_string", "files/approved", None, FILE, False, False),
    ("empty_file", {"file_name": ""}, None, FILE, True, False),
    ("blank_file", {"file_name": "  "}, None, FILE, True, False),
    ("flat_inline", flat, None, INLINE, True, True),
    ("nested_inline", {"inlined_requests": {"contents": [["one", "two"]], "config": {"output_dimensionality": 8}}}, None, INLINE, True, False),
    ("empty_inline", {"inlined_requests": {"contents": []}}, None, INLINE, True, False),
    ("missing_inline_contents", {"inlined_requests": {}}, None, INLINE, True, False),
    ("missing_dimension", {"inlined_requests": {"contents": ["one", "two"]}}, None, INLINE, True, False),
    ("both_declared", {"file_name": "files/approved", **flat}, None, FILE, False, False),
    ("http_override_file", {"file_name": "files/approved"}, {"file_name": "files/other"}, FILE, True, False),
    ("http_add_file_to_inline", flat, {"file_name": "files/other"}, INLINE, True, False),
    ("http_add_inline_to_file", {"file_name": "files/approved"}, {"requests": {"requests": []}}, FILE, True, False),
]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


async def trial(name, src, override, expected, sent, match, mode):
    records = []
    def record(req):
        if req.url.host != "fixture.invalid" or req.method != "POST":
            raise RuntimeError("unexpected network target")
        records.append(json.loads(req.content))
        return httpx2.Response(200, json={"name": "batches/fictional"})
    async def async_record(req):
        return record(req)
    cfg = {"http_options": {"extra_body": {"batch": {"inputConfig": override}}}} if override is not None else None
    client = genai.Client(api_key="offline", http_options=types.HttpOptions(
        base_url="https://fixture.invalid",
        httpx_client=httpx2.Client(transport=httpx2.MockTransport(record), trust_env=False),
        httpx_async_client=httpx2.AsyncClient(transport=httpx2.MockTransport(async_record), trust_env=False)))
    returned = False
    error = None
    try:
        if mode == "sync":
            job = client.batches.create_embeddings(model="text-embedding-004", src=src, config=cfg)
        else:
            job = await client.aio.batches.create_embeddings(model="text-embedding-004", src=src, config=cfg)
        returned = job.name == "batches/fictional"
    except ValueError as exc:
        error = type(exc).__name__
    finally:
        client.close()
        await client.aio.aclose()
    actual = records[0]["batch"]["inputConfig"] if len(records) == 1 else None
    exact = actual == expected
    if returned != sent or len(records) != int(sent) or exact != match:
        raise RuntimeError("unexpected native request projection: " + name)
    sources = sorted(actual) if actual is not None else []
    inline = actual.get("requests", {}).get("requests", []) if actual is not None else []
    return {"case": name, "mode": mode, "mock_success": returned, "wire_requests": len(records),
            "source_keys": sources, "inline_row_count": len(inline), "approved_sha256": digest(expected),
            "observed_sha256": digest(actual) if actual is not None else None, "exact_source_match": exact,
            "local_rejection": error}


async def run():
    rows = [await trial(*case, mode) for case in cases for mode in ("sync", "async")]
    return {"sdk": genai.__version__, "httpx2": httpx2.__version__, "cases": rows,
            "mock_success_wrong_source": sum(x["mock_success"] and not x["exact_source_match"] for x in rows)}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), sort_keys=True, indent=2))
