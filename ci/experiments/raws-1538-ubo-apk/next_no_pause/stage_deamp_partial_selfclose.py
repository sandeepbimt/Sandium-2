#!/usr/bin/env python3
"""C81 AMP response parser: a transport-fragmented '/>' is not malformed.

A fully parsed AMP document's self-closing head tag may be split between its
slash and greater-than bytes. The old scanner returns done/no canonical at
that split even though it returns the canonical on the very next bytes.
Keep the existing bounded sniff in progress for that unfinished token only.
No new accepted complete HTML, URL, or publisher cases; no deadline changes.
"""
from pathlib import Path
import argparse
import hashlib
import tempfile

TARGET = Path("chrome/browser/sandium_deamp/amp_head.h")
PRE = "d2774a0ac98e71e85688c316c94a36c5388306549cc1223f3c14ea859c8b4b67"
POST = "14c3d78474969488ded9274e5b2375618a2e747350e2e36b78fb6b4515c23ef1"
OLD = b'''      if (input[i] == '>') { ++i; break; }
      if (input.substr(i).starts_with("/>")) { i += 2; break; }
'''
NEW = b'''      if (input[i] == '>') { ++i; break; }
      // The next body chunk can supply the '>' of a self-closing tag.
      // A lone trailing slash is not proof of malformed HTML yet.
      if (input[i] == '/' && i + 1 == input.size()) return out;
      if (input.substr(i).starts_with("/>")) { i += 2; break; }
'''
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def rewrite(raw):
    if sha(raw) != PRE or raw.count(OLD) != 1:
        raise ValueError("Unexpected C81 AMP prefix scanner source")
    result = raw.replace(OLD, NEW, 1)
    if sha(result) != POST or undo_unchecked(result) != raw:
        raise ValueError("Reviewed AMP partial-close pin/inverse mismatch")
    return result
def undo_unchecked(raw):
    if raw.count(NEW) != 1:
        raise ValueError("Exact AMP partial-close inverse missing")
    return raw.replace(NEW, OLD, 1)
def undo(raw):
    if sha(raw) != POST:
        raise ValueError("Unexpected final AMP partial-close source")
    prior = undo_unchecked(raw)
    if sha(prior) != PRE or rewrite(prior) != raw:
        raise ValueError("Exact C81 AMP prefix scanner not reconstructed")
    return prior
def stage(root, check=False, verify=False):
    root = root.resolve(strict=True)
    p = root / TARGET
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root):
        raise ValueError("Expected exact source path")
    raw = p.read_bytes()
    if verify:
        undo(raw)
        print("SANDIUM_DEAMP_PARTIAL_SELFCLOSE_FINAL_VERIFIED", PRE, POST, flush=True)
        return
    out = rewrite(raw)
    if not check:
        with tempfile.NamedTemporaryFile(dir=p.parent, prefix=".sandium-amp-partial-", delete=False) as f:
            dst = Path(f.name); f.write(out)
        try:
            if p.read_bytes() != raw:
                raise ValueError("Source changed during review")
            dst.replace(p)
        finally:
            dst.unlink(missing_ok=True)
        undo(p.read_bytes())
    print("SANDIUM_DEAMP_PARTIAL_SELFCLOSE_SOURCE_PIN", PRE, POST, "check", check, flush=True)
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.root, args.check, args.verify)
