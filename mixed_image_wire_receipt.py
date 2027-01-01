"""Compare ordered text and physically normalized inline image occurrences in one Gemini request."""
from image_wire_roster import decode,MAX_ENCODED
from image_display_orientation import display_review

def review_mixed(approved,body):
    """Approved list of ('text', str) or ('image', Pillow image); never fetch references."""
    if type(approved) is not list or not 1<=len(approved)<=32:
        raise ValueError("bounded approved occurrence roster")
    for entry in approved:
        if type(entry) not in (tuple,list) or len(entry)!=2 or entry[0] not in ("text","image") or (entry[0]=="text" and type(entry[1]) is not str):
            raise ValueError("approved part kind or text value")
    try:
        messages=body["contents"]
        if type(messages) is not list or len(messages)!=1 or messages[0]["role"]!="user":
            raise ValueError("one user message")
        rows=messages[0]["parts"]
        if type(rows) is not list or not 1<=len(rows)<=32:raise ValueError("bounded part list")
        parsed=[];total=0
        for row in rows:
            if type(row) is not dict:raise ValueError("part shape")
            if set(row)=={"text"} and type(row["text"]) is str:
                total+=len(row["text"].encode());parsed.append(("text",row["text"]))
            elif set(row)=={"inlineData"}:
                if type(row["inlineData"]) is not dict or set(row["inlineData"])!={"data","mime_type"}:raise ValueError("inline field shape")
                raw=decode(row["inlineData"]["data"],"gemini")
                mime=row["inlineData"]["mime_type"]
                total+=len(raw);parsed.append(("image",(raw,mime)))
            else:raise ValueError("unsupported part")
            if total>MAX_ENCODED:raise ValueError("extent")
        changes=[]
        for i,((kind,expected),(actual,value)) in enumerate(zip(approved,parsed)):
            if kind!=actual:changes.append({"ordinal":i,"field":"kind"})
            elif kind=="text":
                if expected!=value:changes.append({"ordinal":i,"field":"text"})
            elif kind=="image":
                if not display_review(expected,*value)["normalized_matches"]:changes.append({"ordinal":i,"field":"normalized_image"})
            else:raise ValueError("unsupported approved part")
        return {"matched":len(approved)==len(parsed) and not changes,"status":"compared","expected_parts":len(approved),"actual_parts":len(parsed),"differences":changes}
    except (KeyError,TypeError,IndexError,ValueError,OSError):
        return {"matched":False,"status":"unavailable"}
