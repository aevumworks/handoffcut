"""Verify an approved Git patch and independently pinned test-report identity.

Replays into a disposable Git object store/index, never runs the reported test
command, never modifies the source checkout or submits a change. A matching
receipt establishes artifact identity, not the truth of the report's claims.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

MAX_PATCH = 8 * 1024 * 1024
MAX_REPORT = 128 * 1024
HASH = re.compile(r"[0-9a-f]{64}\Z")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def bounded_read(path, limit):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("input byte budget exceeded")
    return raw


def object_id(value, width):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{%d}" % width, value) is not None


def git(args, *, cwd, env, input_bytes=None):
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=cwd, env=env,
                            input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=30, check=False)
    if result.returncode != 0:
        raise ValueError("Git replay step failed: " + args[0])
    return result.stdout


def replay_tree(repo, base_commit, patch):
    repo = Path(repo).resolve(strict=True)
    # Ignore inherited Git overrides (such as GIT_INDEX_FILE or GIT_DIR).
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    fmt = git(["rev-parse", "--show-object-format"], cwd=repo, env=env).decode().strip()
    width = {"sha1": 40, "sha256": 64}.get(fmt)
    if width is None or not object_id(base_commit, width):
        raise ValueError("invalid exact base commit")
    if git(["cat-file", "-t", base_commit], cwd=repo, env=env).strip() != b"commit":
        raise ValueError("base is not a commit")
    objects_path = git(["rev-parse", "--path-format=absolute", "--git-path", "objects"],
                       cwd=repo, env=env).decode("utf-8").rstrip("\r\n")
    objects = Path(objects_path).resolve(strict=True).as_posix()
    if "\n" in objects or "\r" in objects:
        raise ValueError("unsupported object directory")
    with tempfile.TemporaryDirectory(prefix="handoff-git-") as tmp:
        root = Path(tmp)
        git(["init", "--bare", "--object-format=" + fmt, "."], cwd=root, env=env)
        (root / "objects" / "info" / "alternates").write_bytes((objects + "\n").encode("utf-8"))
        env["GIT_INDEX_FILE"] = str(root / "receipt-index")
        git(["read-tree", base_commit], cwd=root, env=env)
        git(["apply", "--cached", "--binary", "--whitespace=nowarn", "-"], cwd=root,
            env=env, input_bytes=patch)
        tree = git(["write-tree"], cwd=root, env=env).decode().strip()
        if not object_id(tree, width):
            raise ValueError("invalid replay tree")
        return tree


def verify(repo, contract_bytes, pin, patch, report_bytes):
    if (len(contract_bytes) > MAX_REPORT or len(report_bytes) > MAX_REPORT or
            not 0 < len(patch) <= MAX_PATCH or not HASH.fullmatch(pin) or sha(contract_bytes) != pin):
        raise ValueError("contract approval or byte budget mismatch")
    contract = decode(contract_bytes)
    if not isinstance(contract, dict) or set(contract) != {"base_commit", "result_tree", "patch_sha256", "test_report_sha256"}:
        raise ValueError("invalid contract shape")
    if sha(patch) != contract["patch_sha256"] or sha(report_bytes) != contract["test_report_sha256"]:
        raise ValueError("artifact identity mismatch")
    report = decode(report_bytes)
    if (not isinstance(report, dict) or set(report) != {"candidate_tree", "exit_code", "command"} or
            type(report["exit_code"]) is not int or report["exit_code"] != 0 or
            not isinstance(report["command"], list) or not report["command"] or
            any(not isinstance(x, str) or not x for x in report["command"])):
        raise ValueError("invalid or unsuccessful test report")
    actual = replay_tree(repo, contract["base_commit"], patch)
    if actual != contract["result_tree"]:
        raise ValueError("patch result tree mismatch")
    if report["candidate_tree"] != actual:
        raise ValueError("test report describes another tree")
    return {"status": "identities_match", "base_commit": contract["base_commit"],
            "candidate_tree": actual, "contract_sha256": pin, "patch_sha256": sha(patch),
            "test_report_sha256": sha(report_bytes), "test_execution": "not_performed"}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository", type=Path)
    p.add_argument("contract", type=Path)
    p.add_argument("patch", type=Path)
    p.add_argument("report", type=Path)
    p.add_argument("--require-contract-sha256", required=True)
    a = p.parse_args(argv)
    try:
        output = verify(a.repository, bounded_read(a.contract, MAX_REPORT), a.require_contract_sha256,
                        bounded_read(a.patch, MAX_PATCH), bounded_read(a.report, MAX_REPORT))
    except (ValueError, OSError, UnicodeError, subprocess.SubprocessError, TypeError) as error:
        print(json.dumps({"status": "rejected", "reason": str(error)}))
        return 1
    print(json.dumps(output, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
