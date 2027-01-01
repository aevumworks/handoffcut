import hashlib,json,random,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import mock_open
import unittest
from file_read_call_receipt import RecordedReader,review_calls
from file_read_trace_receipt import review

class CallTraceTest(unittest.TestCase):
    def test_exact_calls_even_when_returns_tie(self):
        plan={"mode":"text","data":"x","operations":[["read",1],["readline",0],["read",-1]]}
        with RecordedReader.memory(plan) as r:
            self.assertEqual(r.read(1),"x");self.assertEqual(r.readline(0),"");self.assertEqual(r.read(),"")
        self.assertTrue(review_calls(plan,r.events)["matched"])
        for method,size,field in [("read",0,"method"),("readline",99,"size")]:
            with RecordedReader.memory(plan) as wrong:
                wrong.read(1);getattr(wrong,method)(size);wrong.read()
            self.assertTrue(review(plan,[e["value"] for e in wrong.events])["matched"])
            self.assertEqual(review_calls(plan,wrong.events)["first_difference"],{"index":1,"field":field})
        self.assertEqual(review_calls(plan,r.events[:-1])["first_difference"]["field"],"call_count")
    def test_native_recorded_calls(self):
        # Actual mock and local file, text and byte mode; memory wrapper is not
        # pretending to be an arbitrary open() implementation.
        rows=0;mock_bad=0
        texts=["alpha\nbeta\n","é中🙂\nnext","\n\nlast","no newline","a\r\nb\r\n",""]
        schedules=[(("readline",0),("readline",2),("read",1),("readline",-1),("read",-1)),
           (("readline",1),("readline",1),("readline",1),("read",-1)),
           (("read",2),("readline",2),("readline",5),("read",0),("read",-1)),
           (("readline",-1),("readline",-1),("readline",0),("readline",1),("read",-1)),
           (("readline",100),("read",1),("readline",2),("read",-1))]
        with TemporaryDirectory() as d:
            p=Path(d)/"data"
            for text in texts:
                p.write_bytes(text.encode())
                for mode in ("text","bytes"):
                    data=text if mode=="text" else text.encode()
                    for ops in schedules:
                        plan={"mode":mode,"data":text if mode=="text" else data.hex(),"operations":[list(o) for o in ops]}
                        with RecordedReader.memory(plan) as mem:
                            for method,size in ops:getattr(mem,method)(size)
                        with open(p,"r",encoding="utf8",newline="") if mode=="text" else open(p,"rb") as f:
                            record=RecordedReader(f,mode)
                            for method,size in ops:getattr(record,method)(size)
                        mock=RecordedReader(mock_open(read_data=data)(),mode)
                        for method,size in ops:getattr(mock,method)(size)
                        self.assertTrue(review_calls(plan,mem.events)["matched"])
                        self.assertEqual(mem.events,record.events)
                        result=review_calls(plan,mock.events);mock_bad+=not result["matched"];rows+=1
                        self.assertEqual(result["matched"],mock.events==record.events)
        self.assertEqual(rows,60)
        if sys.version_info[:3] in ((3,12,16),(3,13,5)):self.assertEqual(mock_bad,35)
    def test_actual_error_and_cli(self):
        plan={"mode":"text","data":"","operations":[["read",0]]}
        reader=RecordedReader.memory(plan);reader.close()
        with self.assertRaises(ValueError):reader.read(0)
        self.assertEqual(review_calls(plan,reader.events)["first_difference"]["field"],"error")
        with RecordedReader.memory(plan) as unsupported:
            with self.assertRaises(ValueError):unsupported.read(None)
            unsupported.read(0)
            with self.assertRaises(ValueError):_ = unsupported.events
        with TemporaryDirectory() as d:
            a=Path(d)/"plan.json";b=Path(d)/"events.json";a.write_text(json.dumps(plan))
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("file_read_call_receipt.py")),str(a),str(b),"--require-plan-sha256"]
            for events,status in [([{"method":"read","size":0,"status":"ok","value":""}],0),(reader.events,1),([{}],2)]:
                b.write_text(json.dumps(events))
                self.assertEqual(subprocess.run(cmd+[pin],capture_output=True).returncode,status)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
