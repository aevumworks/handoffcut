import ast,json,sys
from ast_source_receipt import review
records=[]
for prefix in ("with","async with"):
 for expr in ["ctx","(ctx,)","(ctx, other)","((ctx,), other)","()","(ctx, (other, third))","[ctx, other]"]:
  for as_target in (""," as bound"):
   for wrap in ("direct","extra"):
    text=f"{prefix} {expr if wrap=='direct' else '('+expr+')'}{as_target}:\n    pass\n"
    a=ast.parse(text,type_comments=True)
    out=ast.unparse(a)
    try:b=ast.parse(out,type_comments=True)
    except SyntaxError:
     b=None
    if b is not None:
     checked=review(text.encode(),out.encode())
     assert checked["matched"]==(ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False))
    records.append({"source":text,"unparsed":out,"before_items":len(a.body[0].items),"after_items":len(b.body[0].items) if b else None,"equivalent":b is not None and ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)})
print(json.dumps({"python":sys.version.split()[0],"records":records},indent=2,sort_keys=True))
