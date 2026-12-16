"""A checked decision for the versioned JSONL development fixture."""
from qualify_export import AUTHORITIES, qualify_view, read_export


def assess(root, path, *, cutoff, scope=AUTHORITIES, history="full", replay=False):
    try:
        view = read_export(path)
        proof = qualify_view(root, view, cutoff=cutoff, scope=scope, history=history, replay=replay)
    except (ValueError, TypeError, KeyError):
        return {"status":"invalid_evidence"}
    except OSError:
        return {"status":"error"}
    effects = {tuple(row["effect_id"]): row for row in view["records"]}
    # The only matching delivery is an effect at iris with immutable v2.
    # A legacy iris record lacks its version; that is unknown, not a wrong version.
    seen = [("no" if owner != "iris"
             else "unknown" if "version" not in row
             else "yes" if row["version"] == "v2" else "no")
            for (owner, _), row in effects.items()]
    complete = proof["covers_full_history"]
    exact = ("no" if len(seen) > 1 or "no" in seen or (not seen and complete)
             else "yes" if complete and seen == ["yes"] else "unknown")
    weak = ("yes" if "yes" in seen
            else "no" if complete and "unknown" not in seen else "unknown")
    return {"status":"ok", "exactly_once":exact, "at_least_once":weak}
