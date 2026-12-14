"""Checks that the tests actually catch bugs.

Copies the project, breaks the code on purpose in several ways (one at a time),
and runs the tests. Every break must make the tests FAIL. If a break goes
unnoticed, that test suite has a hole. Exit code 1 means a mutation survived.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANAGER = "pairing/manager.py"

MUTATIONS = [
    ("never saves the paired watch",
     "self.store.add_device(device.id, device.name)", "pass"),
    ("allows far too many wrong codes",
     "for _ in range(max_attempts):", "for _ in range(max_attempts + 5):"),
    ("does not reset the watch's pairing mode on failure",
     "self.bt.cancel(device_id)", "pass"),
    ("scan timeout is far too long",
     "if self.clock.now() >= deadline:", "if self.clock.now() >= deadline + 1000:"),
    ("skips the permission check",
     "if not self.bt.has_permission():", "if False:"),
    ("recovery forgets to clear the interrupted-pairing marker",
     "        self.bt.cancel_all()\n        self.store.end_pairing()\n        return True",
     "        self.bt.cancel_all()\n        return True"),
    ("leaves pairing marker behind after a failure",
     "            self.store.end_pairing()\n            return PairingResult(False",
     "            return PairingResult(False"),
]


def run_tests(workdir: Path) -> bool:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:randomly"],
        cwd=workdir, capture_output=True, text=True, timeout=120)
    return proc.returncode == 0


def main() -> int:
    survivors = []
    for name, old, new in MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "p"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", ".pytest_cache"))
            target = work / MANAGER
            source = target.read_text()
            if old not in source:
                print(f"SKIPPED (pattern not found): {name}")
                survivors.append(name)
                continue
            target.write_text(source.replace(old, new, 1))
            caught = not run_tests(work)
        print(f"{'caught  ' if caught else 'SURVIVED'}  {name}")
        if not caught:
            survivors.append(name)
    print(f"\n{len(MUTATIONS) - len(survivors)}/{len(MUTATIONS)} deliberate bugs caught")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
