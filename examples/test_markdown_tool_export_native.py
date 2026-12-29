import hashlib
import json
import unittest

from markdown_tool_export_receipt import review


def source(parts):
    return json.dumps([{"role":"model","parts":parts}]).encode()


def block(value):
    return ("## MODEL ✨\n\n**Tool Command**:\n```json\n"+json.dumps(value)+"\n```\n").encode()


class MarkdownExportTests(unittest.TestCase):
    def check(self,a,b):
        return review(a,b,hashlib.sha256(a).hexdigest())

    def test_exact_structure_and_same_count_changes(self):
        value={"name":"fictional","args":{"flag":True,"count":1}}
        a=source([{"functionCall":value}])
        b=block(value)
        self.assertTrue(self.check(a,b)["matched"])
        self.assertFalse(self.check(a,b.replace(b"true",b"1"))["matched"])
        self.assertFalse(self.check(a,b.replace(b"fictional",b"wrong"))["matched"])
        self.assertFalse(self.check(a,b.replace(b'"count": 1',b'"count": 1, "count": 1'))["matched"])
        self.assertFalse(self.check(a,b.replace(b"MODEL",b"USER"))["matched"])
        self.assertFalse(self.check(a,b[:-4])["matched"])
        self.assertFalse(self.check(a,b"\n".join(b"> "+line for line in b.splitlines()))["matched"])

    def test_source_marker_ambiguity_and_pin(self):
        a=source([{"text":"**Tool "},{"text":"Command**:"}])
        with self.assertRaises(ValueError):
            self.check(a,b"")
        a=source([{"functionCall":{"name":"fictional"}}])
        with self.assertRaises(ValueError):
            review(a,block({"name":"fictional"}),"0"*64)
