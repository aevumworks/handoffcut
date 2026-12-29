import unittest
from websocket_send_receipt import review
class SendReceipt(unittest.TestCase):
    def test_local_success_is_not_receiver_evidence(self):
        ids=['a','b'];attempts=[{'id':'a','generation':1,'state':'uncertain'},{'id':'b','generation':2,'state':'returned'}]
        r=review(ids,ids,attempts,['b']);self.assertFalse(r['matched']);self.assertEqual(r['states'],{'receiver_observed':1,'uncertain_write':1})
        self.assertTrue(review(ids,ids,attempts,ids)['matched'])
        self.assertFalse(review(ids,ids,attempts+attempts[:1],ids)['matched'])
        self.assertFalse(review(ids,ids,attempts,ids+ids[:1])['matched'])
        self.assertFalse(review(ids,ids,attempts[1:],ids)['matched'])
        self.assertEqual(review(['a'],['a'],[],[])['states'],{'admitted_without_attempt':1})
        self.assertEqual(review(['b'],['b'],attempts[1:],[])['states'],{'local_return_unconfirmed':1})
        with self.assertRaises(ValueError):review(ids,ids,attempts,['unknown'])
