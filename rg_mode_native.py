"""Reproduce two modes against known disposable text fixtures."""
import argparse,json,subprocess,tempfile
from pathlib import Path
from rg_mode_receipt import compile_args,review

FIXTURES={
    'subset':{'a.txt':'needle','nested/plain.txt':'plain','nested/中文 空.txt':'needle','.hidden':'plain'},
    'all':{'a.txt':'needle','line\nbreak.txt':'needle','nested/x.txt':'needle'},
    'none':{'a.txt':'plain','nested/x.txt':'plain'},
    'empty':{},
}
BASE=['--no-config','--null','--no-ignore','--hidden']

def replay(binary):
    binary=str(Path(binary).resolve())
    version=subprocess.check_output([binary,'--version']).decode().splitlines()[0]
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for name,files in FIXTURES.items():
            root=Path(tmp)/name;root.mkdir()
            for p,value in files.items():
                target=root/p;target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text(value+'\n',encoding='utf8')
            inventory=dict(mode='inventory',expected_paths=sorted(files))
            match=dict(mode='literal-match',literal='needle',expected_paths=sorted(p for p,v in files.items() if v=='needle'))
            empty=dict(mode='literal-match',literal='absent',expected_paths=[])
            cases=[('compiled_inventory',inventory,compile_args(inventory)),
                   ('compiled_match',match,compile_args(match)),
                   ('compiled_no_match',empty,compile_args(empty)),
                   ('list_then_inventory',inventory,BASE+['-l','--files','--','.']),
                   ('inventory_then_list',inventory,BASE+['--files','-l']),
                   ('stale_query',inventory,BASE+['--files','-l','needle','.'])]
            for case,x,args in cases:
                r=subprocess.run([binary,*args],cwd=root,stdin=subprocess.DEVNULL,capture_output=True,timeout=10)
                try:verdict=0 if review(x,r.stdout,r.returncode)['matched'] else 1
                except ValueError:verdict=2
                rows.append(dict(fixture=name,case=case,status=r.returncode,verdict=verdict,
                                 paths=sorted(p.decode().removeprefix('./') for p in r.stdout.split(b'\0')[:-1])))
    return dict(version=version,rows=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('binary');a=p.parse_args()
    print(json.dumps(replay(a.binary),ensure_ascii=False,sort_keys=True,indent=2))
