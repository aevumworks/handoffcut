import unittest
from gemini_markdown_tool_receipt import compare
H=[{"role":"model","parts":[{"functionCall":{"name":"a","args":{}}},{"functionCall":{"name":"b","args":{}}}]}]
def block(name):return '**Tool Command**:\n```json\n{"name":"'+name+'","args":{}}\n```'
class ReceiptTests(unittest.TestCase):
    def test_separate_or_merged(self):
        self.assertTrue(compare(H,block("a")+"\n\n"+block("b"))["matched"])
        self.assertFalse(compare(H,block("a")+block("b"))["matched"])
        self.assertFalse(compare(H,block("b")+"\n\n"+block("a"))["matched"])
    def test_payload_and_duplicate(self):
        self.assertFalse(compare(H,block("a")+"\n\n"+block("b").replace("{}","{\"value\":1}"))["matched"])
        self.assertFalse(compare(H,block("a")+"\n\n"+block("b").replace('"name":"b"','"name":"b","name":"b"'))["matched"])
    def test_plain_text_conflict_refused(self):
        with self.assertRaises(ValueError):compare([{"parts":[{"text":"**Tool "},{"text":"Command**:"}]}],block("a"))
        with self.assertRaises(ValueError):compare([{"parts":[{"text":"```json"}]}],block("a"))
if __name__=="__main__":unittest.main()
