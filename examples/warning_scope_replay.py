"""Compare setup-failure behavior in fresh child processes."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CHILD = r"""
import json, sys, warnings
from warning_scope import configured_warnings
mode, record, case = sys.argv[1:]
kwargs={"action": "always"}
kwargs.update({"action": {"action": "bogus"},
               "line_type": {"lineno": "not-line"},
               "lineno": {"lineno": -1}}[case])
factory = warnings.catch_warnings if mode == "native" else configured_warnings
with warnings.catch_warnings(record=True) as outer:
    warnings.simplefilter("always")
    before = warnings.filters
    error = None
    entered = False
    try:
        with factory(record=(record=="true"), **kwargs):
            entered = True
    except Exception as exc:
        error = type(exc).__name__
    restored = warnings.filters is before
    warnings.warn("outer sentinel")
    print(json.dumps({"mode":mode,"record":record=="true","case":case,
                      "exception":error,"entered":entered,"filter_restored":restored,
                      "outer_messages":[str(x.message) for x in outer]}))
"""
def main():
    rows = []
    context_mode = getattr(sys.flags, "context_aware_warnings", None)
    flags = [] if context_mode is None else ["-X", f"context_aware_warnings={int(context_mode)}"]
    for record in ("false", "true"):
        for case in ("action", "line_type", "lineno"):
            for mode in ("native", "staged"):
                reply = subprocess.run([sys.executable, *flags, "-S", "-B", "-c", CHILD,
                                        mode, record, case], cwd=ROOT, capture_output=True,
                                       text=True, check=True, timeout=10)
                rows.append(json.loads(reply.stdout))
    for row in rows:
        if row["mode"] == "staged":
            if (row["entered"] or not row["exception"] or not row["filter_restored"]
                    or row["outer_messages"] != ["outer sentinel"]):
                raise RuntimeError(f"staged scope failed: {row}")
    print(json.dumps({"python": sys.version.split()[0],
                      "context_aware_warnings": context_mode, "rows": rows}, indent=2))

if __name__ == "__main__":
    main()
