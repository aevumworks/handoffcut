import unittest
from stdout_stage_receipt import review_trace

def event(k,**fields):return {"kind":k,**fields}
def chunk(b):return event("stdout",data_hex=b.hex())
class StdoutReceipt(unittest.TestCase):
    def test_fragmented_line_then_exit_before_eof(self):
        r=review_trace([event("attempt"),chunk(b"pre"),event("checkpoint"),event("exit",code=0),chunk(b"\n"),event("stdout_eof")],b"pre\n")
        self.assertEqual(r["stage"],"partial_stdout_before_checkpoint");self.assertTrue(r["delivery_matches"])
    def test_progress_not_answer_and_missing_delivery(self):
        r=review_trace([event("stderr_progress"),event("checkpoint"),event("exit",code=0),event("stdout_eof")],b"expected")
        self.assertEqual(r["stage"],"stderr_only_before_checkpoint");self.assertFalse(r["delivery_matches"])
    def test_unobserved_eof_not_success(self):
        r=review_trace([event("checkpoint"),chunk(b"ok"),event("exit",code=0)],b"ok")
        self.assertFalse(r["delivery_matches"])
    def test_invalid_boundaries(self):
        for events in [[event("checkpoint"),event("stdout_eof"),chunk(b"a"),event("exit",code=0)],
                       [event("exit",code=0),event("checkpoint")],
                       [event("checkpoint"),event("checkpoint"),event("exit",code=0)],
                       [event("checkpoint"),event("stdout",data_hex="aa bb"),event("exit",code=0)]]:
            with self.assertRaises(ValueError):review_trace(events,b"")
