import copy,json,unittest
from pathlib import Path
from openai_output_projection import project
DATA=json.loads((Path(__file__).parent/"openai-reuse-377-observed.json").read_text())
class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.raw=copy.deepcopy(DATA["approved"])
        self.dump=copy.deepcopy(DATA["observations"][2]["actual"])
    def test_known_fields(self):
        before=copy.deepcopy(self.dump)
        self.assertEqual(project(self.raw,self.dump),self.raw)
        self.assertEqual(before,self.dump)
    def test_conflict(self):
        self.dump[1]["async_"]=not self.dump[1]["async"]
        with self.assertRaises(ValueError):project(self.raw,self.dump)
    def test_kind_conflict(self):
        self.dump[1]["async_"]=0
        with self.assertRaises(ValueError):project(self.raw,self.dump)
    def test_changed_text(self):
        self.dump[0]["content"][0]["text"]="wrong"
        with self.assertRaises(ValueError):project(self.raw,self.dump)
    def test_explicit_null(self):
        self.raw[0]["phase"]=None;self.dump[0]["phase"]=None
        self.assertEqual(project(self.raw,self.dump),self.raw)
        del self.dump[0]["phase"]
        with self.assertRaises(ValueError):project(self.raw,self.dump)
    def test_extra_and_reorder(self):
        self.dump[0]["unapproved"]=True
        with self.assertRaises(ValueError):project(self.raw,self.dump)
        with self.assertRaises(ValueError):project(self.raw,list(reversed(self.dump)))
    def test_raw_reserved(self):
        self.raw[0]["content"][0]["parsed"]={"literal":1}
        with self.assertRaises(ValueError):project(self.raw,self.dump)
if __name__=="__main__":unittest.main()
