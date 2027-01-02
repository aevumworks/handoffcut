import unittest
from portable_artifact_guard import payload,receipt,save_verified

class Part:
    def __init__(self,data):self.data=data
    def model_dump(self,**kwargs):return self.data

class Service:
    def __init__(self,returned):self.returned=returned;self.saved=[]
    async def save_artifact(self,**kwargs):self.saved.append(kwargs);return 5
    async def load_artifact(self,**kwargs):return self.returned

class ArtifactTest(unittest.IsolatedAsyncioTestCase):
    def test_selected_payload_identity(self):
        self.assertEqual(payload({"text":""})["length"],0)
        self.assertTrue(receipt({"text":"中文"},{"text":"中文"})["matched"])
        self.assertFalse(receipt({"text":"x"},{"inline_data":{"data":b"x","mime_type":"text/plain"}})["matched"])
        inline={"inline_data":{"data":b"x","mime_type":"a/b"}}
        self.assertFalse(receipt(inline,{"inline_data":{"data":b"x","mime_type":"c/d"}})["matched"])
    def test_unavailable_shapes(self):
        for raw in ({},{"file_data":{}},{"text":None},{"text":"a","inline_data":{"data":b"x","mime_type":"a/b"}},{"inline_data":{"data":b"","mime_type":"a/b"}},{"inline_data":{"mime_type":"a/b"}},{"inline_data":{"data":b"x"}},{"inline_data":{"data":"x","mime_type":"a/b"}}):
            with self.assertRaises(ValueError):
                payload(raw)
    async def test_preflight_blocks_before_save(self):
        service=Service(None)
        with self.assertRaises(ValueError):
            await save_verified(service,artifact=Part({"inline_data":{"data":b"","mime_type":"a/b"}}),app_name="a",user_id="u",session_id="s",filename="f")
        self.assertEqual(service.saved,[])
    async def test_verified_and_missing_readback(self):
        part=Part({"text":"x"})
        for returned,matched in ((Part({"text":"x"}),True),(Part({"text":"y"}),False),(None,False)):
            service=Service(returned)
            kwargs=dict(artifact=part,app_name="a",user_id="u",session_id="s",filename="f")
            if matched:
                self.assertEqual((await save_verified(service,**kwargs))["version"],5)
            else:
                with self.assertRaises(ValueError):
                    await save_verified(service,**kwargs)
            self.assertEqual(len(service.saved),1)
