"""Review observed TLS setup calls under an explicit nonblocking connection policy."""
def review(events, expected_clients):
    if (not isinstance(events,list) or len(events)>10000 or type(expected_clients) is not int
            or not 1<=expected_clients<=10000):
        raise ValueError("bounded event list and expected connection count required")
    connected=0;loop_loads=0;off_loop_loads=0;issues=[]
    for i,e in enumerate(events):
        if not isinstance(e,dict) or e.get("kind") not in ("trust_load","connected"):
            raise ValueError("unknown TLS observation")
        if e["kind"]=="trust_load":
            if set(e)!={"kind","operation","on_event_loop"} or type(e["on_event_loop"]) is not bool or e["operation"] not in ("default_certs","verify_locations"):
                raise ValueError("invalid trust load observation")
            if e["on_event_loop"]:
                loop_loads+=1;issues.append({"index":i,"reason":"trust_load_on_event_loop"})
            else:off_loop_loads+=1
        else:
            if set(e)!={"kind","verified_tls","hostname_check"} or type(e["verified_tls"]) is not bool or type(e["hostname_check"]) is not bool:
                raise ValueError("invalid connected observation")
            connected+=1
            if not(e["verified_tls"] and e["hostname_check"]):
                issues.append({"index":i,"reason":"verification_not_proven"})
    if connected!=expected_clients:
        issues.append({"reason":"connection_count_mismatch"})
    return {"matched":not issues,"connected":connected,"loop_loads":loop_loads,
            "off_loop_loads":off_loop_loads,"issues":issues}
