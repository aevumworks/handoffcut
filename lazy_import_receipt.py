"""Review local async SDK import observations without confusing lookups with disk loads."""
STAGES = ("success-cold", "success-warm", "error-cold", "error-warm")
OUTCOMES = {"voices": "ListVoicesResponse", "decisions": "CreateDecisionResponse", "interactions": "Interaction"}
EXPECTED = (OUTCOMES["voices"],)*2 + ("BadRequestError",)*2


def review(rows, resource="voices"):
    if type(resource) is not str or resource not in OUTCOMES:
        raise ValueError("supported resource required")
    outcomes = (OUTCOMES[resource],)*2 + EXPECTED[2:]
    if type(rows) is not list or len(rows) != len(STAGES):
        raise ValueError("complete ordered stage roster required")
    reports = []
    for stage, outcome, row in zip(STAGES, outcomes, rows):
        if type(row) is not dict or set(row) != {"stage", "outcome", "requests", "lookups"}:
            raise ValueError("explicit stage evidence")
        if row["stage"] != stage or row["outcome"] != outcome or row["requests"] != ["/v1/"+resource]:
            raise ValueError("mock request or outcome mismatch")
        if type(row["lookups"]) is not list or len(row["lookups"]) > 10000:
            raise ValueError("bounded lookup evidence")
        running = cold = 0
        modules = set()
        for event in row["lookups"]:
            if (type(event) is not list or len(event) != 3 or type(event[0]) is not str
                    or not event[0].startswith("google.genai._gaos.")
                    or any(type(x) is not bool for x in event[1:])):
                raise ValueError("import observation shape")
            name, absent, on_loop = event
            running += on_loop
            cold += absent and on_loop
            if absent and on_loop:
                modules.add(name)
        reports.append(dict(stage=stage,on_loop_lookups=running,
                            on_loop_cache_misses=cold,cache_miss_modules=sorted(modules)))
    return reports
