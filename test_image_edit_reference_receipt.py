import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from image_edit_reference_receipt import review


class ImageReferenceReceipt(unittest.TestCase):
    def test_order_overlay_and_fail_closed_scope(self):
        refs=[{"file_id":"file-a"},{"image_url":"https://example.invalid/b"}]
        c={"schema":"handoffcut.image-edit-references.v1","references":{"images":refs,"mask":{"file_id":"file-m"}}}
        def observed(body):
            return [{"content_type":"application/json","body":body}]
        good={"images":refs,"mask":{"file_id":"file-m"},"prompt":"ignored"}
        self.assertTrue(review(c,observed(good))["matched"])
        for bad in [dict(good,images=refs[::-1]),dict(good,mask=None),
                    dict(good,markup={"file_id":"file-n"}),dict(good,image="legacy"),
                    dict(good,mask={"file_id":"file-m","image_url":"https://example.invalid/m"}),
                    dict(good,mask={"file_id":"file-other"})]:
            self.assertFalse(review(c,observed(bad))["matched"])
        self.assertFalse(review(c,[])["matched"])
        self.assertFalse(review(c,observed(good)*2)["matched"])
        self.assertFalse(review(c,[{"content_type":"multipart/form-data","body":good}])["matched"])

    def test_cli_contract_pin_and_no_reference_values(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            contract=root/"contract.json"; observed=root/"observed.json"
            refs={"images":[{"file_id":"file-original"}]}
            contract.write_text(json.dumps({"schema":"handoffcut.image-edit-references.v1","references":refs}))
            pin=hashlib.sha256(contract.read_bytes()).hexdigest()
            observed.write_text(json.dumps([{"content_type":"application/json","body":refs}]))
            args=[sys.executable,"-B","image_edit_reference_receipt.py",str(contract),str(observed),
                  "--require-contract-sha256",pin]
            r=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
            self.assertNotIn("file-original",r.stdout)
            observed.write_text("[]")
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)
            args[-1]="0"*64
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)

if __name__=="__main__":
    unittest.main()
