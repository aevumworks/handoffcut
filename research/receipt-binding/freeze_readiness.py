"""Mechanical pre-review of a study freeze draft; this cannot prove independence."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re

ROLES = ("author_1","author_2","operator","oracle","scorer")
REQUIRED = ("protocol","scorer","adapter_1","adapter_2","case_plan_1","case_plan_2",
            "development_exclusions","clock_scope_contract","isolation_record")
STRATA = {"clean":20,"retry":20,"routing_version":20,"suppression_queue":20}


def no_duplicates(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def _safe_file(root, name):
    if not isinstance(name, str) or "\\" in name:
        raise ValueError("bad path")
    item = PurePosixPath(name)
    if item.is_absolute() or not item.parts or ".." in item.parts or str(item) != name:
        raise ValueError("bad path")
    candidate = root.joinpath(*item.parts)
    if candidate.resolve() != candidate or not candidate.is_file():
        raise ValueError("not a regular in-root artifact")
    return candidate


def check(root, plan):
    root = Path(root).resolve()
    if not isinstance(plan, dict) or set(plan) != {"schema","phase","collected","roles","strata","artifacts"}:
        raise ValueError("malformed top-level study draft")
    if type(plan["schema"]) is not int or plan["schema"] != 1:
        raise ValueError("unsupported schema")
    if not isinstance(plan["roles"], dict) or set(plan["roles"]) != set(ROLES):
        raise ValueError("malformed role table")
    if not isinstance(plan["artifacts"], dict) or set(plan["artifacts"]) != set(REQUIRED):
        raise ValueError("malformed artifact table")
    blockers = []
    if plan["phase"] != "pre-freeze" or plan["collected"] is not False:
        blockers.append("COLLECTION_NOT_AT_PRE_FREEZE")
    roles = []
    for role in ROLES:
        name = plan["roles"][role]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}",name):
            blockers.append("ROLE_MISSING:" + role)
        else:
            roles.append(name)
    if len(set(roles)) != len(roles):
        blockers.append("ROLES_NOT_SEPARATE")

    strata = plan["strata"]
    if (not isinstance(strata,list) or len(strata)!=2 or
            any(not isinstance(row,dict) or row != STRATA
                or any(type(v) is not int for v in row.values()) for row in strata)):
        blockers.append("UNEXPECTED_ALLOCATION")

    locked = {}
    paths = set()
    for name in REQUIRED:
        record = plan["artifacts"][name]
        if record is None:
            blockers.append("ARTIFACT_MISSING:" + name)
            continue
        if (not isinstance(record,dict) or set(record)!={"path","sha256"}
                or not isinstance(record["sha256"],str)
                or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
            blockers.append("ARTIFACT_MALFORMED:" + name)
            continue
        try:
            path = _safe_file(root,record["path"])
            if path in paths:
                blockers.append("ARTIFACT_PATH_REUSED:" + name)
            paths.add(path)
            digest = sha256(path.read_bytes()).hexdigest()
        except (OSError, ValueError):
            blockers.append("ARTIFACT_UNREADABLE:" + name)
            continue
        if digest != record["sha256"]:
            blockers.append("ARTIFACT_CHANGED:" + name)
            continue
        locked[name] = digest
    for left,right in (("adapter_1","adapter_2"),("case_plan_1","case_plan_2")):
        if left in locked and right in locked and locked[left] == locked[right]:
            blockers.append("DUPLICATE_BYTES:" + left + "/" + right)
    # No built-in inference from local hashes to genuine human or runtime roles.
    metadata_ready = not blockers
    return {"status":"metadata_ready_for_independent_review" if metadata_ready else "blocked",
            "this_tool_runs_holdout":False, "independence_verified":False, "blockers":blockers,
            "locked_artifacts":locked}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest")
    p.add_argument("--root",default=".")
    ns = p.parse_args()
    try:
        plan = json.loads(Path(ns.manifest).read_text(encoding="utf-8"),object_pairs_hook=no_duplicates)
        result = check(ns.root,plan)
    except (OSError,ValueError) as e:
        p.exit(2,"invalid manifest: " + str(e) + "\n")
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result["status"] == "metadata_ready_for_independent_review" else 1


if __name__ == "__main__":
    raise SystemExit(main())

