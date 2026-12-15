"""Six synthetic receipts. No live API, platform trace, or cryptographic attestation."""
from hashlib import sha256
from collections import defaultdict

RUN, OP, SINK = "r-1", "op-8", "thread-9"
DIGEST = sha256(b"approved artifact").hexdigest()


def row(source, effect="e-1", run=RUN, **fields):
    # A trusted adapter provides a namespaced, durable effect identity, not a model claim.
    return dict(source=source, provider="mock", run=run, op=OP, effect=effect, **fields)


full = row("receipt", recipient=SINK, sha256=DIGEST)
delivery = row("delivery", recipient=SINK)
artifact = row("artifact", sha256=DIGEST)
cases = {
    "complete": [full],
    "split_joinable": [delivery, artifact],
    "split_cross_run": [delivery, dict(artifact, run="r-2")],
    "duplicate_actual": [full, dict(full, effect="e-2")],
    "duplicate_readback": [full, full.copy()],
    "wrong_recipient": [dict(full, recipient="parent-room")],
}
oracle = {
    "complete": True, "split_joinable": True, "split_cross_run": False,
    "duplicate_actual": False, "duplicate_readback": True, "wrong_recipient": False,
}


def scope(rec):
    return (rec["provider"], rec["run"], rec["op"]) == ("mock", RUN, OP)


def evidence_key(rec):
    return rec["provider"], rec["run"], rec["op"], rec["effect"]


def field_bags(rows):
    return any(r.get("recipient") == SINK for r in rows) and any(r.get("sha256") == DIGEST for r in rows)


def exact_row(rows):
    return len({evidence_key(r) for r in rows if scope(r)
                and r.get("recipient") == SINK and r.get("sha256") == DIGEST}) == 1


def joined(rows):
    grouped = defaultdict(lambda: {"recipient": set(), "sha256": set()})
    for r in rows:
        if not scope(r):
            continue
        fields = grouped[evidence_key(r)]
        # Partial records assert only the facts authoritative for their respective source.
        for field, trusted in (("recipient", {"delivery", "receipt"}), ("sha256", {"artifact", "receipt"})):
            if r["source"] in trusted and field in r:
                fields[field].add(r[field])
    return len(grouped) == 1 and next(iter(grouped.values())) == {"recipient": {SINK}, "sha256": {DIGEST}}


def main():
    def without_join_keys(rows):
        return [{k: v for k, v in r.items() if k not in {"provider", "run", "op", "effect"}} for r in rows]

    assert without_join_keys(cases["split_joinable"]) == without_join_keys(cases["split_cross_run"])
    assert oracle["split_joinable"] != oracle["split_cross_run"]
    verifiers = (field_bags, exact_row, joined)
    scores = [0] * len(verifiers)
    print("case                 expected    field_bags    exact_row    joined")
    for name, rows in cases.items():
        expected = oracle[name]
        verdicts = [v(rows) for v in verifiers]
        print(f"{name:<20} {str(expected):>8} {str(verdicts[0]):>13} {str(verdicts[1]):>12} {str(verdicts[2]):>9}")
        for i, actual in enumerate(verdicts):
            scores[i] += actual == expected
        assert verdicts[-1] == expected
    assert scores == [4, 5, 6], scores
    print("correct out of 6:", dict(zip((v.__name__ for v in verifiers), scores)))


if __name__ == "__main__":
    main()
