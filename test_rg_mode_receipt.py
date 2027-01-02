import hashlib,json,unittest
from pathlib import Path
from rg_mode_receipt import plan,compile_args,review

FIX=Path(__file__).parent

def approved(mode,paths,**kwargs):
    raw=json.dumps(dict(mode=mode,expected_paths=paths,**kwargs)).encode()
    return plan(raw,hashlib.sha256(raw).hexdigest())

class ModeTest(unittest.TestCase):
    def test_distinct_args(self):
        inventory=compile_args(approved('inventory',['a']))
        search=compile_args(approved('literal-match',['a'],literal='--files'))
        self.assertEqual(inventory[-3:],['--files','--','.'])
        self.assertEqual(search[-5:],['--files-with-matches','--fixed-strings','--','--files','.'])
        self.assertNotIn('--files-with-matches',inventory)
        self.assertNotIn('--files',search[:-2])

    def test_exact_nul_records(self):
        x=approved('inventory',['a','中文 空','line\nbreak'])
        good=b'./a\0'+ '中文 空\0line\nbreak\0'.encode()
        self.assertTrue(review(x,good,0)['matched'])
        self.assertEqual(review(x,b'a\0',0)['missing'],2)
        self.assertFalse(review(x,good+b'a\0',0)['matched'])
        self.assertFalse(review(x,good,1)['matched'])
        for raw in (b'a',b'../a\0',b'a\0\0',b'\xff\0'):
            with self.assertRaises(ValueError):review(x,raw,0)
        with self.assertRaises(ValueError):review(x,good,2)

    def test_empty_and_pin(self):
        x=approved('inventory',[])
        self.assertTrue(review(x,b'',1)['matched'])
        self.assertFalse(review(x,b'',0)['matched'])
        for raw in (b'{"mode":"inventory","mode":"inventory","expected_paths":[]}',
                    b'{"mode":"inventory","expected_paths":["a"],"literal":"stale"}'):
            with self.assertRaises(ValueError):plan(raw,hashlib.sha256(raw).hexdigest())
        with self.assertRaises(ValueError):plan(b'{}','0'*64)

    def test_native_captures(self):
        all_paths={'subset':['.hidden','a.txt','nested/plain.txt','nested/中文 空.txt'],
                   'all':['a.txt','line\nbreak.txt','nested/x.txt'],
                   'none':['a.txt','nested/x.txt'],'empty':[]}
        matches={'subset':['a.txt','nested/中文 空.txt'],'all':all_paths['all'],'none':[],'empty':[]}
        for name in ('rg-mode-1520-observed.json','rg-mode-1600-observed.json'):
            rows=json.loads((FIX/name).read_text(encoding='utf8'))['rows']
            self.assertEqual(len(rows),24)
            for r in rows:
                case=r['case'];fixture=r['fixture']
                if case=='inventory_then_list':
                    self.assertEqual((r['status'],r['verdict'],r['paths']),(2,2,[]))
                elif case in ('compiled_inventory','list_then_inventory'):
                    self.assertEqual(r['paths'],sorted(all_paths[fixture]))
                    self.assertEqual(r['status'],0 if all_paths[fixture] else 1)
                    self.assertEqual(r['verdict'],0)
                elif case=='compiled_no_match':
                    self.assertEqual((r['status'],r['verdict'],r['paths']),(1,0,[]))
                else:
                    self.assertEqual(r['paths'],sorted(matches[fixture]))
                    self.assertEqual(r['status'],0 if matches[fixture] else 1)
                    self.assertEqual(r['verdict'],int(case=='stale_query' and fixture in ('subset','none')))

    def test_downloadable_receipts(self):
        root=FIX/'rg-mode-demo';b=(root/'approved.json').read_bytes()
        x=plan(b,hashlib.sha256(b).hexdigest())
        self.assertTrue(review(x,(root/'inventory.nul').read_bytes(),0)['matched'])
        self.assertEqual(review(x,(root/'stale-query.nul').read_bytes(),0)['missing'],2)
