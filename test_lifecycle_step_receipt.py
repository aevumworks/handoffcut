import unittest
from lifecycle_step_receipt import observed,review,completed_events

class TestSteps(unittest.TestCase):
    def test_nested(self):
        p={'t':[['before'],['body'],['body','child'],['after']]};a={'t':[['body'],['body','child']]}
        self.assertFalse(review(p,a)['matched']);self.assertTrue(review(p,p)['matched'])
        self.assertFalse(review(p,{'t':list(reversed(p['t']))})['matched'])
    def test_parse(self):
        report={'suites':[{'specs':[{'title':'t','tests':[{'results':[{'status':'passed','steps':[{'title':'body','steps':[{'title':'child'}]}]}]}]}]}]}
        self.assertEqual(observed(report),{'t':[['body'],['body','child']]})
        report['suites'][0]['specs'][0]['tests'][0]['results'][0]['status']='skipped'
        with self.assertRaises(ValueError):observed(report)
    def test_incomplete(self):
        with self.assertRaises(ValueError):review({'t':[['a']]},{})
    def test_events(self):
        data={'t':[{'path':['a'],'complete':True}]}
        self.assertTrue(review({'t':[['a']]},completed_events(data))['matched'])
        data['t'][0]['complete']=False
        with self.assertRaises(ValueError):completed_events(data)
    def test_duplicate_json(self):
        from lifecycle_step_receipt import read
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x.json';f.write_text('{"t":[],"t":[]}')
            with self.assertRaises(ValueError):read(f)
