#!/usr/bin/env python
"""Run the explicit Relate integration checks in isolated pytest directories."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Verify Relate transactions and cross-process persistence using "
            "isolated temporary stores. No application data is deleted."
        )
    )
    parser.parse_args()

    root = Path(__file__).resolve().parents[1]

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(root / "backend/tests/test_relate_adapter.py"),
            str(root / "backend/tests/test_relate_persistence.py"),
            "-m",
            "integration",
            "-v",
        ],
        cwd=root,
        check=False,
    )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())