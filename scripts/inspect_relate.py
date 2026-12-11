
"""KnowBefore — Diagnostic: inspect the installed relate package."""

import importlib.metadata
import importlib.util
from pathlib import Path
import subprocess
import sys

print(f"Python: {sys.version}")
print(f"Executable: {sys.executable}")

# 1. Find installed distributions with relate in their name.
print("\n--- Installed Distributions ---")

for dist in importlib.metadata.distributions():
    name = dist.metadata.get("Name", "")
    if "relate" in name.lower():
        print(f"Package: {name} {dist.version}")
        print(f"Summary: {dist.metadata.get('Summary', '(no summary)')}")

# 2. Find the module specification.
print("\n--- Module Specification ---")

for module_name in ("relate", "relatedb"):
    spec = importlib.util.find_spec(module_name)
    print(f"{module_name}: {spec.origin if spec else 'Not found'}")

# 3. Inspect relate.
print("\n--- Inspecting relate ---")

try:
    import relate

    print(f"File: {relate.__file__}")
    print(
        "Public attributes:",
        [name for name in dir(relate) if not name.startswith("_")],
    )

    module_path = Path(relate.__file__)

    if module_path.exists():
        print("\nPackage source preview:")
        print(module_path.read_text(encoding="utf-8", errors="ignore")[:1000])

        print("\nSibling files:")
        print([p.name for p in module_path.parent.iterdir()][:30])

except Exception as exc:
    print(f"Import failed: {type(exc).__name__}: {exc}")

# 4. Inspect relatedb.
print("\n--- Inspecting relatedb ---")

try:
    import relatedb

    print(f"File: {relatedb.__file__}")
    print(
        "Public attributes:",
        [name for name in dir(relatedb) if not name.startswith("_")],
    )

except ImportError as exc:
    print(f"relatedb unavailable: {exc}")

# 5. Inspect installed distributions.
print("\n--- pip show ---")

for package in ("relate", "relate-db", "relatedb", "relate-graph"):
    result = subprocess.run(
        [sys.executable, "-m", "pip", "show", package],
        capture_output=True,
        text=True,
    )

    print(f"\n{package}:")
    print(result.stdout.strip() or result.stderr.strip() or "Not installed")
