"""Offline Windows quickstart; never starts a model or installs software."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def execute(*args, capture=False):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", *args],
                          cwd=ROOT, check=True, capture_output=capture, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("self-test",))
    parser.parse_args()
    if sys.version_info < (3, 11):
        parser.exit(2, "Python 3.11+ required.\n")
    try:
        execute("-m", "unittest", "discover", "-s", "tests", "-v")
        with tempfile.TemporaryDirectory(prefix="mraf-") as temporary:
            directory = str(Path(temporary) / "研导演练 sample")
            generated = execute("mraf_trial.py", "run", directory, capture=True)
            digest = json.loads(generated.stdout)["manifest_sha256"]
            checked = execute("mraf_trial.py", "check", directory,
                              "--expected-manifest-sha256", digest, capture=True)
            if json.loads(checked.stdout)["external_pin_checked"] is not True:
                raise ValueError("generated handoff was not checked against its separate receipt")
        execute("mraf_role.py", "independent_reviewer", "--dry-run")
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError) as error:
        print(f"SELF-TEST FAILED: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        return 2
    print("SELF-TEST OK: offline workflow, three fixtures, pinned handoff and role mapping.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
