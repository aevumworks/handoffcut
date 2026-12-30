"""Actual pinned ByteBoundary normalization candidate plus independent exact line delivery."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from candidate_line_receipt import bind_normalized
from exact_edit_span_receipt import review_delivery


def run(byteboundary):
    locator=Path(byteboundary)/'normalization_span_receipt.py'
    if hashlib.sha256(locator.read_bytes()).hexdigest()!='0c083166c388bf93bf3ecaafa07603b3250ab8e72c94fda8c34937376f2c9203':raise ValueError('pinned locator mismatch')
    source='ﬃ tag=old\r\nfi tag=old\r\nｆｉ tag=old\r\ne\u0301 tag=old\r\ne tag=old\r\n'.encode();pin=hashlib.sha256(source).hexdigest();query=b'fi'
    approved={'source_sha256':pin,'spans':[{'start':2,'end':2,'old_lines':['fi tag=old']}]}
    delivery={'source_sha256':pin,'spans':[{**approved['spans'][0],'new_lines':['fi tag=new']}]}
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);a=d/'原始 文本.txt';b=d/'query.txt';a.write_bytes(source);b.write_bytes(query)
        def locate(q,form):
            b.write_bytes(q);r=subprocess.run([sys.executable,'-S','-B',str(locator),str(a),str(b),'--form',form,'--require-source-sha256',pin],check=True,capture_output=True);return json.loads(r.stdout)
        result=locate(query,'NFKC');assert result['normalized_hits']==3 and result['unmapped_hits']==1
        good=source.replace(b'fi tag=old',b'fi tag=new');wrong=source.replace('ｆｉ tag=old'.encode(),'ｆｉ tag=new'.encode());both=good.replace('ｆｉ tag=old'.encode(),'ｆｉ tag=new'.encode());rows=[]
        for name,ordinal,out in [('approved',0,good),('other_normalized_match',1,wrong),('right_line_wrong_delivery',0,wrong),('extra_change',0,both),('unchanged',0,source)]:
            r=bind_normalized(source,query,result,ordinal,approved,form='NFKC');f=review_delivery(source,delivery,out);rows.append({'case':name,'candidate_line':r['candidate_line'],'range_matches':r['matched'],'delivery_matches':f['matched'],'both_match':r['matched'] and f['matched']})
        # An independently verified literal e by itself is not a separable
        # candidate in the composed e+acute line. Even a forged candidate
        # with matching source/query metadata must be refused by the receiver.
        q=b'e';search=locate(q,'NFC');start=source.index('e\u0301'.encode());forged={**search,'spans':[[start,start+1]]};approved4={'source_sha256':pin,'spans':[{'start':4,'end':4,'old_lines':['e\u0301 tag=old']}]}
        refused=False
        try:bind_normalized(source,q,forged,0,approved4,form='NFC')
        except ValueError:refused=True
        assert refused
        return {'normalized_hits':result['normalized_hits'],'mapped_hits':len(result['spans']),'unmapped_hits':result['unmapped_hits'],'forged_context_refused':refused,'source_unchanged':a.read_bytes()==source,'cases':rows}
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
