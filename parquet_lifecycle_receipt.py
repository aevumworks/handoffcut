"""Check that identical local test cases succeed across intended lifecycle modes."""
ROSTER={
 "ordinary_pair":("test_case_1","test_case_2"),
 "pytester_pair":("test_case_1","test_case_2"),
 "pytester_isolated_1":("test_case_1",),
 "pytester_isolated_2":("test_case_2",),
 "pytester_prewarmed_pair":("test_case_1","test_case_2"),
}

def review(report):
    if type(report) is not dict or set(report)!={"pandas","pyarrow","pytest","rows"}:
        raise ValueError("explicit native version and mode report")
    if any(type(report[x]) is not str or not report[x] for x in ("pandas","pyarrow","pytest")):
        raise ValueError("native version identity")
    rows=report["rows"]
    if type(rows) is not list or len(rows)!=len(ROSTER):
        raise ValueError("complete mode roster")
    modes={}
    for mode, row in zip(ROSTER, rows):
        if type(row) is not dict or set(row)!={"mode","exit","cases"} or row["mode"]!=mode:
            raise ValueError("explicit ordered mode")
        cases=row["cases"]
        if type(cases) is not list or len(cases)!=len(ROSTER[mode]):
            raise ValueError("complete testcase roster")
        statuses=[]
        for name,c in zip(ROSTER[mode],cases):
            if (type(c) is not dict or set(c)!={"test","status"} or c["test"]!=name
                    or c["status"] not in ("passed","duplicate_extension","other_failure","skipped")):
                raise ValueError("explicit testcase outcome")
            statuses.append(c["status"])
        if type(row["exit"]) is not int or not 0<=row["exit"]<=5:
            raise ValueError("pytest exit code")
        modes[mode]=dict(passed=row["exit"]==0 and all(x=="passed" for x in statuses),
                         statuses=statuses,exit=row["exit"])
    isolated=modes["pytester_isolated_1"]["passed"] and modes["pytester_isolated_2"]["passed"]
    pair=modes["pytester_pair"]["passed"]
    return dict(all_modes_passed=all(v["passed"] for v in modes.values()),
                same_process_pair_differs_from_isolated=isolated and not pair,modes=modes)
