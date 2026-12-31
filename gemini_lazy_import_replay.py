"""Offline diagnostic for google-genai 3.12.0, using only in-process mocked HTTP."""
import argparse
import asyncio
import importlib
import json
import sys
import httpx2 as httpx
from google import genai
from google.genai._gaos.utils import dynamic_imports as di
from lazy_import_receipt import STAGES, EXPECTED, review


def run(preaccess=False):
    stage = None
    records = []
    requests = []
    orig = di.import_module

    def tracked(name, package=None):
        resolved = importlib.util.resolve_name(name, package) if name.startswith(".") else name
        try:
            asyncio.get_running_loop()
            on_loop = True
        except RuntimeError:
            on_loop = False
        if stage is not None and resolved.startswith("google.genai._gaos."):
            records.append([resolved, resolved not in sys.modules, on_loop])
        return orig(name, package)

    async def transport(req):
        assert req.url.host == "offline.invalid"
        requests.append(req.url.path)
        if stage.startswith("error"):
            return httpx.Response(400,json={"error":{"code":400,"message":"synthetic","status":"INVALID_ARGUMENT"}})
        return httpx.Response(200,json={"voices":[]})

    def reject_sync(req):
        raise AssertionError("unexpected synchronous HTTP")

    di.import_module = tracked
    client = None
    try:
        client = genai.Client(api_key="offline-fixture",http_options={
            "base_url":"https://offline.invalid",
            "httpx_client":httpx.Client(transport=httpx.MockTransport(reject_sync),trust_env=False),
            "httpx_async_client":httpx.AsyncClient(transport=httpx.MockTransport(transport),trust_env=False)})
        if preaccess:
            # Public accessor only, before the event loop; not a full preload.
            _ = client.aio.voices

        async def main():
            nonlocal stage
            rows = []
            try:
                for stage, outcome in zip(STAGES, EXPECTED):
                    records.clear()
                    requests.clear()
                    try:
                        result = await client.aio.voices.list()
                        actual = type(result).__name__
                    except Exception as exc:
                        actual = type(exc).__name__
                    assert actual == outcome, (stage, actual, outcome)
                    rows.append(dict(stage=stage,outcome=actual,requests=requests.copy(),lookups=records.copy()))
                return rows
            finally:
                await client.aio.aclose()

        rows = asyncio.run(main())
        return dict(version=genai.__version__,preaccess=preaccess,stages=review(rows),observations=rows)
    finally:
        di.import_module = orig
        if client is not None:
            client.close()


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preaccess",action="store_true")
    print(json.dumps(run(p.parse_args().preaccess),sort_keys=True,indent=2))
