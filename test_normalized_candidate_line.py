import hashlib,json,unicodedata,unittest
from pathlib import Path
from candidate_line_receipt import bind_normalized

def sha(v):return hashlib.sha256(v).hexdigest()
class NormalizedCandidate(unittest.TestCase):
    def test_context_not_isolated_and_exact_line(self):
        source='e\u0301\r\ne\r\n'.encode();q=b'e';r={'source_sha256':sha(source),'query_sha256':sha(q),'unicode_version':unicodedata.unidata_version,'form':'NFC','spans':[[5,6]]};p={'source_sha256':sha(source),'spans':[{'start':2,'end':2,'old_lines':['e']}]}
        self.assertTrue(bind_normalized(source,q,r,0,p,form='NFC')['matched'])
        for bad in [{**r,'spans':[[0,1]]},{**r,'form':'NFKC'},{**r,'source_sha256':'0'*64},{**r,'query_sha256':'0'*64}]:
            with self.assertRaises(ValueError):bind_normalized(source,q,bad,0,p,form='NFC')
    def test_actual_recorded_composition(self):
        r=json.loads(Path(__file__).with_name('examples').joinpath('gemini-fuzzy-edit','normalization-handoff-observed.json').read_text());self.assertEqual((r['normalized_hits'],r['mapped_hits'],r['unmapped_hits']),(3,2,1));self.assertTrue(r['source_unchanged']);self.assertTrue(r['forged_context_refused']);self.assertEqual([x['both_match'] for x in r['cases']],[True,False,False,False,False])
