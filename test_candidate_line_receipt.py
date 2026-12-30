import hashlib,json,unittest,unicodedata
from pathlib import Path
from candidate_line_receipt import bind

def sha(s):return hashlib.sha256(s).hexdigest()
class CandidateLineTests(unittest.TestCase):
    def test_independent_approval_and_stale_candidates(self):
        source="Straße\r\nSTRASSE\r\n".encode();query=b"strasse"
        search={"source_sha256":sha(source),"query_sha256":sha(query),
                "unicode_version":unicodedata.unidata_version,"spans":[[0,7],[9,16]]}
        approved={"source_sha256":sha(source),"spans":[{"start":2,"end":2,"old_lines":["STRASSE"]}]}
        self.assertTrue(bind(source,query,search,1,approved)["matched"])
        self.assertFalse(bind(source,query,search,0,approved)["matched"])
        self.assertFalse(bind(source,query,search,1,{**approved,"spans":[{"start":2,"end":2,"old_lines":["Straße"]}]})["matched"])
        for candidate in [{**search,"source_sha256":"0"*64},{**search,"query_sha256":"0"*64},{**search,"unicode_version":"old"},{**search,"spans":[[0,1]]}]:
            with self.assertRaises(ValueError):bind(source,query,candidate,0,approved)
        with self.assertRaises(ValueError):bind(source,query,search,True,approved)
        with self.assertRaises(ValueError):bind(source,query,search,1,{**approved,"spans":[]})
    def test_recorded_composition(self):
        r=json.loads(Path(__file__).with_name("examples").joinpath("gemini-fuzzy-edit","casefold-handoff-observed.json").read_text())
        self.assertTrue(r["source_unchanged"])
        self.assertEqual(r["search_hits"],2)
        self.assertEqual([x["both_match"] for x in r["cases"]],[True,False,False,False,False])
if __name__=="__main__":unittest.main()
