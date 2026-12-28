"""Check an explicitly declared shared context-stack lifecycle."""
def review(events, approved_starts, root="root"):
    if not isinstance(events, list) or len(events) > 10000 or not isinstance(approved_starts, list):
        raise ValueError("expected bounded event and start arrays")
    stack = []
    actual_starts = []
    issues = []
    current = root
    for i, event in enumerate(events):
        if (not isinstance(event, dict) or set(event) != {"scope","processor","phase","before","after"}
                or any(not isinstance(event[k], str) for k in event)
                or event["phase"] not in ("start", "end", "orphan")):
            raise ValueError("invalid context event")
        identity = [event["scope"], event["processor"]]
        if event["before"] != current:
            issues.append({"at":i,"kind":"discontinuous_context"})
        if event["phase"] == "start":
            actual_starts.append(identity)
            stack.append((identity,event["before"],event["after"]))
        elif event["phase"] == "orphan":
            issues.append({"at":i,"kind":"end_without_start"})
        elif not stack or stack[-1][0] != identity:
            issues.append({"at":i,"kind":"non_lifo_end"})
            # Keep the other starts available for diagnostic accounting.
            match = next((j for j in range(len(stack)-1,-1,-1) if stack[j][0] == identity),None)
            if match is None:
                issues.append({"at":i,"kind":"end_without_start"})
            else:
                _, previous, _ = stack.pop(match)
                if event["after"] != previous:
                    issues.append({"at":i,"kind":"wrong_restoration"})
        else:
            _, previous, expected_current = stack.pop()
            if event["before"] != expected_current or event["after"] != previous:
                issues.append({"at":i,"kind":"wrong_restoration"})
        current = event["after"]
    if actual_starts != approved_starts:
        issues.append({"kind":"registration_start_mismatch"})
    if stack:
        issues.append({"kind":"unsettled_starts","count":len(stack)})
    if current != root:
        issues.append({"kind":"root_not_restored"})
    return {"matched":not issues,"events":len(events),"final_context":current,"issues":issues}
