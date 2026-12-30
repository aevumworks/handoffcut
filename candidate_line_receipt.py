"""Bind a caseless search candidate to a separately approved exact source line."""
import hashlib,unicodedata
from exact_edit_span_receipt import review

def bind(source,query,search,ordinal,approved):
    if not isinstance(source,bytes) or not 1<=len(source)<=65536 or not isinstance(query,bytes) or not 1<=len(query)<=1024:
        raise ValueError("bounded source and query required")
    source.decode("utf-8","strict");needle=query.decode("utf-8","strict").casefold()
    if not isinstance(search,dict) or search.get("source_sha256")!=hashlib.sha256(source).hexdigest() or search.get("query_sha256")!=hashlib.sha256(query).hexdigest() or search.get("unicode_version")!=unicodedata.unidata_version:
        raise ValueError("stale or different search evidence")
    spans=search.get("spans")
    if not isinstance(spans,list) or not 1<=len(spans)<=4096 or type(ordinal) is not int or not 0<=ordinal<len(spans):
        raise ValueError("explicit candidate selection required")
    span=spans[ordinal]
    if not isinstance(span,list) or len(span)!=2 or any(type(x) is not int for x in span) or not 0<=span[0]<span[1]<=len(source):
        raise ValueError("invalid selected byte span")
    a,b=span;literal=source[a:b].decode("utf-8","strict")
    if literal.casefold()!=needle or not needle or "\n" in literal or "\r" in literal:
        raise ValueError("candidate is not a complete single-line literal match")
    if not isinstance(approved,dict) or not isinstance(approved.get("spans"),list) or len(approved["spans"])!=1:
        raise ValueError("exactly one independently approved line required")
    # Counting LF bytes is exact for UTF-8 and uniform LF/CRLF. The existing
    # receiver checks the full source digest and literal old line separately.
    line=source[:a].count(b"\n")+1
    result=review(source,approved,[{"start":line,"end":line}])
    return {**result,"candidate_line":line,"candidate_byte_range":[a,b]}


def bind_normalized(source,query,search,ordinal,approved,*,form):
    """Verify a selected whole-text normalized match, then the approved line.

    The original search roster need not be exhaustive; the selected span is
    checked independently. No edit authorization or source mutation occurs.
    """
    if type(source) is not bytes or not 1<=len(source)<=16384 or type(query) is not bytes or not 1<=len(query)<=1024 or form not in ('NFC','NFKC'):
        raise ValueError('bounded original source, query and explicit normalization form required')
    text=source.decode('utf8','strict');norm=lambda s:unicodedata.normalize(form,s);needle=norm(query.decode('utf8','strict'))
    if len(text)>1024 or not needle or type(search) is not dict or search.get('form')!=form or search.get('source_sha256')!=hashlib.sha256(source).hexdigest() or search.get('query_sha256')!=hashlib.sha256(query).hexdigest() or search.get('unicode_version')!=unicodedata.unidata_version:
        raise ValueError('stale or different normalization evidence')
    spans=search.get('spans')
    if type(spans) is not list or not 1<=len(spans)<=4096 or type(ordinal) is not int or not 0<=ordinal<len(spans):raise ValueError('explicit candidate selection required')
    span=spans[ordinal]
    if type(span) is not list or len(span)!=2 or any(type(x) is not int for x in span) or not 0<=span[0]<span[1]<=len(source):raise ValueError('selected byte span')
    a,b=span;left,old,right=(source[:a].decode('utf8','strict'),source[a:b].decode('utf8','strict'),source[b:].decode('utf8','strict'))
    if '\r' in old or '\n' in old or norm(old)!=needle or norm(left)+needle+norm(right)!=norm(text):raise ValueError('selected span is not separable in whole normalized text')
    if type(approved) is not dict or type(approved.get('spans')) is not list or len(approved['spans'])!=1:raise ValueError('exactly one independent line approval required')
    line=source[:a].count(b'\n')+1;result=review(source,approved,[{'start':line,'end':line}])
    return {**result,'candidate_line':line,'candidate_byte_range':[a,b],'form':form}
