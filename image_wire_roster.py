"""Ordered inline-image pixel receipt for a captured single-user request."""
import base64
from image_part_pixels import review

MAX_IMAGES=16
MAX_ENCODED=8*1024*1024


def decode(data, provider):
    if type(data) is not str or not 0<len(data)<=MAX_ENCODED:
        raise ValueError("bounded base64 field required")
    return base64.b64decode(data,altchars=b"-_" if provider=="gemini" else None,validate=True)


def parts(body,provider):
    # Narrow supported capture shape: one message, only inline image
    # parts, no references or remote fetches.
    if provider=="gemini":
        messages=body["contents"]
        if type(messages) is not list or len(messages)!=1 or messages[0]["role"]!="user":
            raise ValueError("one user message required")
        rows=messages[0]["parts"]
    elif provider=="openai":
        messages=body["input"]
        if type(messages) is not list or len(messages)!=1 or messages[0]["role"]!="user":
            raise ValueError("one user message required")
        rows=messages[0]["content"]
    else:
        raise ValueError("unsupported capture provider")
    if type(rows) is not list or not 1<=len(rows)<=MAX_IMAGES:
        raise ValueError("bounded inline roster required")
    result=[]
    total=0
    for item in rows:
        if provider=="gemini":
            if type(item) is not dict or set(item)!={"inlineData"}:
                raise ValueError("inline images only")
            data=item["inlineData"]
            encoded,mime=data["data"],data["mime_type"]
        else:
            if type(item) is not dict or item.get("type")!="input_image":
                raise ValueError("inline images only")
            url=item.get("image_url")
            if type(url) is not str:
                raise ValueError("data URL required")
            head,sep,encoded=url.partition(",")
            if not sep or head not in ("data:image/png;base64","data:image/jpeg;base64"):
                raise ValueError("explicit PNG/JPEG data URL required")
            mime=head[5:-7]
        raw=decode(encoded,provider)
        total+=len(raw)
        if total>MAX_ENCODED or mime not in ("image/png","image/jpeg"):
            raise ValueError("image roster extent or mime")
        result.append((raw,mime))
    return result


def review_roster(approved,body,provider):
    if type(approved) is not list or not 1<=len(approved)<=MAX_IMAGES:
        raise ValueError("ordered approved images required")
    try:
        captured=parts(body,provider)
        comparisons=[review(im,raw,mime) for im,(raw,mime) in zip(approved,captured)]
    except (KeyError,TypeError,IndexError,ValueError,OSError):
        return {"matched":False,"status":"unavailable","approved_count":len(approved)}
    differences=[{"ordinal":i,"fields":r["differences"]} for i,r in enumerate(comparisons) if not r["matched"]]
    return {"matched":len(captured)==len(approved) and not differences,
            "status":"compared","approved_count":len(approved),"observed_count":len(captured),
            "different_images":differences}
