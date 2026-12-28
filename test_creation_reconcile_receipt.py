import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from creation_reconcile_receipt import assess, review

C = dict(operation_id="op", input_file_id="file-1", endpoint="/v1/responses", completion_window="24h")


def row(ident, **change):
    return dict(C, id=ident, **{}) | change


def listing(rows, complete=True):
    return dict(operation_id="op", listing_complete=complete, objects=rows)


class CreationReceiptTests(unittest.TestCase):
    def test_distinct_objects_and_wrong_intent(self):
        for rows, complete, verdict in [
            ([row("1")], True, "one_observed"),
            ([row("1"), row("2")], False, "multiple_observed"),
            ([row("1"), row("2", input_file_id="wrong")], True, "conflicting_intent"),
            ([row("1", operation_id=None)], True, "none_observed"),
            ([row("1"), row("1")], True, "listing_unverified"),
            ([row("1")], False, "listing_unverified"),
            ([], True, "none_observed"),
            ([], False, "listing_unverified"),
        ]:
            with self.subTest(verdict=verdict):
                result=assess(C, listing(rows,complete))
                self.assertEqual(result["verdict"],verdict)
                self.assertFalse(result["retry_authorized"])
                self.assertFalse(result["reuse_authorized"])

    def test_wrong_operation_pin_and_malformed_rows(self):
        c=json.dumps(C).encode()
        obs=json.dumps(listing([row("1")])).encode()
        self.assertEqual(review(c,obs,hashlib.sha256(c).hexdigest())["verdict"],"one_observed")
        with self.assertRaises(ValueError):
            review(c,obs,"0"*64)
        with self.assertRaises(ValueError):
            assess(C,dict(listing([]),operation_id="other"))
        for bad in ({"id":"1"}, row("1",operation_id=[]), row("",operation_id="op")):
            with self.assertRaises(ValueError):
                assess(C,listing([bad]))

    def test_cli_never_approves_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            c=root/"intent.json";o=root/"objects.json"
            c.write_bytes(json.dumps(C).encode())
            pin=hashlib.sha256(c.read_bytes()).hexdigest()
            for rows,code in (([row("1")],0),([],1),([row("1"),row("2")],1)):
                o.write_bytes(json.dumps(listing(rows)).encode())
                proc=subprocess.run([sys.executable,"-S","-B",
                    str(Path(__file__).with_name("creation_reconcile_receipt.py")),
                    str(c),str(o),"--require-contract-sha256",pin],capture_output=True)
                self.assertEqual(proc.returncode,code)
                self.assertFalse(json.loads(proc.stdout)["retry_authorized"])
