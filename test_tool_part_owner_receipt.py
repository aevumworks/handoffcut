import unittest
from tool_part_owner_receipt import review

def fr(id):
    return {"function_response":{"id":id,"response":{"result":{"text":"A"}}}}
def group(*parts,role="user"):
    return {"role":role,"parts":list(parts)}
def text(t):return {"text":t}
PLAN={"response_ids":["x","y"],"texts":["A","B"]}

class OwnerTest(unittest.TestCase):
    def test_correct_owner_and_order(self):
        self.assertTrue(review(PLAN,[group(fr("x"),fr("y"),text("A"),text("B")),group(text("artifact"))])["matched"])
        self.assertFalse(review(PLAN,[group(fr("x"),fr("y"),text("B"),text("A"))])["matched"])
    def test_wrong_duplicate_missing(self):
        for contents in ([group(fr("x"),fr("y")),group(text("A"),text("B"))],
                         [group(fr("x"),fr("y"),text("A"),text("B")),group(text("A"))],
                         [group(fr("x"),fr("y"),text("A"))],
                         [group(fr("x"),fr("y"),text("A"),text("B")),group(fr("x"))],
                         [group(fr("x"),fr("y"),fr("z"),text("A"),text("B"))]):
            self.assertFalse(review(PLAN,contents)["matched"])
    def test_invalid_plan(self):
        with self.assertRaises(ValueError):review({"response_ids":["x","x"],"texts":["A"]},[])
        with self.assertRaises(ValueError):review(PLAN,[{"role":"user","parts":None}])
