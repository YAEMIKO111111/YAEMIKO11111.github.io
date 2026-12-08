#!/usr/bin/env python3
"""Launch one MRAF role in a fresh Codex CLI session without global config changes.
This is an explicit standalone session, not proof of native role discovery.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parent
SKILLS = {
    "problem_analyst": ("frame-problem",),
    "literature_researcher": ("verify-sources",),
    "data_researcher": ("validate-data",),
    "mathematical_modeler": ("select-model",),
    "experiment_runner": ("reproduce", "sensitivity"),
    "scientific_writer": ("write-disclosure",),
    "independent_reviewer": ("review-evidence",),
}


def describe(role):
    path = ROOT / ".codex" / "agents" / f"{role}.toml"
    b = path.read_bytes()
    profile = tomllib.loads(b.decode())
    if profile["name"] != role or not profile.get("developer_instructions","").strip():
        raise ValueError("role file does not match requested identity")
    skills = [ROOT / ".agents" / "skills" / key / "SKILL.md" for key in SKILLS[role]]
    loaded = [p.read_text(encoding="utf-8") for p in skills]
    meta = {
        "role": role, "runtime": "standalone_codex_cli", "sandbox": "read-only",
        "model": profile["model"], "role_sha256": hashlib.sha256(b).hexdigest(),
        "skills": {key: hashlib.sha256(doc.encode()).hexdigest() for key, doc in zip(SKILLS[role],loaded)},
        "human_approval": "not_recorded",
    }
    instructions = profile["developer_instructions"] + (
        "\nThis session is read-only. Do not write project files, request escalation, approve "
        "results, use external tools, spawn other agents, or read material unrelated to the assigned task."
        "\nUse the authorized synthetic fixture only. If the task needs permissions beyond this, report it as blocked."
    )
    return meta, instructions + "\n\n".join(["\n\nMRAF project skills:", *loaded])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=SKILLS)
    p.add_argument("--task", help="task text; only supply inputs authorized for Codex")
    p.add_argument("--dry-run", action="store_true", help="check mapping without running a model")
    a = p.parse_args()
    if not a.dry_run and not a.task:
        p.error("--task is required unless --dry-run is set")
    meta, instructions = describe(a.role)
    print(json.dumps(meta, ensure_ascii=False), flush=True)
    if a.dry_run:
        return 0
    cmd = ["codex", "-c", "developer_instructions=" + json.dumps(instructions, ensure_ascii=False),
           "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
           "--model", meta["model"], "--", a.task]
    try:
        completed = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                                   text=True, timeout=120)
        if completed.stdout:
            print(completed.stdout.strip())
        if completed.returncode:
            print("BLOCKED: Codex reported an unsuccessful session. Native discovery not verified.", file=sys.stderr)
        return completed.returncode
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
