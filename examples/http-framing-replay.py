"""Actual local HTTP/1.1 framing across native clients; no API calls."""
from contextlib import contextmanager
import http.client
import importlib.metadata
import importlib.util
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
import socket
import threading
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("http_framing_receipt",HERE/"http-framing-receipt.py")
receipt=importlib.util.module_from_spec(spec);spec.loader.exec_module(receipt)

DELTA=b'data: {"type":"delta"}\n\n'
DONE=b'data: {"type":"done"}\n\n'
FULL=DELTA+DONE

def wire(case):
    data=DELTA if case in {"length_delta","close_delta"} else FULL
    if case=="length_undelimited":data=FULL[:-1]
    if case.startswith("chunk_"):
        size=f"{len(data):X}\r\n".encode()
        body=size+data+b"\r\n"+(b"0\r\n\r\n" if case=="chunk_complete" else b"")
        return {"Transfer-Encoding":"chunked"},body,"chunked",None
    if case=="close_delta":return {},data,"close",None
    expected=len(data)+(4 if case=="length_short" else 0)
    return {"Content-Length":str(expected)},data,"length",expected

CASES=("length_complete","length_short","chunk_complete","chunk_missing_zero","close_delta","length_delta","length_undelimited")
@contextmanager
def receiver():
    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        def log_message(self,*_):pass
        def do_GET(self):
            case=self.path.lstrip("/")
            if case not in CASES:self.send_error(404);return
            headers,body,_,_=wire(case)
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.send_header("Connection","close")
            for k,v in headers.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(body);self.wfile.flush();self.close_connection=True
    with HTTPServer(("127.0.0.1",0),Handler) as server:
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        try:yield server.server_port
        finally:server.shutdown();worker.join(5)

def independent_wire(port,case):
    _,authored,f,n=wire(case)
    with socket.create_connection(("127.0.0.1",port),timeout=5) as c:
        c.sendall(f"GET /{case} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n".encode())
        data=b""
        while True:
            piece=c.recv(8192)
            if not piece:break
            data+=piece
    head,body=data.split(b"\r\n\r\n",1);assert head.startswith(b"HTTP/1.1 200") and body==authored
    return {"framing":f,"declared_length":n,"wire_body_bytes":len(body),
            "chunk_end_observed":body.endswith(b"0\r\n\r\n") if f=="chunked" else None,
            "payload_length_matches":len(body)==n if f=="length" else None}

def observe(port,case,client,stop=False):
    import httpx
    _,_,f,n=wire(case)
    data=bytearray();state="drained";err=None;status=None
    try:
        if client=="httpx":
            with httpx.Client(timeout=5,trust_env=False) as h:
                with h.stream("GET",f"http://127.0.0.1:{port}/{case}") as r:
                    status=r.status_code
                    for part in r.iter_raw():
                        data.extend(part)
                        if stop and DONE in data:state="stopped_early";break
        else:
            c=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
            try:
                c.request("GET","/"+case);r=c.getresponse();status=r.status
                while True:
                    part=r.read(4)
                    if not part:break
                    data.extend(part)
            finally:c.close()
    except (httpx.HTTPError,http.client.HTTPException,OSError) as exc:
        state="read_error";err=type(exc).__name__
    e={"status":status,"framing":f,"declared_length":n,"received_bytes":len(data),
       "read_state":state,"chunk_end_observed":None,"terminal_delimited":bytes(data).count(DONE)==1}
    # The independent wire replay is a separate request; don't silently attach
    # its chunk terminator as evidence to this client's request.
    return {"evidence":e,"error":err,"receipt":receipt.evaluate(e)}

def replay():
    cases={}
    with receiver() as port:
        for case in CASES:
            cases[case]={"independent_wire":independent_wire(port,case),
                         "httpx_drain":observe(port,case,"httpx"),"stdlib_sized_drain":observe(port,case,"stdlib")}
        cases["chunk_missing_zero"]["httpx_stop_at_terminal"]=observe(port,"chunk_missing_zero","httpx",True)
    assert cases["length_complete"]["httpx_drain"]["receipt"]["confirmed_transport_and_terminal"]
    assert cases["length_short"]["httpx_drain"]["evidence"]["read_state"]=="read_error"
    short=cases["length_short"]["stdlib_sized_drain"]
    assert short["evidence"]["read_state"]=="drained" and short["receipt"]["framing_complete"] is False
    chunk=cases["chunk_missing_zero"]
    assert chunk["httpx_drain"]["evidence"]["terminal_delimited"] and chunk["httpx_drain"]["error"]=="RemoteProtocolError"
    assert chunk["httpx_stop_at_terminal"]["receipt"]["framing_complete"] is None
    assert cases["close_delta"]["httpx_drain"]["receipt"]["framing_complete"] is None
    assert cases["length_delta"]["httpx_drain"]["receipt"]["framing_complete"] and not cases["length_delta"]["httpx_drain"]["receipt"]["terminal_delimited"]
    # If the caller captured the framing end on the same request, it can
    # be represented independently. Here only an invented receipt is varied.
    e=dict(cases["chunk_complete"]["httpx_drain"]["evidence"])
    assert receipt.evaluate(e)["framing_complete"] is None
    e["chunk_end_observed"]=True;assert receipt.evaluate(e)["confirmed_transport_and_terminal"]
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"evidence.json"
        path.write_text(json.dumps(short["evidence"]),encoding="utf-8")
        cmd=[sys.executable,"-S","-B",str(HERE/"http-framing-receipt.py"),str(path)]
        out=subprocess.run(cmd,capture_output=True,text=True)
        assert out.returncode==1 and json.loads(out.stdout)==short["receipt"]
        path.write_text(json.dumps(cases["length_complete"]["httpx_drain"]["evidence"]),encoding="utf-8")
        assert subprocess.run(cmd,capture_output=True).returncode==0
        path.write_text('{"status":200,"status":500}',encoding="utf-8")
        assert subprocess.run(cmd,capture_output=True).returncode==2
    return {"httpx":importlib.metadata.version("httpx"),"cases":cases,"explicit_framing_evidence_and_cli_controls":True}

if __name__=="__main__":
    result=replay()
    print(json.dumps(result,indent=2,sort_keys=True))
