"""Replay real local fast-forward pushes and compare receiver evidence views."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

REF = "refs/heads/result"
CLI = Path(__file__).resolve().parents[2] / "cli.mjs"
ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_ALLOW_PROTOCOL": "file",
    "GIT_AUTHOR_NAME": "Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    "GIT_AUTHOR_DATE": "2001-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2001-01-01T00:00:00Z",
    "LC_ALL": "C",
}


def git(repo, *args, data=None):
    result = subprocess.run(["git", "-C", str(repo), *args], input=data, env=ENV,
                            text=True, capture_output=True, check=True)
    return result.stdout.strip()


def init(repo):
    repo.mkdir()
    git(repo, "init", "--bare", "--template=", "--initial-branch=result",
        "--object-format=sha1", "--ref-format=files")
    git(repo, "config", "core.logAllRefUpdates", "false")


def expect(value, wanted, label):
    if value != wanted:
        raise RuntimeError(f"{label}: expected {wanted!r}, received {value!r}")


def source(repo):
    init(repo)
    empty = git(repo, "mktree", data="")
    start = git(repo, "commit-tree", empty, data="baseline before fixture writes\n")
    blob = git(repo, "hash-object", "-w", "--stdin", data="identical release artifact v2\n")
    tree = git(repo, "mktree", data=f"100644 blob {blob}\tartifact.txt\n")
    a = git(repo, "commit-tree", tree, "-p", start, data="intermediate commit A\n")
    b = git(repo, "commit-tree", tree, "-p", a, data="final commit B\n")
    for name, oid in (("S", start), ("A", a), ("B", b)):
        git(repo, "update-ref", f"refs/heads/{name}", oid)
    return start, a, b, blob


def push(sender, receiver, name):
    # Absolute local path; no force flags and GIT_ALLOW_PROTOCOL forbids network.
    git(sender, "push", "--quiet", str(receiver), f"refs/heads/{name}:{REF}")


def tuple_log(path, reflog=False):
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        first, second, payload = line.split(maxsplit=2)
        entries.append((first, second, REF if reflog else payload))
    return entries


def run(base, name, steps, retain, pinned):
    start, a, b, blob = pinned
    repo = base / name
    init(repo)
    git(repo, "config", "receive.denyNonFastForwards", "true")
    git(repo, "config", "core.hooksPath", str(repo / "hooks"))
    push(base / "sender", repo, "S")
    initial = git(repo, "rev-parse", REF)
    expect(initial, start, "bound initial ref")
    reflog = repo / "logs" / REF
    expect(reflog.exists(), False, "baseline pre-dates history recording")
    if retain:
        git(repo, "config", "core.logAllRefUpdates", "true")

    witness = repo / "push-witness.log"
    hook = repo / "hooks" / "post-receive"
    hook.parent.mkdir(exist_ok=True)
    # Git emits old OID, new OID and ref only for successful ref changes.
    hook.write_text("#!/bin/sh\ncat >> push-witness.log\n", encoding="utf-8")
    hook.chmod(0o755)
    for step in steps:
        push(base / "sender", repo, step)

    transitions = tuple_log(witness)
    wanted = [(start, a, REF), (a, b, REF)] if steps == ("A", "B") else [(start, b, REF)]
    expect(transitions, wanted, "receiver post-receive transitions")
    history = tuple_log(reflog, reflog=True)
    expect(history, wanted if retain else [], "native target reflog")
    expect(reflog.exists(), retain, "history file availability")

    push(base / "sender", repo, "B")
    after_repeat = tuple_log(witness)
    expect(after_repeat, transitions, "already-at-tip push does not produce a transition")
    expect(tuple_log(reflog, reflog=True), history, "same-tip push does not append history")

    final = git(repo, "rev-parse", REF)
    final_blob = git(repo, "rev-parse", REF + ":artifact.txt")
    parents = git(repo, "rev-list", "--parents", REF).splitlines()
    expect((final, final_blob), (b, blob), "shared final ref and contents")
    expect(git(repo, "rev-parse", a + ":artifact.txt"), blob, "same artifact at reachable A")
    expect(parents, [f"{b} {a}", f"{a} {start}", start], "strong common ancestry")
    objects = sorted(git(repo, "cat-file", "--batch-all-objects",
                         "--batch-check=%(objectname) %(objecttype)").splitlines())
    return {
        "snapshot": (initial, final, final_blob),
        "parents": parents,
        "objects": objects,
        "truth": transitions,
        "history": history,
        "same_tip_added": len(after_repeat) - len(transitions),
    }


def bounded_chain(history, start, final):
    """Fixture-scoped check; not an attestation of a hosted audit log."""
    cursor = start
    if not history:
        return False
    for old, new, ref in history:
        if ref != REF or old != cursor or new == old:
            return False
        cursor = new
    return cursor == final


def verdict(ids, complete):
    payload = {"complete": complete, "effects": [
        {"authority": "fixture-fast-forward-ref", "effectId": oid, "matches": True}
        for oid in ids
    ]}
    result = subprocess.run(["node", str(CLI), "receipt-summary", "-"],
                            input=json.dumps(payload), text=True, capture_output=True, check=True)
    output = json.loads(result.stdout)
    return {key: output[key] for key in ("exactlyOnce", "atLeastOnce")}


def main():
    with tempfile.TemporaryDirectory(prefix="handoffcut-fast-forward-") as folder:
        base = Path(folder)
        pinned = source(base / "sender")
        start, a, b, _ = pinned
        scenarios = {
            "one": run(base, "one", ("B",), True, pinned),
            "two": run(base, "two", ("A", "B"), True, pinned),
            "two_without_history": run(base, "two_without_history", ("A", "B"), False, pinned),
        }
        for key in ("snapshot", "parents", "objects"):
            expect(len({tuple(run[key]) for run in scenarios.values()}), 1, f"equal {key}")
        summary = {}
        for name, run_data in scenarios.items():
            history = run_data["history"]
            coverage = bounded_chain(history, start, b)
            summary[name] = {
                "receiver_transitions": len(run_data["truth"]),
                "repeated_tip_push_additional_transitions": run_data["same_tip_added"],
                "native_reflog_records": len(history),
                "fixture_reflog_chain_covers_bound_range": coverage,
                "reflog_verdict": verdict([new for _, new, _ in history], coverage),
                "latest_observed_twice_verdict": verdict([b, b], False),
            }

        # Project a retained suffix of a genuine two-transition reflog.
        # No deletion/pruning is needed; the two recorded rows remain intact.
        suffix = scenarios["two"]["history"][1:]
        expect(suffix, [(a, b, REF)], "retained real suffix")
        coverage = bounded_chain(suffix, start, b)
        expect(coverage, False, "suffix begins at A rather than bound S")
        suffix_result = {
            "native_row_count_in_projection": len(suffix),
            "old_oid_matches_bound_start": suffix[0][0] == start,
            "new_oid_matches_bound_end": suffix[-1][1] == b,
            "truthful_verdict": verdict([b], coverage),
            "counterexample_if_caller_falsely_asserts_complete": verdict([b], True),
        }
        unknown = {"exactlyOnce": "unknown", "atLeastOnce": "yes"}
        yes = {"exactlyOnce": "yes", "atLeastOnce": "yes"}
        expect([item["latest_observed_twice_verdict"] for item in summary.values()],
               [unknown] * len(summary), "duplicated latest-only verdicts")
        expect([item["reflog_verdict"] for item in summary.values()],
               [yes, {"exactlyOnce": "no", "atLeastOnce": "yes"},
                {"exactlyOnce": "unknown", "atLeastOnce": "unknown"}], "reflog verdicts")
        expect(suffix_result["truthful_verdict"], unknown, "honest suffix verdict")
        expect(suffix_result["counterexample_if_caller_falsely_asserts_complete"], yes,
               "false-completeness control")
        print(json.dumps({
            "same_bound_start_final_ref_and_artifact_blob": True,
            "same_reachable_graph_includes_A": True,
            "same_object_inventory": True,
            "scenarios": summary,
            "retained_suffix_of_two": suffix_result,
            "scope": "Real local fast-forward-only pushes; count target ref changes.",
        }, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
