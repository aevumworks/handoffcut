import unittest
from trace_scope_receipt import review

def event(phase, name, before, after):
    return dict(scope="trace",processor=name,phase=phase,before=before,after=after)

APPROVED=[["trace","A"],["trace","B"]]
START=[event("start","A","root","A"),event("start","B","A","B")]

class ContextScopeTests(unittest.TestCase):
    def test_reverse_order(self):
        self.assertTrue(review(START+[event("end","B","B","A"),event("end","A","A","root")],APPROVED)["matched"])
    def test_forward_and_missing(self):
        self.assertFalse(review(START+[event("end","A","B","root"),event("end","B","root","A")],APPROVED)["matched"])
        self.assertFalse(review(START+[event("end","B","B","A")],APPROVED)["matched"])
    def test_root_restored_but_orphan(self):
        result=review(START+[event("orphan","C","B","B"),event("end","B","B","A"),event("end","A","A","root")],APPROVED)
        self.assertFalse(result["matched"])
        self.assertEqual(result["final_context"],"root")
        self.assertEqual(result["issues"],[{"at":2,"kind":"end_without_start"}])
