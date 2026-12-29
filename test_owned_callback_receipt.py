import unittest
from owned_callback_receipt import invoke,review
class CallbackTests(unittest.TestCase):
    def test_outcomes_and_owner(self):
        rows=[]
        def fail():raise ValueError('secret fixture detail must not be copied')
        invoke('a','same',fail,rows.append)
        invoke('b','same',lambda:None,rows.append)
        expected=[{'owner':'a','call_id':'same','status':'error','error_type':'ValueError'}, {'owner':'b','call_id':'same','status':'ok','error_type':None}]
        self.assertTrue(review(expected,rows[::-1])['matched']);self.assertEqual(rows,expected)
        self.assertFalse(review(expected,rows[:1])['matched'])
        with self.assertRaises(ValueError):review(expected,rows+rows[:1])
        wrong=[dict(rows[0],owner='c'),rows[1]];self.assertEqual(review(expected,wrong)['missing_calls'],1)
    def test_sinks_and_base_exception_are_not_swallowed(self):
        rows=[]
        def interrupt():raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):invoke('a','x',interrupt,rows.append)
        self.assertEqual(rows,[])
        def sink(_):raise RuntimeError('delivery failed')
        with self.assertRaisesRegex(RuntimeError,'delivery failed'):invoke('a','x',lambda:None,sink)
        async def unsupported():pass
        with self.assertRaises(ValueError):invoke('a','x',unsupported,rows.append)
