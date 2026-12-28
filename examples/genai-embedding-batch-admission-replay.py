"""Independent final-wire gate before fictional receiver admission; no real transport."""
import asyncio
import json
from pathlib import Path
import sys
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from embedding_batch_source_receipt import SCHEMA, review, unique, invalid

import httpx2
from google import genai
from google.genai import types

warnings.filterwarnings("ignore", message=r"batches\.create_embeddings\(\) is experimental", category=Warning)
ROUTE = "/v1/models/text-embedding-004:asyncBatchEmbedContent"
APPROVED_FILE = {"schema": SCHEMA, "method": "POST", "path": ROUTE,
                 "input_config": {"file_name": "files/approved"}}
APPROVED_INLINE = {"schema": SCHEMA, "method": "POST", "path": ROUTE,
                   "input_config": {"requests": {"requests": [
                       {"request": {"content": {"role": "user", "parts": [{"text": t}]},
                                    "outputDimensionality": 8}} for t in ("one", "two")]}}}

def inline(contents):
    return {"inlined_requests": {"contents": contents, "config": {"output_dimensionality": 8}}}

CASES = [
    ("file_match", APPROVED_FILE, {"file_name": "files/approved"}, None, "text-embedding-004", True, True),
    ("file_retarget", APPROVED_FILE, {"file_name": "files/approved"}, {"file_name": "files/wrong"}, "text-embedding-004", True, False),
    ("inline_match", APPROVED_INLINE, inline(["one", "two"]), None, "text-embedding-004", True, True),
    ("reverse_rows", APPROVED_INLINE, inline(["two", "one"]), None, "text-embedding-004", True, False),
    ("collapse_rows", APPROVED_INLINE, inline([["one", "two"]]), None, "text-embedding-004", True, False),
    ("dual_source", APPROVED_INLINE, inline(["one", "two"]), {"file_name": "files/wrong"}, "text-embedding-004", True, False),
    ("wrong_model_route", APPROVED_FILE, {"file_name": "files/approved"}, None, "other-model", True, False),
    ("sdk_local_rejection", APPROVED_FILE, "files/approved", None, "text-embedding-004", False, False),
]


async def trial(name, contract, src, override, model, sent, admitted, mode):
    handler_calls = 0
    effects = []
    qualification = None

    def fictional_receiver(req):
        # This is the only simulated admission side effect.
        effects.append("accepted")
        return httpx2.Response(200, json={"name": "batches/fictional"})

    def before_receiver(req):
        nonlocal handler_calls, qualification
        handler_calls += 1
        if req.url.host != "fixture.invalid":
            raise RuntimeError("unexpected network destination")
        try:
            if len(req.content) > 2*1024*1024:
                raise ValueError("body limit")
            body = json.loads(req.content.decode("utf8"), object_pairs_hook=unique, parse_constant=invalid)
            capture = {"method": req.method, "path": req.url.path, "body": body}
            qualification = review(contract, capture)["matches"]
        except (ValueError, TypeError, RecursionError):
            qualification = False
        if qualification:
            return fictional_receiver(req)
        return httpx2.Response(400, json={"error": {"code": 400, "status": "INVALID_ARGUMENT",
                                                    "message": "fictional admission declined"}})

    async def before_receiver_async(req):
        return before_receiver(req)

    cfg = {"http_options": {"extra_body": {"batch": {"inputConfig": override}}}} if override is not None else None
    client = genai.Client(api_key="offline", http_options=types.HttpOptions(
        base_url="https://fixture.invalid",
        httpx_client=httpx2.Client(transport=httpx2.MockTransport(before_receiver), trust_env=False),
        httpx_async_client=httpx2.AsyncClient(transport=httpx2.MockTransport(before_receiver_async), trust_env=False)))
    returned = False
    try:
        if mode == "sync":
            job = client.batches.create_embeddings(model=model, src=src, config=cfg)
        else:
            job = await client.aio.batches.create_embeddings(model=model, src=src, config=cfg)
        returned = job.name == "batches/fictional"
    except (ValueError, genai.errors.ClientError):
        pass
    finally:
        client.close()
        await client.aio.aclose()
    if handler_calls != int(sent) or len(effects) != int(admitted) or returned != admitted:
        raise RuntimeError("unexpected independent admission: " + name)
    return {"case": name, "mode": mode, "local_mock_transport_calls": handler_calls,
            "independent_gate_verdict": qualification, "fictional_receiver_admissions": len(effects),
            "sdk_returned_fake_job": returned}


async def run():
    rows = [await trial(*case, mode) for case in CASES for mode in ("sync", "async")]
    return {"sdk": genai.__version__, "httpx2": httpx2.__version__, "cases": rows,
            "fictional_admissions": sum(r["fictional_receiver_admissions"] for r in rows),
            "blocked_at_mock_boundary": sum(r["independent_gate_verdict"] is False for r in rows)}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), sort_keys=True, indent=2))
