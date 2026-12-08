#!/usr/bin/env python3
"""Local A/B: shorten only ordinary Frosted drawer time, not its path or easing."""
from hashlib import sha256
from pathlib import Path
import sys

DRAWER = Path("chrome/android/java/src/org/chromium/chrome/browser/SandiumFrostedTabsDrawer.java")
PRE = "a8d30e14bc88928a4bfe2ae5973607afd5162abc9df88c00304ccc97fd4dd1e7"
POST = "4baa58ae8526e38663ce52a17967168173ae6ddc479601425c2e9be6b4747711"


def transform(raw):
    if sha256(raw).hexdigest() != PRE:
        raise ValueError("Unexpected Frosted compact-settle preimage")
    before = b"private static final long DURATION_MS = 380;"
    after = b"private static final long DURATION_MS = 240;"
    if raw.count(before) != 1:
        raise ValueError("Unexpected Frosted compact-settle duration anchor")
    result = raw.replace(before, after, 1)
    if sha256(result).hexdigest() != POST:
        raise ValueError("Unexpected Frosted compact-settle postimage")
    return result


def stage(root):
    path = Path(root) / DRAWER
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid Frosted compact-settle drawer")
    path.write_bytes(transform(path.read_bytes()))


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
