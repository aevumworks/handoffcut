"""Actual configparser assignment and lookup comparison with a syntax adapter."""
import configparser
import json
import re
import sys
from interpolation_scan import BasicChecked,ExtendedChecked,scan

def replay():
    rows=[]
    for mode,native,adapter,mark,refs in (
      ("basic",configparser.BasicInterpolation,BasicChecked,"%",["%(a)s","%(%%)s","%(x%%y)s"]),
      ("extended",configparser.ExtendedInterpolation,ExtendedChecked,"$",["${a}","${$$}","${x$$y}","${other:$$}"]),
    ):
        def parser(cls):
            cp=configparser.ConfigParser(interpolation=cls())
            cp.add_section("s");cp.add_section("other")
            for section in ("s","other"):
                for key,value in (("a","value"),(mark*2,"special"),("x"+mark*2+"y","middle")):
                    cp.set(section,key,value)
            return cp
        cases=[]
        for ref in refs:
            cases.append((ref,None));cases.append(("前"+mark*2+"-"+ref+"end",None))
            cases.append((ref+mark+"bad",len(ref)))
            cases.append(("前"+mark*2+ref+mark,len("前"+mark*2+ref)))
        cases.extend([(mark,0),("abc"+mark+"bad",3),(mark*2,None),(mark*3,2),("literal",None)])
        for value,expected_error in cases:
            err=scan(value,mode)
            assert err==expected_error,(mode,value,err,expected_error)
            old=parser(native)
            try:
                old.set("s","ref",value)
                original_set={"accepted":True}
            except ValueError as exc:
                m=re.search(r"at position (\d+)",str(exc))
                original_set={"accepted":False,"position":int(m.group(1)) if m else None}
            fixed=parser(adapter)
            try:
                fixed.set("s","ref",value)
                assert err is None
                output=fixed.get("s","ref")
                # Actual configuration reader bypasses before_set; its lookup
                # is a separate oracle for the selected valid references.
                reader=parser(native)
                reader.read_string("[s]\nref = "+value)
                assert output==reader.get("s","ref")
                got={"accepted":True,"value":output}
            except ValueError:
                assert err is not None
                got={"accepted":False,"position":err}
            rows.append({"mode":mode,"input":value,"native":original_set,"checked":got})
    return {"python":f"{sys.version_info.major}.{sys.version_info.minor}","cases":len(rows),"native_differences":sum(r["native"]!={k:v for k,v in r["checked"].items() if k!="value"} for r in rows),"rows":rows}
if __name__=="__main__":print(json.dumps(replay(),ensure_ascii=True,sort_keys=True,indent=2))
