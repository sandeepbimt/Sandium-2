"""Keep a redacted transcript of RawS shell and Python build steps."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from ci_remote import run_logged

PHASES = {
    "setup", "skip-if-done", "select", "restore-baseline", "verify-completed-seed",
    "compile", "save-completed", "seed-preflight",
}


def main():
    phase, *command = sys.argv[1:]
    if phase not in PHASES or not command:
        raise SystemExit("Invalid RawS CI transcript phase")
    folder = ROOT / ".ubo-ci-logs"
    folder.mkdir(exist_ok=True)
    log = folder / ("checkpoint.log" if phase == "save-completed" else "build.log")
    # Reuse the compile runner's streaming credential redaction.
    result = run_logged(command, log, phase=f'ci-{phase}', append=True)
    return result.returncode if result.returncode >= 0 else 128 - result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
