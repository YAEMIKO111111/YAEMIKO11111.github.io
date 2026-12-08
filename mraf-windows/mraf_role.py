#!/usr/bin/env python3
"""Launch one MRAF role in a fresh Codex CLI session without global config changes.
This is an explicit standalone session, not proof of native role discovery.
"""
import argparse
import hashlib
import json
import os
import shutil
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
    profile = tomllib.loads(b.decode("utf-8"))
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


def resolve_executable(explicit=None, *, windows=False):
    if explicit:
        executable = Path(explicit)
        if (not executable.is_absolute() or not executable.is_file()
                or (windows and executable.suffix.lower() != ".exe")):
            raise ValueError("--codex-exe must be the absolute path to the installed executable (.exe on Windows)")
        return str(executable.resolve())
    if windows:
        # Do not select a local codex.exe from the working directory or run an npm .cmd shim.
        for entry in os.environ.get("PATH", "").split(os.pathsep):
            directory = Path(entry.strip('"'))
            if directory.is_absolute():
                exe = directory / "codex.exe"
                if exe.is_file():
                    return str(exe.resolve())
        raise ValueError("Native codex.exe not found on PATH; provide --codex-exe")
    executable = shutil.which("codex")
    if not executable:
        raise ValueError("Codex CLI not found on PATH")
    return str(Path(executable).resolve())


def build_command(executable, instructions, model, task, windows_sandbox=None):
    cmd = [executable]
    if windows_sandbox:
        cmd += ["-c", f"windows.sandbox={windows_sandbox}"]
    return cmd + ["-c", "developer_instructions=" + json.dumps(instructions, ensure_ascii=False),
                  "-a", "never", "exec", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
                  "--model", model, "--", task]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=SKILLS)
    p.add_argument("--task", help="task text; only supply inputs authorized for Codex")
    p.add_argument("--dry-run", action="store_true", help="check mapping without running a model")
    p.add_argument("--codex-exe", help="absolute path to the official Codex executable")
    p.add_argument("--windows-sandbox", choices=("mxc", "elevated"),
                   help="already provisioned native sandbox; required for live calls on Windows")
    a = p.parse_args()
    windows = os.name == "nt"
    if not a.dry_run and windows and not a.windows_sandbox:
        p.error("choose an already configured native Windows sandbox with --windows-sandbox")
    if a.windows_sandbox and not windows:
        p.error("--windows-sandbox only applies to native Windows")
    if not a.dry_run and not a.task:
        p.error("--task is required unless --dry-run is set")
    meta, instructions = describe(a.role)
    print(json.dumps(meta, ensure_ascii=False), flush=True)
    if a.dry_run:
        return 0
    try:
        executable = resolve_executable(a.codex_exe, windows=windows)
        cmd = build_command(executable, instructions, meta["model"], a.task, a.windows_sandbox)
        completed = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                                   encoding="utf-8", errors="replace", timeout=120, shell=False)
        if completed.stdout:
            print(completed.stdout.strip())
        if completed.returncode:
            print("BLOCKED: Codex reported an unsuccessful session. Native discovery not verified.", file=sys.stderr)
        return completed.returncode
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
