"""Check the project's exact direct pins without installing anything."""

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

pins = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
try:
    for line in pins:
        requirement = line.split("#", 1)[0].strip()
        if requirement:
            name, expected = requirement.split("==", 1)
            if version(name) != expected:
                sys.exit(1)
except (PackageNotFoundError, ValueError):
    sys.exit(1)
