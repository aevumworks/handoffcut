import io,json,sys
from file_read_trace_receipt import review
from unittest.mock import mock_open
from tempfile import TemporaryDirectory
from pathlib import Path
texts=["alpha\nbeta\n","é中🙂\nnext","\n\nlast","no newline","a\r\nb\r\n",""]
schedules=[(("readline",0),("readline",2),("read",1),("readline",-1),("read",-1)),
           (("readline",1),("readline",1),("readline",1),("read",-1)),
           (("read",2),("readline",2),("readline",5),("read",0),("read",-1)),
           (("readline",-1),("readline",-1),("readline",0),("readline",1),("read",-1)),
           (("readline",100),("read",1),("readline",2),("read",-1))]
def run(handle,ops):
    out=[]
    for method,size in ops:
        value=getattr(handle,method)(size)
        out.append(value.hex() if type(value) is bytes else value)
    return out
rows=[]
with TemporaryDirectory() as tmp:
 p=Path(tmp)/"data"
 for index,text in enumerate(texts):
  p.write_bytes(text.encode())
  for mode in ("text","bytes"):
   data=text if mode=="text" else text.encode()
   for n,ops in enumerate(schedules):
    mock=run(mock_open(read_data=data)(),ops)
    with open(p,"r",encoding="utf8",newline="") if mode=="text" else open(p,"rb") as f:real=run(f,ops)
    memory=run(io.StringIO(data,newline="") if mode=="text" else io.BytesIO(data),ops)
    assert memory==real
    plan={"mode":mode,"data":data.hex() if mode=="bytes" else data,"operations":[list(op) for op in ops]}
    assert review(plan,real)["matched"]
    assert review(plan,mock)["matched"]==(mock==real)
    rows.append({"text_ordinal":index,"mode":mode,"schedule":n,"mock":mock,"real":real,"matched":mock==real})
print(json.dumps({"version":sys.version.split()[0],"rows":rows},ensure_ascii=True,sort_keys=True,indent=2))
