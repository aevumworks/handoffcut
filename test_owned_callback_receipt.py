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

    def test_reservation_is_consumed_on_interruption(self):
        from owned_callback_receipt import FixedRoster
        row={'owner':'a','call_id':'1','status':'ok','error_type':None};fixed=FixedRoster([row]);effects=[]
        def stop():effects.append(1);raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):fixed.run('a','1',stop)
        with self.assertRaises(ValueError):fixed.run('a','1',stop)
        self.assertEqual(effects,[1]);self.assertEqual(fixed.receipt()['unsettled_calls'],1);self.assertFalse(fixed.receipt()['matched'])
