#!/usr/bin/env python3
"""DIAGNOSTIC ONLY. Freeze the optional address outline at its existing static phase for one A/B experiment."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

REL = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/SandiumBalancedTracer.java")
EXACT_BEFORE_SHA256 = "c955bba173ec28a4f5e31fbfa21b0921689d4fb519bfde7adc55b6ee3169e4f5"

EXACT_AFTER_SHA256 = "5957398cef56cde0a5e22ad625c7c0938274239978a9382a7027e6d99aee5842"


def digest(data):
    return sha256(data).hexdigest()


REPLACEMENTS = [["    private boolean canAnimate() {\n        return !mClosed && mEnabled && mHost.isAttachedToWindow() && mHost.isShown()\n","    private boolean canAnimate() {\n        // DIAGNOSTIC ONLY: use the existing fixed phase just for the address bar logo.\n        // Leave Lens and other logo instances, the emblem, touch handling and protection alone.\n        if (mHost.getId() == org.chromium.chrome.R.id.raws_address_shield) return false;\n        return !mClosed && mEnabled && mHost.isAttachedToWindow() && mHost.isShown()\n"]]


def transform(data):
    if digest(data) != EXACT_BEFORE_SHA256:
        raise ValueError("Unexpected reviewed SandiumBalancedTracer.java preimage")
    source = data.decode("utf-8")
    for old, new in REPLACEMENTS:
        if source.count(old) != 1 or new in source:
            raise ValueError("Expected unique unchanged tracer source anchors")
        source = source.replace(old, new, 1)
    result = source.encode("utf-8")
    for old, new in reversed(REPLACEMENTS):
        if source.count(new) != 1:
            raise ValueError("Unexpected injected tracer source placement")
        source = source.replace(new, old, 1)
    if source.encode("utf-8") != data:
        raise ValueError("Tracer edit did not reverse byte-for-byte")
    if digest(result) != EXACT_AFTER_SHA256:
        raise ValueError("Unexpected reviewed SandiumBalancedTracer.java postimage")
    return result


def stage(root, check=False):
    p = root / REL
    relative_prefixes = [p, *(q for q in p.parents if root in q.parents)]
    if any(q.is_symlink() for q in relative_prefixes) or not p.is_file():
        raise ValueError("Expected plain generated SandiumBalancedTracer.java")
    old = p.read_bytes()
    replacement = transform(old)
    if not check:
        p.write_bytes(replacement)
    print("SANDIUM_LOGO_DIAGNOSTIC address-outline-static-ab " + digest(old) + " -> " + digest(replacement), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stage(args.source_root, args.check)
