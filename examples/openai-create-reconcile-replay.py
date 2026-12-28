"""Offline SDK batch creation/remote listing replay; no real API or costs."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx2
import openai
from creation_reconcile_receipt import assess, FIELDS

INTENT = dict(operation_id="fictional-operation", input_file_id="file-1",
              endpoint="/v1/responses", completion_window="24h")


def run(retries, mode):
    started, keys = [], []
    list_calls = 0

    def make(payload):
        return dict(id=f"batch-{len(started)+1}", object="batch",
                    status="validating", created_at=1, **payload)

    def server(request):
        nonlocal list_calls
        if request.method == "POST":
            payload = json.loads(request.content)
            keys.append(request.headers.get("idempotency-key"))
            if mode != "no_commit":
                started.append(make(payload))
            if len(keys) == 1 or mode in ("all_lost", "no_commit"):
                raise httpx2.ReadTimeout("fictional lost response", request=request)
            return httpx2.Response(200, json=started[-1])
        assert request.method == "GET" and request.url.path == "/v1/batches"
        list_calls += 1
        rows = list(started)
        if mode == "wrong_intent":
            rows = [dict(row, input_file_id="other-file") for row in rows]
        if mode == "incomplete" and list_calls == 2:
            return httpx2.Response(500, json={"error":{"message":"fictional listing failure"}})
        cursor = request.url.params.get("after")
        index = 0 if cursor is None else next(i+1 for i,r in enumerate(rows) if r["id"] == cursor)
        data = rows[index:index+1]
        # Force a second page for the incomplete-list control.
        more = index+1 < len(rows) or (mode == "incomplete" and list_calls == 1)
        return httpx2.Response(200, json={"object":"list","data":data,
            "has_more":more, "first_id":data[0]["id"] if data else None,
            "last_id":data[-1]["id"] if data else None})

    with httpx2.Client(transport=httpx2.MockTransport(server)) as http:
        with openai.OpenAI(api_key="test", base_url="https://fictional.invalid/v1",
                          http_client=http, max_retries=retries) as client:
            returned = None
            try:
                returned = client.batches.create(**{k:INTENT[k] for k in FIELDS},
                    metadata={"operation_id":INTENT["operation_id"]}).id
            except openai.APITimeoutError:
                pass
            rows = []
            complete = False
            try:
                for batch in client.with_options(max_retries=0).batches.list(limit=1):
                    rows.append(dict(id=batch.id, operation_id=(batch.metadata or {}).get("operation_id"),
                                     **{k:getattr(batch,k) for k in FIELDS}))
                complete = True
            except openai.APIError:
                pass
    receipt = assess(INTENT, dict(operation_id=INTENT["operation_id"],
                     listing_complete=complete, objects=rows))
    return dict(mode=mode, retries=retries, posts=len(keys), keys=keys,
                returned_id=returned, fictional_started=len(started), list_calls=list_calls,
                receipt=receipt)


def main():
    results=[run(2,"lost_first"),run(0,"lost_first"),run(2,"all_lost"),
             run(0,"no_commit"),run(0,"wrong_intent"),run(0,"incomplete")]
    assert [r["receipt"]["verdict"] for r in results] == [
        "multiple_observed","one_observed","multiple_observed","none_observed",
        "conflicting_intent","listing_unverified"]
    assert all(not r["receipt"]["retry_authorized"] for r in results)
    print(json.dumps({"sdk":openai.__version__,"cases":results},sort_keys=True,indent=2))


if __name__=="__main__":
    main()
