#!/usr/bin/env python3
"""Portable dry run for known fixtures; does not run programs from received bundles."""
import argparse
import hashlib
import json
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import mraf_cli as core

ROOT = Path(__file__).resolve().parent
CASES = tuple(core.CASES)
EXPECTED = {
    *(f"inputs/{c}.csv" for c in CASES),
    *(f"candidates/{c}.json" for c in CASES),
    *(f"reviews/{c}.json" for c in CASES),
    "cli_snapshot.py",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def call(script, *args):
    proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(script), *map(str, args)],
                          capture_output=True, encoding="utf-8", timeout=20)
    if proc.returncode:
        raise ValueError(proc.stderr.strip() or f"stage exited {proc.returncode}")
    return proc.stdout


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


def is_link(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def checked_file(base, rel):
    p = base
    for part in rel.split("/"):
        p /= part
        core.ensure(not is_link(p), f"links or reparse points not permitted: {rel}")
    core.ensure(p.is_file() and p.resolve().is_relative_to(base), f"missing or external file: {rel}")
    return p


def bundle_paths(base):
    pending = [base]
    paths = set()
    while pending:
        for p in pending.pop().iterdir():
            rel = p.relative_to(base).as_posix()
            core.ensure(not is_link(p), f"links or reparse points not permitted: {rel}")
            if p.is_dir():
                core.ensure(rel in {"inputs", "candidates", "reviews"}, f"unexpected directory: {rel}")
                pending.append(p)
            else:
                paths.add(rel)
    return paths


def check_bundle(folder, expected_manifest_sha=None):
    core.ensure(not is_link(folder), "handoff directory cannot be a link or reparse point")
    base = folder.resolve(strict=True)
    index = checked_file(base, "handoff.json")
    data = index.read_bytes()
    expected = {"schema", "status", "cases", "files"}
    manifest = json.loads(data, object_pairs_hook=core.no_duplicate_keys)
    core.ensure(isinstance(manifest, dict) and set(manifest) == expected and manifest["schema"] == 1
                and manifest["status"] == "training_candidate" and manifest["cases"] == list(CASES),
                "unknown handoff structure or status")
    digests = manifest["files"]
    core.ensure(isinstance(digests, dict) and set(digests) == EXPECTED, "unrecognized or incomplete manifest")
    current_manifest = hashlib.sha256(data).hexdigest()
    if expected_manifest_sha is not None:
        core.ensure(current_manifest == expected_manifest_sha, "handoff digest does not match independent receipt")
    core.ensure(bundle_paths(base) == EXPECTED | {"handoff.json"}, "unexpected or missing handoff files")
    for rel, expected_digest in digests.items():
        core.ensure(sha(checked_file(base, rel)) == expected_digest, f"handoff file changed: {rel}")
    core.ensure(hashlib.sha256(index.read_bytes()).hexdigest() == current_manifest,
                "handoff manifest changed during verification")
    return {"status": "byte_integrity_ok", "manifest_sha256": current_manifest,
            "external_pin_checked": expected_manifest_sha is not None, "human_approval": "not_recorded"}


def trial(out):
    out.mkdir()
    try:
        for name in ("inputs","candidates","reviews"):
            (out / name).mkdir()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "research/raw"
            raw.mkdir(parents=True)
            script = root / "mraf_cli.py"
            shutil.copyfile(ROOT / "mraf_cli.py", script)
            shutil.copyfile(script, out / "cli_snapshot.py")
            for c in CASES:
                shutil.copyfile(core.raw_path(c), raw / f"{c}.csv")
                shutil.copyfile(raw / f"{c}.csv", out / f"inputs/{c}.csv")
                candidate = out / f"candidates/{c}.json"
                call(script, "run", c, "--out", candidate)
                result = json.loads(call(script, "review", c, "--candidate", candidate, "--expected-sha256", sha(candidate)))
                write_json(out / f"reviews/{c}.json", result)
        write_json(out / "handoff.json", {"schema":1, "status":"training_candidate", "cases":list(CASES),
                                          "files":{rel:sha(out / rel) for rel in sorted(EXPECTED)}})
        return check_bundle(out)
    except Exception:
        # A partial run is deliberately retained; no output is silently deleted.
        (out / "INCOMPLETE").touch(exist_ok=False)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("run").add_argument("directory", type=Path)
    c = sub.add_parser("check")
    c.add_argument("directory", type=Path)
    c.add_argument("--expected-manifest-sha256")
    a = p.parse_args()
    try:
        info = trial(a.directory) if a.command == "run" else check_bundle(a.directory, a.expected_manifest_sha256)
        print(json.dumps(info, ensure_ascii=False, sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired) as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
