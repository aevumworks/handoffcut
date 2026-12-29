import itertools,unittest
from chat_stream_preflight import review
class ChatStreamPreflightTests(unittest.TestCase):
    def test_exhaustive(self):
        for streamed,disabled,local,limit in itertools.product((False,True),(False,True),(False,True),(None,-1,0,1,12)):
            p=dict(streamed_arguments=streamed,afc_disabled=disabled,local_callable_tools=local,max_remote_calls=limit)
            r=review(p)
            self.assertEqual(r["matched"],not (streamed and not disabled and local and (limit is None or limit>0)))
            self.assertFalse(r["tool_execution_authorized"])
    def test_missing_or_wrong_projection(self):
        p=dict(streamed_arguments=True,afc_disabled=False,local_callable_tools=True,max_remote_calls=None)
        for key in tuple(p):
            q=p.copy();q.pop(key)
            with self.assertRaises(ValueError):review(q)
        for value in (True,"0",0.0):
            with self.assertRaises(ValueError):review(dict(p,max_remote_calls=value))
