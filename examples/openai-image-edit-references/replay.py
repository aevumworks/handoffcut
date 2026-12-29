import asyncio
import json
import ssl
import sys
from pathlib import Path
import httpx2
from openai import AsyncOpenAI, OpenAI
from openai._base_client import get_platform

get_platform()
# Windows asyncio implements its internal socketpair with loopback TCP.
# Initialize the event loop before installing the strict guard; no SDK
# client or request exists yet. Keep the guard active for all SDK work.
runner=asyncio.Runner()
runner.get_loop()
def offline(event,args):
    if event in {"socket.connect","socket.getaddrinfo"}:
        raise AssertionError("External networking prohibited in fixture")
sys.addaudithook(offline)
TLS = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
BASE = {"prompt":"fictional edit","model":"gpt-image-2.6-flare","images":[{"file_id":"file-original"},{"image_url":"https://example.invalid/second.png"}]}
CASES=[
 ("plain",{}),
 ("mask-direct",{"mask":{"file_id":"file-mask"}}),
 ("markup-direct",{"markup":{"image_url":"https://example.invalid/mark.png"}}),
 ("mask-extra",{"extra_body":{"mask":{"file_id":"file-mask"}}}),
 ("markup-extra",{"extra_body":{"markup":{"image_url":"https://example.invalid/mark.png"}}}),
 ("both-extra",{"extra_body":{"mask":{"file_id":"file-mask"},"markup":{"file_id":"file-mark"}}}),
 ("reverse-extra",{"extra_body":{"images":list(reversed(BASE["images"]))}}),
 ("replace-extra",{"extra_body":{"images":[{"file_id":"file-other"}]}}),
 ("null-extra",{"extra_body":{"mask":None}}),
 ("dual-reference-extra",{"extra_body":{"mask":{"file_id":"file-mask","image_url":"https://example.invalid/mark.png"}}}),
]
seen=[]
def capture(req):
 assert req.method=="POST" and req.url.path=="/v1/images/edits"
 seen.append({"content_type":req.headers["content-type"],"body":json.loads(req.content)})
 return httpx2.Response(200,json={"created":1,"data":[{"b64_json":"AA=="}]})
def record(kind,name,error):
 return {"client":kind,"case":name,"error":error,"observations":seen.copy()}
rows=[]
with OpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,
 http_client=httpx2.Client(transport=httpx2.MockTransport(capture),trust_env=False,verify=TLS)) as c:
 for name,kw in CASES:
  seen.clear();error=None
  try:c.images.edit(**BASE,**kw)
  except (RuntimeError,TypeError,ValueError) as e:error=type(e).__name__
  rows.append(record("sync",name,error))
async def go():
 async with AsyncOpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,
  http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(capture),trust_env=False,verify=TLS)) as c:
  for name,kw in CASES:
   seen.clear();error=None
   try:await c.images.edit(**BASE,**kw)
   except (RuntimeError,TypeError,ValueError) as e:error=type(e).__name__
   rows.append(record("async",name,error))
with runner:
    runner.run(go())
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from image_edit_reference_receipt import review
results=[]
for row in rows:
    name=row["case"]
    approved={"images":BASE["images"]}
    if name in {"mask-direct","mask-extra","both-extra","null-extra","dual-reference-extra"}:
        approved["mask"]={"file_id":"file-mask"}
    if name in {"markup-direct","markup-extra"}:
        approved["markup"]={"image_url":"https://example.invalid/mark.png"}
    verdict=review({"schema":"handoffcut.image-edit-references.v1","references":approved},
                   row["observations"])
    expected=name in {"plain","mask-extra","markup-extra"}
    if verdict["matched"]!=expected:
        raise AssertionError(f"Unexpected verdict {name}")
    results.append({"client":row["client"],"case":name,"sdk_error":row["error"],**verdict})
print(json.dumps({"cases":results},indent=2))
