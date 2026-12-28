"""Bounded loss-of-transport receipt without exception messages or requests."""
NETWORK_NAMES = frozenset({"ConnectError","ReadError","WriteError","CloseError",
                           "ConnectTimeout","ReadTimeout","WriteTimeout","PoolTimeout",
                           "RemoteProtocolError","LocalProtocolError","NetworkError"})


def project(error, *, phase):
    if phase not in ("connect","call","list"):
        raise ValueError("unknown failure phase")
    if not isinstance(error, BaseException):
        raise ValueError("expected exception")
    seen=set()
    stack=[error]
    labels=set()
    truncated=False
    while stack:
        x=stack.pop()
        if id(x) in seen:
            continue
        if len(seen)>=64:
            truncated=True
            break
        seen.add(id(x))
        if isinstance(x,BaseExceptionGroup):
            labels.add("exception_group")
            children=x.exceptions
            if len(children)>64:
                truncated=True
            stack.extend(children[:64])
        else:
            kind=type(x)
            if kind.__module__.split(".")[0] in ("httpx","httpx2") and kind.__name__ in NETWORK_NAMES:
                labels.add("network_error")
            elif kind.__module__.split(".")[0]=="mcp" and kind.__name__=="ConnectionClosedError":
                labels.add("connection_closed")
            else:
                labels.add("other_error")
        if x.__cause__ is not None:stack.append(x.__cause__)
        if x.__context__ is not None:stack.append(x.__context__)
    return {"phase":phase,"categories":sorted(labels),"truncated":truncated,
            "operation_state":"uncertain" if phase=="call" else "not_assessed",
            "retry_authorized":False}
