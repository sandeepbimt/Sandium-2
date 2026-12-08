#!/usr/bin/env python3
"""Opt-in signed internal QA profiling manifest, never part of the normal build."""
import argparse
from hashlib import sha256
from pathlib import Path

REL = Path("chrome/android/java/AndroidManifest.xml")
BASE = "dced23902b94bd3ba06b752c277403192a3548b218fa7c82763c4d912d653c34"
STOCK = (
    b"        {% if channel in ['canary', 'dev', 'default'] %}\n"
    b'        <profileable android:shell="true"/>\n'
    b"        {% endif %}\n"
)
QA = b'        <profileable android:shell="true"/>\n'


def transform(before):
    if sha256(before).hexdigest() != BASE:
        raise ValueError("Unexpected reviewed Android manifest preimage")
    if before.count(STOCK) != 1 or before.count(b"<profileable ") != 1:
        raise ValueError("Unexpected profileable declaration")
    return before.replace(STOCK, QA, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--internal-qa-only", action="store_true", required=True)
    args = parser.parse_args()
    path = args.source_root / REL
    if path.is_symlink() or not path.is_file():
        raise ValueError("Unexpected Android manifest input kind")
    after = transform(path.read_bytes())
    path.write_bytes(after)
    print("SANDIUM_QA_SHELL_PROFILEABLE_ONLY=1", sha256(after).hexdigest(), flush=True)


if __name__ == "__main__":
    main()
