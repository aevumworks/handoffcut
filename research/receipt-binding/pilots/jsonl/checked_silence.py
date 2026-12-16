"""Join externally qualified receiver history with the separate decision log."""
from decision_audit import decide
from qualify_export import AUTHORITIES, qualify_view, read_export
from receiver import OP


def assess(root, export_path, decision_path, *, obligation, cutoff, source,
           authorized_reasons, complete_decisions, scope=AUTHORITIES):
    if obligation != OP:
        return {"status":"invalid_evidence"}
    try:
        view = read_export(export_path)
        proof = qualify_view(root, view, cutoff=cutoff, scope=scope)
    except (TypeError,ValueError,KeyError):
        return {"status":"invalid_evidence"}
    except OSError:
        return {"status":"error"}
    return decide(decision_path, obligation=obligation, cutoff=cutoff, source=source,
                  authorized_reasons=frozenset(authorized_reasons),
                  effects_lower_bound=proof["checked_distinct"],
                  effects_complete=proof["covers_full_history"],
                  log_complete=complete_decisions)

