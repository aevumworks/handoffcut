"""Replay actual Markdown parser and exact source recovery on invented JSON."""
import hashlib
import json
from pathlib import Path
from markdown_json_envelope import encode,decode
ROOT=Path(__file__).resolve().parent
def replay():
    import markdown_it
    parser=markdown_it.MarkdownIt("commonmark")
    cases=json.loads((ROOT/"markdown-keyset-observed.json").read_text())["cases"]
    inputs=[json.dumps(c["data"],ensure_ascii=False,indent=2).encode() for c in cases]
    inputs += [b'{"number":9007199254740993,"zero":-0,"decimal":1.200e-20}',
               '{"猫":"🐈","text":"a,b | **literal**","empty":null}'.encode(),
               b'{"ticks":"``````","line":"a\\nb"}\n',
               b' { "ordered": [true, false, null] } \n',
               b'{"different":"<b>literal</b>","escaped":"\\u00e9"}']
    rows=[]
    for i,raw in enumerate(inputs):
        pin=hashlib.sha256(raw).hexdigest();wire=encode(raw);restored=decode(wire,pin)
        tokens=[t for t in parser.parse(wire.decode("utf-8")) if t.type=="fence"]
        rows.append({"index":i,"source_bytes":len(raw),"source_sha256":pin,"roundtrip":restored==raw,
                     "fences":len(tokens),"literal_content_matches":len(tokens)==1 and tokens[0].info=="json" and tokens[0].content.encode()==raw+b"\n"})
    return {"markdown_it":markdown_it.__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,separators=(",",":")))
