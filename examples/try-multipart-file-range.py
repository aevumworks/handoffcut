"""One-command local demonstration of explicit byte-range acceptance, no SDK."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default

ROOT=Path(__file__).resolve().parents[1]
DATA=b"first-record\nsecond-record\n"
OFFSET=13
SIZE=len(DATA)-OFFSET

def sha(b):return hashlib.sha256(b).hexdigest()

def cli(module,args,exit_code):
    p=subprocess.run([sys.executable,"-S","-B","-m",module,*map(str,args)],cwd=ROOT,capture_output=True,timeout=15)
    if p.returncode!=exit_code:raise RuntimeError(f"unexpected {module} verdict: {p.returncode}")
    if exit_code==2:
        if p.stdout:raise RuntimeError("unexpected unavailable receipt")
        return None
    return json.loads(p.stdout)

def parsed_receiver(parts,purpose="batch"):
    # Build and independently decode local fictional MIME bytes, not a
    # capture fabricated from the approved digest or a provider response.
    m=EmailMessage();m.set_type("multipart/form-data");m.set_boundary("handoffcut-fixture-boundary")
    prop=EmailMessage();prop.set_content(purpose);prop.add_header("Content-Disposition","form-data",name="purpose");m.attach(prop)
    for raw in parts:
        f=EmailMessage();f.set_content(raw,maintype="application",subtype="octet-stream",cte="base64")
        f.add_header("Content-Disposition","form-data",name="file",filename="fixture.bin");m.attach(f)
    received=BytesParser(policy=default).parsebytes(m.as_bytes())
    fields={};files={}
    for f in received.iter_parts():
        name=f.get_param("name",header="content-disposition")
        raw=f.get_payload(decode=True)
        if f.get_filename() is None:
            fields.setdefault(name,[]).append(raw.decode("utf8").removesuffix("\n"))
        else:files.setdefault(name,[]).append(sha(raw))
    return {"fields":fields,"files":files}

def main():
    expected_bytes=DATA[OFFSET:]
    with TemporaryDirectory(prefix="multipart-range-") as d:
        root=Path(d);src=root/"approved.bin";src.write_bytes(DATA);source_pin=sha(DATA)
        common=[src,"--require-source-sha256",source_pin,"--purpose","batch"]
        selected=cli("multipart_file_contract",common+["--offset",OFFSET,"--length",SIZE],0)
        whole=cli("multipart_file_contract",common+["--offset",0,"--length",len(DATA)],0)
        if selected["files"]!={"file":[sha(expected_bytes)]} or whole["files"]!={"file":[source_pin]}:
            raise RuntimeError("contract differs from independently selected stamps")
        contract=root/"approved.json";capture=root/"capture.json";contract.write_text(json.dumps(selected),encoding="utf8")
        pin=sha(contract.read_bytes())
        args=[contract,capture,"--require-contract-sha256",pin]
        cases=[
            ("approved_remaining",[expected_bytes],"batch",0),
            ("unexpected_whole",[DATA],"batch",1),
            ("same_length_wrong_slice",[DATA[:SIZE]],"batch",1),
            ("duplicate_selected",[expected_bytes,expected_bytes],"batch",1),
            ("missing_file",[],"batch",1),
            ("wrong_purpose",[expected_bytes],"other",1),
        ]
        verdicts={}
        for name,parts,purpose,exit_code in cases:
            capture.write_text(json.dumps(parsed_receiver(parts,purpose)),encoding="utf8")
            r=cli("multipart_field_receipt",args,exit_code)
            if r["matched"]!=(exit_code==0):raise RuntimeError("receiver verdict differed")
            verdicts[name]=exit_code
        cli("multipart_file_contract",common+["--offset",len(DATA),"--length",1],2)
        verdicts["out_of_bounds"]=2
        cli("multipart_field_receipt",args[:-1]+["0"*64],2)
        verdicts["wrong_contract_pin"]=2
        if sha(src.read_bytes())!=source_pin or sha(contract.read_bytes())!=pin:
            raise RuntimeError("approved source or contract changed")
    print(json.dumps({"source_bytes":len(DATA),"selected_offset":OFFSET,"selected_bytes":SIZE,"verdicts":verdicts,"source_and_contract_unchanged":True,"synthetic_mime_only":True},sort_keys=True))
if __name__=="__main__":main()
