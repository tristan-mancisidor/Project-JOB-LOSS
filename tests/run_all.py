"""Run every test, each in its own process. Run: python3 tests/run_all.py"""

import glob
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def run(path):
    return path, subprocess.run([sys.executable, path], capture_output=True, text=True)


def main():
    paths = sorted(glob.glob(os.path.join(HERE, "test_*.py")))
    failed = 0
    with ThreadPoolExecutor(4) as pool:
        for path, result in pool.map(run, paths):
            ok = result.returncode == 0
            failed += not ok
            print("PASS" if ok else "FAIL", os.path.basename(path))
            if not ok:
                print(result.stdout + result.stderr)
    print(f"{len(paths) - failed} of {len(paths)} test files passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
