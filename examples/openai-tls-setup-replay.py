"""Actual AsyncOpenAI TLS WebSocket connections to a private loopback fixture."""
import asyncio
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tls_setup_receipt import review

def run():
    import openai,websockets,httpx2
    from websockets.asyncio.server import serve
    from openai import AsyncOpenAI
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);cert=p/"cert.pem";key=p/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                        "-keyout",str(key),"-out",str(cert),"-subj","/CN=127.0.0.1",
                        "-addext","subjectAltName=IP:127.0.0.1"],capture_output=True,check=True)
        server_ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);server_ctx.load_cert_chain(cert,key)
        with patch.dict(os.environ,{"SSL_CERT_FILE":str(cert)}):
            prebuilt=ssl.create_default_context()
            assert prebuilt.check_hostname and prebuilt.verify_mode==ssl.CERT_REQUIRED
            untrusted=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            assert untrusted.check_hostname and untrusted.verify_mode==ssl.CERT_REQUIRED
            sock=socket.socket();sock.bind(("127.0.0.1",0));sock.listen()
            port=sock.getsockname()[1]
            http_client=httpx2.AsyncClient(trust_env=False,verify=prebuilt)
            client=AsyncOpenAI(api_key="invented-loopback-key",base_url=f"https://127.0.0.1:{port}/v1/",
                               websocket_base_url=f"wss://127.0.0.1:{port}/v1/",http_client=http_client,
                               max_retries=0)
            original_default=ssl.SSLContext.load_default_certs
            original_locations=ssl.SSLContext.load_verify_locations
            events=[]
            def in_loop():
                try:asyncio.get_running_loop();return True
                except RuntimeError:return False
            def default(self,*a,**kw):
                events.append({"kind":"trust_load","operation":"default_certs","on_event_loop":in_loop()})
                return original_default(self,*a,**kw)
            def locations(self,*a,**kw):
                events.append({"kind":"trust_load","operation":"verify_locations","on_event_loop":in_loop()})
                return original_locations(self,*a,**kw)
            async def main():
                rows=[];accepted=[]
                async def server(ws):
                    accepted.append(ws.request.path.split("?")[0])
                    await ws.wait_closed()
                async with serve(server,sock=sock,ssl=server_ctx):
                    for api in ("realtime","live"):
                        for mode in ("default","prebuilt","worker"):
                            events.clear()
                            options={"proxy":None}
                            if mode=="prebuilt":options["ssl"]=prebuilt
                            if mode=="worker":options["ssl"]=await asyncio.to_thread(ssl.create_default_context)
                            resource=getattr(client,api)
                            async with resource.connect(websocket_connection_options=options) as conn:
                                tls=conn._connection.transport.get_extra_info("ssl_object")
                                assert tls is not None and tls.getpeercert()
                                events.append({"kind":"connected",
                                  "verified_tls":tls.context.verify_mode==ssl.CERT_REQUIRED,
                                  "hostname_check":tls.context.check_hostname})
                            r=review(list(events),1)
                            rows.append({"api":api,"mode":mode,"receipt":r,"events":list(events)})
                    rejected=[]
                    for api in ("realtime","live"):
                        try:
                            async with getattr(client,api).connect(websocket_connection_options={"proxy":None,"ssl":untrusted}):
                                pass
                        except ssl.SSLCertVerificationError:
                            rejected.append(api)
                    wrong_host=[]
                    for api in ("realtime","live"):
                        try:
                            async with getattr(client,api).connect(websocket_connection_options={"proxy":None,"ssl":prebuilt,"server_hostname":"wrong.invalid"}):
                                pass
                        except ssl.SSLCertVerificationError:
                            wrong_host.append(api)
                    assert len(accepted)==6 and len(rejected)==2 and len(wrong_host)==2
                await client.close()
                return rows,accepted,rejected,wrong_host
            with patch.object(ssl.SSLContext,"load_default_certs",default),patch.object(ssl.SSLContext,"load_verify_locations",locations):
                rows,accepted,rejected,wrong_host=asyncio.run(main())
    assert [x["receipt"]["matched"] for x in rows]==[False,True,True,False,True,True]
    return {"sdk":openai.__version__,"websockets":websockets.__version__,"rows":rows,
            "local_accepted_paths":accepted,"untrusted_cert_rejected":rejected,"wrong_hostname_rejected":wrong_host,
            "scope":"actual verified loopback TLS; no model, live provider or production latency measurement"}
if __name__=="__main__":print(json.dumps(run(),indent=2))
