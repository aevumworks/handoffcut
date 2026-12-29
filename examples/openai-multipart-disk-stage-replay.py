"""Real SDK upload construction, disk-spooled fictional transport, no sockets."""
import gc,hashlib,json,sys,tracemalloc
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory,TemporaryFile
from email.message import Message
import httpx2,openai
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from multipart_file_stage import stage,CHUNK

def digest(f,n):
    h=hashlib.sha256()
    while n:
        b=f.read(min(n,CHUNK))
        if not b:raise ValueError("short payload")
        h.update(b);n-=len(b)
    return h.hexdigest()

class Receiver(httpx2.BaseTransport):
    def __init__(self,size,pin):
        self.size=size;self.pin=pin;self.calls=0
    def handle_request(self,request):
        self.calls+=1
        content=Message();content["Content-Type"]=request.headers["content-type"]
        boundary=b"--"+content.get_boundary().encode("ascii")
        with TemporaryFile() as spool:
            for part in request.stream:spool.write(part)
            spool.seek(0)
            if spool.readline(4096)!=boundary+b"\r\n":raise ValueError("boundary")
            # Exactly two known synthetic form parts, in SDK-produced order.
            if b'name="purpose"' not in spool.readline(4096):raise ValueError("purpose header")
            if spool.readline(4096)!=b"\r\n" or spool.readline(4096)!=b"batch\r\n":raise ValueError("purpose")
            if spool.readline(4096)!=boundary+b"\r\n":raise ValueError("second boundary")
            disposition=spool.readline(4096)
            if b'name="file"' not in disposition or b'filename="synthetic.bin"' not in disposition:
                raise ValueError("file identity")
            if spool.readline(4096).lower()!=b"content-type: application/octet-stream\r\n" or spool.readline(4096)!=b"\r\n":
                raise ValueError("type")
            if digest(spool,self.size)!=self.pin:raise ValueError("payload digest")
            if spool.read(2)!=b"\r\n" or spool.readline(4096)!=boundary+b"--\r\n" or spool.read(1):
                raise ValueError("payload length or closing boundary")
        return httpx2.Response(200,json={"id":"file-fictional","object":"file","bytes":self.size,
            "created_at":1,"filename":"synthetic.bin","purpose":"batch","status":"processed"})

def make(path,size):
    h=hashlib.sha256();chunk=bytes(range(256))*256
    with path.open("wb") as f:
        for _ in range(size//len(chunk)):f.write(chunk);h.update(chunk)
    return h.hexdigest()

def trial(path,size,pin,kind):
    receiver=Receiver(size,pin)
    with httpx2.Client(transport=receiver) as transport,openai.OpenAI(api_key="fixture-only",
        base_url="https://example.invalid",http_client=transport,max_retries=0) as client:
        gc.collect();tracemalloc.start()
        try:
            if kind=="stage":
                with stage(path,pin,0,size,"synthetic.bin","application/octet-stream") as prepared:
                    result=client.files.create(file=prepared,purpose="batch")
            elif kind=="open":
                with path.open("rb") as f:result=client.files.create(file=("synthetic.bin",f,"application/octet-stream"),purpose="batch")
            else:result=client.files.create(file=path,purpose="batch")
            _,peak=tracemalloc.get_traced_memory()
        finally:tracemalloc.stop()
    if receiver.calls!=1 or result.bytes!=size:raise ValueError("receiver not reached exactly once")
    return {"case":kind,"size":size,"digest_and_mime_match":True,
            "peak_at_least_payload":peak>=size,"peak_below_2_mib":peak<2*1024*1024},peak

def main():
    rows=[];peaks=[]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"synthetic.bin"
        # Warm lazy imports and Pydantic metadata outside the measurements.
        pin=make(path,CHUNK);trial(path,CHUNK,pin,"open")
        for size in (4*1024**2,16*1024**2,32*1024**2):
            pin=make(path,size)
            for kind in ("path","open","stage"):
                row,peak=trial(path,size,pin,kind);rows.append(row);peaks.append([kind,size,peak])
            with path.open("rb") as f:
                if digest(f,size)!=pin or f.read(1):raise ValueError("original changed")
    print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,"cases":rows},indent=2))
    print(json.dumps({"observed_python_peak_bytes":peaks}),file=sys.stderr)
if __name__=="__main__":main()
