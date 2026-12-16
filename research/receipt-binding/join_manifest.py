"""Development-only manifest-left join. Does not verify seals or provenance."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from score_accounting import OUTCOMES, account


KEY = {"receiver", "id"}


def indexed(records, field, allowed=None):
    mode = field if field is not None else "manifest"
    schema = KEY | ({field} if field is not None else set())
    if not isinstance(records, list):
        raise ValueError(f"{mode}: expected an array")
    result = {}
    for n, r in enumerate(records, 1):
        if not isinstance(r, dict) or set(r) != schema:
            raise ValueError(f"{mode} row {n}: missing or unexpected fields")
        if any(not isinstance(r[k], str) or not r[k].strip() for k in KEY):
            raise ValueError(f"{mode} row {n}: IDs must be nonblank strings")
        key = r["receiver"], r["id"]
        if key in result:
            raise ValueError(f"{mode} row {n}: duplicate receiver/id")
        if allowed is not None and key not in allowed:
            raise ValueError(f"{mode} row {n}: outside the manifest")
        if field == "certified" and type(r[field]) is not bool:
            raise ValueError(f"{mode} row {n}: certified must be boolean")
        if field in ("prediction", "truth") and r[field] not in OUTCOMES:
            raise ValueError(f"{mode} row {n}: invalid outcome")
        result[key] = r if field is None else r[field]
    return result


def assemble(manifest, predictions, truths, certifications):
    m = indexed(manifest, None)
    if not m:
        raise ValueError("manifest must not be empty")
    p = indexed(predictions, "prediction", m)
    t = indexed(truths, "truth", m)
    c = indexed(certifications, "certified", m)
    buckets = defaultdict(Counter)
    rows = []
    for receiver, ident in sorted(m):
        key = receiver, ident
        b = buckets[receiver]
        b["scheduled"] += 1
        for table, field in ((p, "prediction"), (t, "truth"), (c, "certification")):
            b["missing_" + field] += key not in table
        b["explicit_abstentions"] += p.get(key) == "unknown"
        b["explicit_unknown_truth"] += t.get(key) == "unknown"
        b["explicit_uncertified"] += c.get(key) is False
        rows.append(dict(id=ident, receiver=receiver, certified=c.get(key) is True,
                         truth=t.get(key, "unknown"), prediction=p.get(key, "unknown")))
    return {"coverage": {k: dict(v) for k, v in sorted(buckets.items())},
            "scores": account(rows)}


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("repeated JSON key")
            result[key] = value
        return result
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)


def make_seal(manifest_bytes, prediction_bytes):
    return {
        "format": "receipt-study-byte-commitment-v1",
        "manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "predictions_sha256": sha256(prediction_bytes).hexdigest(),
    }


def make_certification_seal(manifest_bytes, certification_bytes):
    return {
        "format": "receipt-study-certification-commitment-v1",
        "manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "certifications_sha256": sha256(certification_bytes).hexdigest(),
    }


def require_certification_match(seal, manifest_bytes, certification_bytes):
    if seal != make_certification_seal(manifest_bytes, certification_bytes):
        raise ValueError("sealed manifest or certifications do not match their bytes")


def require_match(seal, manifest_bytes, prediction_bytes):
    if seal != make_seal(manifest_bytes, prediction_bytes):
        raise ValueError("sealed manifest or predictions do not match their bytes")


def score_sealed(seal, manifest_bytes, prediction_bytes, truth_bytes, cert_bytes):
    require_match(seal, manifest_bytes, prediction_bytes)
    return assemble(*(strict_json(raw) for raw in
                      (manifest_bytes, prediction_bytes, truth_bytes, cert_bytes)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_subparsers(dest="mode", required=True)
    seal = action.add_parser("seal", help="make a byte commitment before truth is available")
    certify = action.add_parser("seal-certifications",
                                help="commit independent eligibility before unblinding")
    certify.add_argument("manifest", type=Path)
    certify.add_argument("certifications", type=Path)
    score = action.add_parser("score", help="check preserved commitments, then score")
    for sub in (seal, score):
        sub.add_argument("manifest", type=Path)
        sub.add_argument("predictions", type=Path)
    score.add_argument("truths", type=Path)
    score.add_argument("certifications", type=Path)
    score.add_argument("--seal", type=Path, required=True)
    score.add_argument("--certification-seal", type=Path,
                       help="require these eligibility bytes to match a saved commitment")
    args = parser.parse_args()
    try:
        manifest = args.manifest.read_bytes()
        if args.mode == "seal-certifications":
            cert_bytes = args.certifications.read_bytes()
            m = indexed(strict_json(manifest), None)
            if not m:
                raise ValueError("manifest must not be empty")
            indexed(strict_json(cert_bytes), "certified", m)
            result = make_certification_seal(manifest, cert_bytes)
        elif args.mode == "seal":
            predictions = args.predictions.read_bytes()
            m = indexed(strict_json(manifest), None)
            if not m:
                raise ValueError("manifest must not be empty")
            indexed(strict_json(predictions), "prediction", m)
            result = make_seal(manifest, predictions)
        else:
            predictions = args.predictions.read_bytes()
            seal = strict_json(args.seal.read_bytes())
            require_match(seal, manifest, predictions)
            cert_bytes = args.certifications.read_bytes()
            if args.certification_seal is not None:
                require_certification_match(strict_json(args.certification_seal.read_bytes()),
                                            manifest, cert_bytes)
            result = assemble(*(strict_json(raw) for raw in
                                (manifest, predictions, args.truths.read_bytes(), cert_bytes)))
            result["certification_bytes_match_saved_seal"] = args.certification_seal is not None
    except (ValueError, OSError) as e:
        parser.error(str(e))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
