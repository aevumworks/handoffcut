"""Compare synthetic SDK exceptions with a bounded diagnostic envelope across a process pool."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
import json
import multiprocessing as mp
import sys

SDK_VERSION = "3.76.1"


def make_error(kind):
    import httpx2
    import openai

    # No client, key, real request or network operation.
    request = httpx2.Request("POST", "https://example.invalid/fixture")
    if kind == "timeout":
        return openai.APITimeoutError(request)
    if kind == "rate_limit":
        status, cls = 429, openai.RateLimitError
    elif kind == "authentication":
        status, cls = 401, openai.AuthenticationError
    else:
        return ValueError("synthetic control")
    response = httpx2.Response(status, request=request)
    return cls("synthetic fixture", response=response, body={"code": "fixture"})


def worker(kind, mode):
    import openai
    error = make_error(kind)
    if mode == "raw":
        raise error
    try:
        raise error
    except (openai.APIError, ValueError) as exc:
        # Finite local diagnostic projection, not exception reconstruction.
        # No body, message, header, request/response, traceback or other fields.
        return {"outcome": "worker_error", "kind": type(exc).__name__,
                "http_status": getattr(exc, "status_code", None)}


def ping():
    return "alive"


def observe(kind, mode):
    with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as pool:
        future = pool.submit(worker, kind, mode)
        try:
            result = future.result(timeout=20)
        except Exception as exc:
            result = {"outcome": "parent_exception", "kind": type(exc).__name__}
        try:
            alive = pool.submit(ping).result(timeout=10) == "alive"
        except Exception:
            alive = False
        return {"case": kind, "mode": mode, "parent": result, "pool_usable": alive}


def replay():
    if version("openai") != SDK_VERSION:
        raise ValueError("expected the pinned SDK version")
    cases = ("timeout", "authentication", "rate_limit", "value_error")
    rows = [observe(kind, mode) for kind in cases for mode in ("raw", "envelope")]
    expected = {"timeout": ("APITimeoutError", None),
                "authentication": ("AuthenticationError", 401),
                "rate_limit": ("RateLimitError", 429), "value_error": ("ValueError", None)}
    for row in rows:
        kind, mode = row["case"], row["mode"]
        if mode == "raw":
            expected_parent = {"outcome": "parent_exception",
                               "kind": "ValueError" if kind == "value_error" else "BrokenProcessPool"}
            expected_pool = kind == "value_error"
        else:
            name, status = expected[kind]
            expected_parent = {"outcome": "worker_error", "kind": name, "http_status": status}
            expected_pool = True
        if row["parent"] != expected_parent or row["pool_usable"] != expected_pool:
            raise AssertionError("observed behavior differs from pinned fixture")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case", choices=("timeout", "authentication", "rate_limit", "value_error"))
    p.add_argument("--mode", choices=("raw", "envelope"))
    a = p.parse_args()
    if (a.case is None) != (a.mode is None):
        p.error("--case and --mode must be supplied together")
    if version("openai") != SDK_VERSION:
        p.error("expected openai==" + SDK_VERSION)
    result = replay() if a.case is None else observe(a.case, a.mode)
    print(json.dumps({"sdk": SDK_VERSION, "python": sys.version.split()[0], "observations": result}, indent=2))
