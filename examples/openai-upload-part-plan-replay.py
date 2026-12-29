"""Actual sequential SDK upload orchestration using only a fictional mock transport."""
import asyncio
from email.parser import BytesParser
from email.policy import default
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx2
import openai
from upload_part_plan_receipt import review

PAYLOAD = b"abcdef"
MAX_SNAPSHOT = 1 << 20
sha = lambda value: hashlib.sha256(value).hexdigest()
CONTRACT = {"source_size": len(PAYLOAD), "part_size": 2,
            "parts": [{"bytes": len(PAYLOAD[i:i+2]), "sha256": sha(PAYLOAD[i:i+2])}
                      for i in range(0, len(PAYLOAD), 2)]}
RAW = json.dumps(CONTRACT, sort_keys=True).encode()
PIN = sha(RAW)


def snapshot(path, size, part_size):
    """Bounded caller adapter, not general large-file or remote transaction protection."""
    if type(part_size) is not int or not 1 <= part_size <= 64 * 1024 * 1024:
        raise ValueError("invalid explicit part size")
    with path.open("rb") as stream:
        data = stream.read(MAX_SNAPSHOT + 1)
    if len(data) > MAX_SNAPSHOT or size is not None and size != len(data):
        raise ValueError("invalid explicit source size")
    if {"source_size": len(data), "part_size": part_size,
        "parts": [{"bytes": len(data[i:i+part_size]), "sha256": sha(data[i:i+part_size])}
                  for i in range(0, len(data), part_size)]} != CONTRACT:
        raise ValueError("approved part plan differs")
    return data


class Transport:
    def __init__(self, path, mutate):
        self.path = path
        self.mutate = mutate
        self.parts = []
        self.requests = []
        self.observed = {"trace_complete": True, "upload_id": "upload_fixture",
                         "create_bytes": None, "parts": self.parts, "complete": None}

    def handle(self, request, body):
        if request.url.host != "uploads.invalid" or request.method != "POST":
            raise ValueError("unexpected fictional request")
        path = request.url.path
        self.requests.append(path)
        upload = {"id": "upload_fixture", "object": "upload", "created_at": 1,
                  "expires_at": 3601, "filename": "fixture.bin", "purpose": "assistants"}
        if path == "/v1/uploads":
            self.observed["create_bytes"] = json.loads(body)["bytes"]
            if self.mutate is not None:
                self.path.write_bytes(self.mutate)
            return httpx2.Response(200, json={**upload, "bytes": self.observed["create_bytes"],
                                             "status": "pending"})
        if path == "/v1/uploads/upload_fixture/parts":
            message = BytesParser(policy=default).parsebytes(
                b"Content-Type: " + request.headers["content-type"].encode() + b"\r\n\r\n" + body)
            part, = list(message.iter_parts())
            if part.get_param("name", header="content-disposition") != "data":
                raise ValueError("unexpected multipart field")
            data = part.get_payload(decode=True)
            ident = "part_" + str(len(self.parts))
            self.parts.append({"id": ident, "upload_id": "upload_fixture",
                               "bytes": len(data), "sha256": sha(data)})
            return httpx2.Response(200, json={"id": ident, "object": "upload.part",
                                             "created_at": 1, "upload_id": "upload_fixture"})
        if path == "/v1/uploads/upload_fixture/complete":
            self.observed["complete"] = {"upload_id": "upload_fixture",
                                         "part_ids": json.loads(body)["part_ids"]}
            # Deliberately permissive fictional server: not a claim about actual service.
            return httpx2.Response(200, json={**upload, "bytes": self.observed["create_bytes"],
                                             "status": "completed"})
        raise ValueError("unexpected fictional endpoint")

    def sync(self, request):
        return self.handle(request, request.read())

    async def async_(self, request):
        return self.handle(request, await request.aread())


async def run():
    rows = []
    for mode in ("sync", "async"):
        for policy in ("native", "bounded_snapshot"):
            for case, size, part_size, mutate in (
                ("exact", None, 2, None),
                ("zero_part", None, 0, None),
                ("negative_part", None, -1, None),
                ("wrong_declared_size", 7, 2, None),
                ("same_size_replacement", None, 2, b"ABCDEF"),
                ("shrink_after_create", None, 2, b"abcd"),
                ("grow_after_create", None, 2, b"abcdefgh"),
            ):
                with TemporaryDirectory(prefix="upload-parts-") as temp:
                    path = Path(temp) / "fixture.bin"
                    path.write_bytes(PAYLOAD)
                    transport = Transport(path, mutate)
                    args = {"file": path, "mime_type": "application/octet-stream",
                            "purpose": "assistants", "part_size": part_size, "bytes": size}
                    stopped = False
                    if policy == "bounded_snapshot":
                        try:
                            data = snapshot(path, size, part_size)
                        except ValueError:
                            stopped = True
                        else:
                            args.update(file=data, bytes=len(data), filename=path.name)
                    if not stopped:
                        common = dict(api_key="offline-fixture", base_url="https://uploads.invalid/v1",
                                      max_retries=0)
                        if mode == "sync":
                            with openai.OpenAI(**common, http_client=httpx2.Client(
                                    transport=httpx2.MockTransport(transport.sync), trust_env=False)) as client:
                                result = client.uploads.upload_file_chunked(**args)
                        else:
                            async with openai.AsyncOpenAI(**common, http_client=httpx2.AsyncClient(
                                    transport=httpx2.MockTransport(transport.async_), trust_env=False)) as client:
                                result = await client.uploads.upload_file_chunked(**args)
                        if result.status != "completed":
                            raise ValueError("unexpected fictional SDK result")
                    receipt = None if stopped else review(RAW, json.dumps(transport.observed).encode(), PIN)
                    want_stop = policy == "bounded_snapshot" and case in {
                        "zero_part", "negative_part", "wrong_declared_size"}
                    want_match = not want_stop and (policy == "bounded_snapshot" or case == "exact")
                    if (stopped != want_stop or stopped and transport.requests
                            or receipt is not None and receipt["matched"] != want_match):
                        raise ValueError(f"unexpected native observation {mode}/{policy}/{case}")
                    rows.append({"mode": mode, "policy": policy, "case": case,
                                 "preflight_stopped": stopped, "request_count": len(transport.requests),
                                 "sdk_returned_completed": not stopped,
                                 "part_sizes": [p["bytes"] for p in transport.parts],
                                 "receipt": receipt})
    return {"sdk": openai.__version__, "httpx2": httpx2.__version__, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), sort_keys=True, indent=2))
