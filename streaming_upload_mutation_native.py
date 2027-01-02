"""Native SDK retry with a synthetic source mutation in the fake transport."""
import asyncio
import hashlib
import json
from pathlib import Path
import tempfile
import httpx2
import openai
from multipart_file_stage import stage
from retry_payload_receipt import review
from streaming_upload_file import opened_upload
from streaming_upload_retry_native import Attempts,Sync,Async,PAYLOAD,SIZE,native

MUTATED=bytes([231])*SIZE
PIN=hashlib.sha256(PAYLOAD).hexdigest()
MUTATED_PIN=hashlib.sha256(MUTATED).hexdigest()


class MutatingAttempts(Attempts):
    def __init__(self,kind,source):
        super().__init__(kind);self.source=source;self.mutations=0
    def mutate(self):
        self.source.write_bytes(MUTATED);self.mutations+=1
    def partial(self,witness):
        try:super().partial(witness)
        except httpx2.WriteError:
            self.mutate();raise
    def finish(self,witness):
        result=super().finish(witness)
        if self.kind=="rate" and len(self.rows)==1:self.mutate()
        return result


def run():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/native.NAME;approved=Path(d)/"approved";approved.write_bytes(PAYLOAD)
        for mode in ("sync","async"):
            for fault in ("write","rate"):
                for policy in ("live","snapshot"):
                    p.write_bytes(PAYLOAD)
                    attempts=MutatingAttempts(fault,p)
                    async def async_call(file):
                        async with openai.AsyncOpenAI(api_key="local-test",base_url="http://local.invalid/v1",
                            http_client=httpx2.AsyncClient(transport=Async(attempts)),max_retries=1) as client:
                            return (await client.files.create(file=file,purpose="batch")).id
                    context=opened_upload(p,native.NAME,native.TYPE) if policy=="live" else stage(p,PIN,0,SIZE,native.NAME,native.TYPE)
                    with context as file:
                        handle=file[1]
                        if mode=="sync":
                            with openai.OpenAI(api_key="local-test",base_url="http://local.invalid/v1",
                                http_client=httpx2.Client(transport=Sync(attempts)),max_retries=1) as client:
                                result=client.files.create(file=file,purpose="batch").id
                        else:result=asyncio.run(async_call(file))
                    assert attempts.mutations==1 and len(attempts.rows)==2 and handle.closed
                    assert result=="file-local" and p.read_bytes()==MUTATED and approved.read_bytes()==PAYLOAD
                    expected=PIN if policy=="snapshot" else MUTATED_PIN
                    assert attempts.rows[-1]["complete"] and attempts.rows[-1]["sha256"]==expected
                    receipt=review(approved,attempts.rows,PIN)
                    assert receipt["accepted"]==(policy=="snapshot")
                    rows.append(dict(mode=mode,fault=fault,policy=policy,attempts=attempts.rows,
                                     receipt=receipt,source_mutated=True,owned_handle_closed=True))
    return dict(sdk=openai.__version__,httpx2=httpx2.__version__,source_bytes=SIZE,network_called=False,cases=rows)

if __name__=="__main__":print(json.dumps(run(),indent=2))
