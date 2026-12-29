"""Select one explicitly final, completed structured message by owner.

Not a provider-authentication mechanism, tool authorization, or a generic
substitute for the SDK's documented convenience accessors.
"""
from response_format_receipt import review
import hashlib


def select_final(response, approved_format, transmitted_format):
    if type(getattr(response,"id",None)) is not str or not response.id:
        raise ValueError("response identity required")
    if getattr(response,"status",None)!="completed":
        raise ValueError("response not completed")
    items=getattr(response,"output",None)
    if type(items) is not list or not 1<=len(items)<=1024:
        raise ValueError("invalid output roster")
    ids=set(); finals=[]
    for item in items:
        id=getattr(item,"id",None)
        if type(id) is not str or not id or id in ids:
            raise ValueError("invalid or duplicate output identity")
        ids.add(id)
        if getattr(item,"type",None)=="message":
            phase=getattr(item,"phase",None)
            if phase not in ("commentary","final_answer"):
                raise ValueError("explicit phase required")
            if phase=="final_answer":
                finals.append(item)
    if len(finals)!=1:
        raise ValueError("exactly one explicit final message required")
    item=finals[0]
    parts=getattr(item,"content",None)
    if getattr(item,"role",None)!="assistant" or getattr(item,"status",None)!="completed" or type(parts) is not list or len(parts)!=1:
        raise ValueError("one completed assistant part required")
    part=parts[0]
    if getattr(part,"type",None)!="output_text" or getattr(part,"parsed",None) is None:
        raise ValueError("parsed text required")
    if type(approved_format) is not dict or approved_format.get("type")!="json_schema":
        raise ValueError("structured output required")
    # Use the parsed model's ordinary field projection (not its truthiness).
    parsed=part.parsed.model_dump(mode="json")
    result=review(approved_format,transmitted_format,part.text,parsed,exact_decimal=True)
    if not result["matched"]:
        raise ValueError("selected final projection differs")
    return {"response_id":response.id,"message_id":item.id,
            "text_sha256":hashlib.sha256(part.text.encode("utf-8")).hexdigest(),
            "parsed":parsed}
