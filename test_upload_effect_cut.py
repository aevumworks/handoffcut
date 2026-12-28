import unittest
from upload_effect_cut import review

def obs(start,committed=(),response=(),cancelled=(),batches=0):
    return dict(started=list(start),receiver_committed=list(committed),response_created=list(response),cancelled=list(cancelled),batch_requests=batches)
class CutTests(unittest.TestCase):
    def test_cancelled_receiver_effect_is_not_rollback(self):
        row=obs([1,2],[2],[],[2])
        r=review(row,row)
        self.assertEqual(r["receiver_committed_and_cancelled"],[2])
        self.assertEqual(r["receiver_committed_without_response"],[2])
        self.assertFalse(r["retry_authorized"])
    def test_post_return_and_unknown_separated(self):
        r=review(obs([1,2]),obs([1,2,3],[2,3],[2,3]))
        self.assertEqual(r["started_after_return"],[3])
        self.assertEqual(r["receiver_committed_after_return"],[2,3])
        self.assertEqual(r["started_without_observed_commit"],[1])
    def test_contradictions_refused(self):
        for a,b in [(obs([1,1]),obs([1])),(obs([1]),obs([])),(obs([1],[2]),obs([1])),
                (obs([True]),obs([1])),(obs([1],response=[1]),obs([1])),(obs([1],[1],[1],[1]),obs([1]))]:
            with self.assertRaises(ValueError):review(a,b)
