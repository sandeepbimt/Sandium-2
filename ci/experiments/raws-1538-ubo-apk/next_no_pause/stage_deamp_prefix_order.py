#!/usr/bin/env python3
"""Preserve the already-read De-AMP prefix when callbacks overlap."""
import argparse
import hashlib
import tempfile
from pathlib import Path

TARGET = Path("chrome/browser/sandium_deamp/body_sniffer_url_loader.cc")
PRE = "c117c5d108b733f91de00a3dfc93afda5b368f0ebffdb8b3f9e2bac11cf547a3"
POST = "cba1ddfef21556f63add4f8cd65e9f3ceaa0977a3c6ce97b11aa9795f9d9ea70"
OLD = b"""  if (state_ == State::kSending) {
    // The pipe becoming readable when kSending means all buffered body has
    // already been sent.
    ForwardBodyToClient();
    return;
  }
"""
NEW = b"""  if (state_ == State::kSending) {
    // A pending source notification can arrive after the sniff timeout, while
    // a partial output write is still waiting on the producer. Leave the
    // source unarmed: OnBodyWritable drains the prefix before forwarding.
    if (bytes_remaining_in_buffer_ == 0)
      ForwardBodyToClient();
    return;
  }
"""

def digest(value):
    return hashlib.sha256(value).hexdigest()

def stage(root, check=False):
    path = root / TARGET
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Unexpected checkout target")
    original = path.read_bytes()
    if digest(original) != PRE or original.count(OLD) != 1:
        raise ValueError("Unexpected De-AMP stream preimage")
    updated = original.replace(OLD, NEW, 1)
    if digest(updated) != POST or updated.count(NEW) != 1 or updated.replace(NEW, OLD, 1) != original:
        raise ValueError("Unexpected De-AMP stream postimage")
    if not check:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".sandium-prefix-", delete=False) as out:
            name = Path(out.name)
            out.write(updated)
        try:
            if path.read_bytes() != original:
                raise ValueError("Checkout changed during staging")
            name.replace(path)
        finally:
            name.unlink(missing_ok=True)
    print(f"SANDIUM_DEAMP_PREFIX_ORDER_STAGED pre={PRE} post={POST} check={check}")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    stage(a.root, a.check)
