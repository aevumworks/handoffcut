"""Conservative exact HTTPS-origin containment for preflight observations."""
from urllib.parse import urlsplit
import re

def https_origin(url):
    if type(url) is not str or not url or len(url)>10000 or any(ord(c)<=32 or ord(c)>=127 for c in url) or "\\" in url:
        raise ValueError("unambiguous ASCII URL required")
    p=urlsplit(url)
    if p.scheme!="https" or p.username is not None or p.password is not None or p.fragment or p.hostname is None or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",p.hostname):
        raise ValueError("explicit HTTPS hostname only")
    if p.port not in (None,443) or p.netloc.lower() not in (p.hostname,p.hostname+":443"):
        raise ValueError("only default HTTPS port")
    return "https://"+p.hostname

def admitted(url,approved):
    if type(approved) is not str or https_origin(approved)!=approved:
        raise ValueError("approved canonical exact origin required")
    try:return https_origin(url)==approved
    except ValueError:return False
