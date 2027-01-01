import json,unittest
from nullable_tool_rows import review,model_rows

ROWS=[{'id':'a','value':'null'},{'id':'b','value':None},{'id':'c','value':''}]
class TestRows(unittest.TestCase):
    def test_dual(self):
        obs={'content':[json.dumps(x) for x in ROWS],'structured':{'result':ROWS}};self.assertTrue(review(ROWS,obs)['matched'])
        obs['content']=obs['content'][:1]+obs['content'][2:];self.assertFalse(review(ROWS,obs)['matched'])
    def test_wrong_order(self):
        obs={'content':[json.dumps(x) for x in reversed(ROWS)],'structured':{'result':ROWS}};self.assertFalse(review(ROWS,obs)['matched'])
    def test_ambiguous(self):
        for b in (['null'],['{"id":"x","value":null,"value":"null"}'],['{"id":"x","value":null}','{"id":"x","value":null}']):
            with self.subTest(b=b),self.assertRaises(ValueError):model_rows(b)
    def test_actual_fixtures(self):
        from pathlib import Path
        from nullable_tool_rows import read
        root=Path(__file__).parent/'examples/nullable-tool-rows';rows=read(root/'approved.json','b0783e03f653e22a93d0ae1615f4a9be5a9227bcea4f9b98b0ba20338d29c7a5')
        self.assertTrue(review(rows,read(root/'native-keyed.json'))['matched'])
        self.assertFalse(review(rows,read(root/'synthetic-missing.json'))['matched'])
        with self.assertRaises(ValueError):review(rows,read(root/'native-positional.json'))
