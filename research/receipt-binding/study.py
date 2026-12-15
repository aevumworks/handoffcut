"""Offline, synthetic identifiability study. Python 3.10+, standard library only."""
from __future__ import annotations

import argparse
import collections
import itertools
import json
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
YES, NO, QUIET, UNKNOWN = "delivered", "unmet", "intentional_silence", "unknown"
CLOSED = {YES, QUIET}


class Entry(NamedTuple):
    run: str | None
    destination: str | None
    version: str | None
    stage: str | None
    receipt: str | None


class View(NamedTuple):
    status: str | None
    silence_allowed: bool | None
    suppression_recorded: bool | None
    certified_complete: bool | None
    records: tuple[Entry, ...]


class World(NamedTuple):
    # Effects and observed log copies are deliberately separate.
    status: str
    silence_allowed: bool
    suppression_recorded: bool
    events: tuple[Entry, ...]
    copy_first: bool

    def truth(self) -> str:
        """Endpoint multiset, never computed from a masked view."""
        inbox = collections.Counter(
            (e.destination, e.version) for e in self.events
            if e.run == "now" and e.stage == "settled"
        )
        if inbox == {("thread", "v2"): 1}:
            return YES
        if not inbox and self.silence_allowed and self.suppression_recorded:
            return QUIET
        return NO

    def observe(self) -> View:
        rows = self.events * 2 if self.copy_first else self.events
        return View(self.status, self.silence_allowed, self.suppression_recorded, True, rows)


def worlds():
    # Fixed row order by opaque event slot, never sorted on an ablated value.
    axes = [("now", "prior"), ("thread", "parent"), ("v2", "v1"), ("settled", "queued")]
    types = tuple(itertools.product(*axes))
    for status, allow, suppress in itertools.product(
        ("done", "waiting", "error"), (False, True), (False, True)
    ):
        yield World(status, allow, suppress, (), False)
        for a in types:
            first = Entry(*a, "a")
            yield World(status, allow, suppress, (first,), False)
            yield World(status, allow, suppress, (first,), True)
            for b in types:
                yield World(status, allow, suppress, (first, Entry(*b, "b")), False)


def erase(v: View, field: str) -> View:
    if field in Entry._fields:
        return v._replace(records=tuple(r._replace(**{field: None}) for r in v.records))
    if field not in View._fields or field == "records":
        raise ValueError(field)
    return v._replace(**{field: None})


def evidence(v: View) -> str:
    """Fixed conservative rules; no generator, truth label or fit data as input."""
    possible = [r for r in v.records if r.run in ("now", None)
                and r.stage in ("settled", None)]
    certain = [r for r in possible if r.run == "now" and r.stage == "settled"]
    identities = {r.receipt for r in certain if r.receipt is not None}
    wrong = any(r.destination not in ("thread", None) or r.version not in ("v2", None)
                for r in certain)
    if wrong or len(identities) >= 2:
        return NO  # A witnessed violation cannot be undone by a longer log.
    if v.certified_complete is not True:
        return UNKNOWN
    if not possible:
        if v.silence_allowed is False or v.suppression_recorded is False:
            return NO
        if v.silence_allowed and v.suppression_recorded:
            return QUIET
        return UNKNOWN
    if not certain or len(certain) != len(possible):
        return UNKNOWN
    if any(r.destination is None or r.version is None for r in certain):
        return UNKNOWN
    if len(certain) > 1 and any(r.receipt is None for r in certain):
        return UNKNOWN
    return YES


def predictions(v: View) -> dict[str, bool | None]:
    # These baselines answer the binary *closure* question, not human readership.
    outcome = evidence(v)
    return {
        "status_done": v.status == "done",
        "any_settled": any(r.stage == "settled" for r in v.records),
        "exists_exact": any(r[:4] == ("now", "thread", "v2", "settled") for r in v.records),
        "evidence": None if outcome == UNKNOWN else outcome in CLOSED,
    }


def as_dict(v: View):
    return {**v._asdict(), "records": [e._asdict() for e in v.records]}


