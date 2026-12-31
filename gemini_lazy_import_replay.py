"""Offline diagnostic for google-genai 3.12.0, using only in-process mocked HTTP."""
import argparse
import asyncio
import importlib
import json
import sys
import httpx2 as httpx
from google import genai
from google.genai._gaos.utils import dynamic_imports as di
from lazy_import_receipt import STAGES, EXPECTED, OUTCOMES, review


def run(preaccess=False, resource="voices"):
    if resource not in OUTCOMES:
        raise ValueError("supported resource required")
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
        response = {"voices": {"voices":[]}, "decisions": {"answers":{}},
                    "interactions": {"id":"fixture","status":"completed","object":"interaction"}}[resource]
        return httpx.Response(200,json=response)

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
            _ = getattr(client.aio,resource)

        async def main():
            nonlocal stage
            rows = []
            try:
                for stage, outcome in zip(STAGES, (OUTCOMES[resource],)*2+EXPECTED[2:]):
                    records.clear()
                    requests.clear()
                    try:
                        if resource == "voices":
                            result = await client.aio.voices.list()
                        elif resource == "decisions":
                            result = await client.aio.decisions.create(input="fixture",model="fixture-model",
                                questions={"q":{"type":"score","criteria":["no","yes"],"instructions":"Evaluate"}})
                        else:
                            result = await client.aio.interactions.create(model="fixture-model",input="fixture")
                        actual = type(result).__name__
                    except Exception as exc:
                        actual = type(exc).__name__
                    assert actual == outcome, (stage, actual, outcome)
                    rows.append(dict(stage=stage,outcome=actual,requests=requests.copy(),lookups=records.copy()))
                return rows
            finally:
                await client.aio.aclose()

        rows = asyncio.run(main())
        report = dict(version=genai.__version__,preaccess=preaccess,stages=review(rows,resource),observations=rows)
        if resource != "voices":
            report["resource"] = resource
        return report
    finally:
        di.import_module = orig
        if client is not None:
            client.close()


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preaccess",action="store_true")
    p.add_argument("--resource",choices=tuple(OUTCOMES),default="voices")
    p.add_argument("--compact",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(a.preaccess,a.resource),sort_keys=True,indent=None if a.compact else 2))
