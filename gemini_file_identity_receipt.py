"""Read-only file metadata receipt comparing approved identity, GET path and returned name."""
import re

NAME = re.compile(r"files/[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?")
VERSIONS = {"v1", "v1beta"}


def approved_resource(name):
    if not isinstance(name,str) or not NAME.fullmatch(name):
        raise ValueError("expected canonical approved file resource name")
    return name


def check(approved, method, path, returned_name, *, api_version="v1beta"):
    name = approved_resource(approved)
    if api_version not in VERSIONS:
        raise ValueError("unsupported declared API version")
    route = method == "GET" and path == "/" + api_version + "/" + name
    receiver = isinstance(returned_name,str) and returned_name == name
    return {"request_route_matches":route,"returned_identity_matches":receiver,"matched":route and receiver}