def evaluate(samples):
    totals, groups = collections.Counter(), {}
    metrics = collections.defaultdict(collections.Counter)
    for w, view in samples:
        truth = w.truth()
        expected = truth in CLOSED
        totals[truth] += 1
        bucket = groups.setdefault(view, [0, 0, None, None])
        bucket[int(expected)] += 1
        if bucket[int(expected) + 2] is None:
            bucket[int(expected) + 2] = w
        for name, prediction in predictions(view).items():
            kind = ("abstain" if prediction is None else
                    "true_close" if prediction and expected else
                    "false_close" if prediction else
                    "false_reject" if expected else "true_reject")
            metrics[name][kind] += 1
        if evidence(view) not in (truth, UNKNOWN):
            raise AssertionError((w, view, truth, evidence(view)))
    ambiguous = [(v, b) for v, b in groups.items() if b[0] and b[1]]
    n = sum(totals.values())
    scores = {}
    for name, counts in metrics.items():
        scores[name] = {k: counts[k] for k in (
            "true_close", "false_close", "true_reject", "false_reject", "abstain")}
        scores[name]["decided"] = n - counts["abstain"]
    report = {
        "views": n, "truth": dict(totals), "signatures": len(groups),
        "ambiguous_signatures": len(ambiguous),
        "views_in_ambiguous_signatures": sum(b[0] + b[1] for _, b in ambiguous),
        "minimum_forced_errors": sum(min(b[0], b[1]) for _, b in ambiguous),
        "scores": scores,
    }
    if not ambiguous:
        return report, None
    # Prefer an explanatory witness with a genuinely delivered positive.
    best = min(ambiguous, key=lambda pair: (
        pair[1][3].truth() != YES, pair[1][3].status != "done",
        len(pair[1][2].events) + len(pair[1][3].events)))
    visible, bucket = best
    witness = {
        "seen_by_both": as_dict(visible),
        "worlds_before_projection": [
            {"oracle": w.truth(), "full_view": as_dict(w.observe())} for w in bucket[2:]
        ],
    }
    return report, witness


def sensitivity(base):
    """How much of the ID effect is a choice of estimand, not a data fact?"""
    by_goal = collections.defaultdict(dict)
    for w, v in base:
        receipt_free = erase(v, "receipt")
        effects = [e for e in w.events if e.run == "now" and e.stage == "settled"]
        right = [e for e in effects if (e.destination, e.version) == ("thread", "v2")]
        labels = {
            "at_least_one_match": bool(right),
            "matches_only_nonempty": bool(right) and len(right) == len(effects),
            "one_matching_effect_only": len(right) == len(effects) == 1,
            "contract_including_silence": w.truth() in CLOSED,
        }
        for goal, label in labels.items():
            counts = by_goal[goal].setdefault(receipt_free, [0, 0])
            counts[int(label)] += 1
    return {
        goal: {
            "positives": sum(y for _, y in signatures.values()),
            "ambiguous_signatures_without_receipt": sum(
                n > 0 and y > 0 for n, y in signatures.values()
            ),
        }
        for goal, signatures in by_goal.items()
    }


def study():
    base = [(w, w.observe()) for w in worlds()]
    # Each prefix pair retains everything vs hides the last row. Even the
    # unchanged view has no completeness guarantee. Empty logs appear twice.
    partial = [(w, v._replace(certified_complete=False, records=rows))
               for w, v in base for rows in (v.records, v.records[:-1])]
    arms = {
        "complete": base,
        "status_only": [(w, View(v.status, None, None, None, ())) for w, v in base],
        "uncertified": partial,
        "pooled": base + partial,
        "pooled_without_certificate": [
            (w, erase(v, "certified_complete")) for w, v in base + partial
        ],
    }
    for name in ("status", "silence_allowed", "suppression_recorded", *Entry._fields):
        arms["without_" + name] = [(w, erase(v, name)) for w, v in base]
    reports, witnesses = {}, {}
    for name, samples in arms.items():
        result, witness = evaluate(samples)
        if name not in ("complete", "uncertified", "pooled"):
            result["scores"] = {"evidence": result["scores"]["evidence"]}
        reports[name] = result
        if witness is not None:
            witnesses[name] = witness
    return reports, witnesses, sensitivity(base)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="refresh local reference files")
    mode.add_argument("--check", action="store_true", help="verify reference files byte for byte")
    args = parser.parse_args()
    reports, witnesses, goals = study()
    for name, data in (("results.json", reports), ("witnesses.json", witnesses),
                       ("sensitivity.json", goals)):
        text = json.dumps(data, sort_keys=True, indent=2) + "\n"
        if args.write:
            (HERE / name).write_bytes(text.encode())
        if args.check and text.encode() != (HERE / name).read_bytes():
            raise SystemExit("Reference mismatch: " + name)
    print("Arm                               views  ambig. views  forced errors   decided")
    for name, r in reports.items():
        print(f"{name:32} {r['views']:6} {r['views_in_ambiguous_signatures']:13} "
              f"{r['minimum_forced_errors']:14} {r['scores']['evidence']['decided']:9}")
    for arm in ("complete", "uncertified"):
        print(arm, ":", json.dumps(reports[arm]["scores"], sort_keys=True))


if __name__ == "__main__":
    main()
