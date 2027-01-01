import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from search_scope_receipt import select,review
ROOT=Path(__file__).resolve().parent

class ScopeTests(unittest.TestCase):
    def test_known_root_and_nested_matches(self):
        paths=['app.ts','src/a.ts','src/b.tsx','src/ui/c.ts','srcx/a.ts','中文 目录/a.ts']
        self.assertEqual(select(paths,'*.{ts,tsx}'),sorted(paths))
        self.assertEqual(select(paths,'**/*.ts'),sorted(p for p in paths if p.endswith('.ts')))
        self.assertEqual(select(paths,'src/**'),sorted(p for p in paths if p.startswith('src/')))
        self.assertEqual(select(['src','src/a.ts'],'src/**'),['src/a.ts'])
        self.assertEqual(select(paths,'src/**/*.ts'),['src/a.ts','src/ui/c.ts'])
        self.assertEqual(select(paths,'src/*.ts'),['src/a.ts'])
        r=review(paths,'src/*.ts',['src/ui/c.ts']);self.assertEqual(r['missing'],['src/a.ts']);self.assertEqual(r['extra'],['src/ui/c.ts'])

    def test_independent_deep_roster(self):
        paths=[f'{"src/"*d}file{i}.{ext}' for d in range(8) for i in range(20) for ext in ('ts','tsx','md')]
        for d in range(1,7):
            for i in range(20):
                pattern='src/'*d+f'**/file{i}.{{ts,tsx}}'
                expected=sorted(p for p in paths if p.count('/')>=d and p.split('/')[-1] in (f'file{i}.ts',f'file{i}.tsx'))
                self.assertEqual(select(paths,pattern),expected)

    def test_actual_files_cli_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/'plan.json';b=root/'observed.json'
            plan={'matching_paths':['root.ts','src/a.ts'],'include_pattern':'**/*.ts'}
            a.write_bytes(json.dumps(plan).encode());pin=hashlib.sha256(a.read_bytes()).hexdigest();before=a.read_bytes()
            cmd=[sys.executable,'-S','-B',str(ROOT/'search_scope_receipt.py'),str(a),str(b),'--require-plan-sha256']
            for data,p,code in [(['root.ts','src/a.ts'],pin,0),(['src/a.ts'],pin,1),(['root.ts','root.ts'],pin,2),(['src/a.ts'],'0'*64,2)]:
                b.write_bytes(json.dumps(data).encode());old=b.read_bytes();r=subprocess.run([*cmd,p],capture_output=True,timeout=15)
                self.assertEqual(r.returncode,code,r.stderr);self.assertEqual((a.read_bytes(),b.read_bytes()),(before,old))
        for bad in ('../*.ts','src/[a].ts','src/ab**','src/{..,a}','src/{a,}','/foo'):
            with self.assertRaises(ValueError):select(['src/a.ts'],bad)
        with self.assertRaises(ValueError):select(['../a.ts'],'*.ts')

    def test_pinned_scope_observations(self):
        raw=(ROOT/'search-scope-observed.json').read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),'f36ff556f959f1476a622b86a8d39d494face2c968cdc7483db401ddeedd05f6')
        x=json.loads(raw);self.assertEqual(len(x['rows']),36)
        for item in x['rows']:
            r=review(x['paths'],item['pattern'],item['observed']);self.assertEqual(r,{k:item[k] for k in r})
        self.assertEqual(sum(not r['accepted'] for r in x['rows']),13)

if __name__=='__main__':unittest.main()
