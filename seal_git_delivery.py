"""Seal a verified Git patch/report pair and close its local task atomically.

The gate consumes exactly three independently approved artifact snapshots.
It runs neither the reported test command nor an upstream submission.
"""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from git_patch_receipt import verify as verify_git
from sealed_task_delivery import MAX_MANIFEST, capture, commit_capture, manifest, verify_payloads

ARTIFACTS = {"contract.json", "change.patch", "report.json"}


def seal_captured(repo, database, manifest_bytes, manifest_pin, captured, contract_pin):
    data = manifest(manifest_bytes, manifest_pin)
    # Copy the dict once; the approved byte values are immutable.
    payloads = dict(captured)
    if set(payloads) != ARTIFACTS:
        raise ValueError("Git delivery needs exactly contract.json, change.patch and report.json")
    verify_payloads(data, payloads)
    evidence = verify_git(repo, payloads["contract.json"], contract_pin,
                          payloads["change.patch"], payloads["report.json"])
    result = commit_capture(database, manifest_bytes, manifest_pin, payloads)
    return {**result, "candidate_tree": evidence["candidate_tree"],
            "git_contract_sha256": evidence["contract_sha256"],
            "test_execution": "not_performed", "upstream_submission": "not_performed"}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository", type=Path)
    p.add_argument("database", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("stage", type=Path)
    p.add_argument("--require-manifest-sha256", required=True)
    p.add_argument("--require-contract-sha256", required=True)
    a = p.parse_args(argv)
    try:
        with a.manifest.open("rb") as stream:
            raw = stream.read(MAX_MANIFEST + 1)
        result = seal_captured(a.repository, a.database, raw, a.require_manifest_sha256,
                               capture(a.stage, raw, a.require_manifest_sha256),
                               a.require_contract_sha256)
    except (ValueError, OSError, sqlite3.Error, UnicodeError, subprocess.SubprocessError, TypeError, RecursionError):
        print(json.dumps({"status": "unavailable"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 1 if result["status"] == "stale" else 0


if __name__ == "__main__":
    sys.exit(main())
