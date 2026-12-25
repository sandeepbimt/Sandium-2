#!/usr/bin/env python3
"""Held C75 SAT fix: never adopt a new semantic atomic scope after rendered
paint when the exact editorial owner has already received style/layout.
Existing scope, prepaint, unstyled replacement, live routes, all author
safety/constraints, sizes, and old fallback policies unchanged. Source-only
until native compile and controlled exact owned Android fixture A/B.
Run after all C75 SAT overlays incl. SAT negative HEAD & unused editorial guard.
"""
from pathlib import Path
import argparse
import hashlib

REL = Path("third_party/blink/renderer/core/dom/document.cc")
HEADER = REL.with_suffix(".h")
TARGET = "void Document::PrepareSandiumSchemaEntryTypography() {"
PINS = {
    TARGET: "66ae06a55c731c20c46d4e6b193e4083a412170c235bcffe4b9ed38cb0100e84",
    "bool Document::SandiumScopedBeforeFirstPaint() const {": "3d333853708c340e70f3c4bfde36df9c351bcf06137d30d89dd202fef714a083",
    "void Document::MarkFirstPaint() {": "1aed9a28b74d5d0409682239b41ae6eeff5252b12acf84cafd0786895c817c98",
    "bool SandiumPreflightEntry(": "cb8ddb3f3f4c34299808a18d349738e27ea0e68de534133707d924c8bb8e1c06",
    "unsigned Document::SandiumTypographyPixels(Element& element) {": "15aadf7b5e5981adfa60c0e397461bfc65d6839822d0cab9fc78382812624bfd",
    "bool Document::SandiumKeepDeclaredLiveProseAuthored() {": "fcac193736c77112e6c884c1423b55dde409fca94534b75768b777e5bae9834c",
    "unsigned Document::SandiumLegacyTypographyPixels(Element& element) {": "b793cb287f2823b2534538ebd8a67304babadf32f47d13edc0d88abd843b948e",
}
ANCHOR = """    if (!e.HasTagName(html_names::kPTag))
      continue;
    // Cover owners skipped by per-owner limits or unsafe members, not just
"""
GUARD = """    // A late semantic scope claim must not revoke an earlier reading lane
    // from already rendered prose. The fixed editorial owner cannot publish
    // through SandiumPreflightEntry once it has style or a layout object.
    // Keep prior scope decisions in that case, rather than installing a scope
    // which would block legacy/explicit fallback on the next style recalc.
    // A virgin replacement owner, existing scope, and the entire prepaint
    // path retain their original behavior. The live lane is independent.
    if (editorial_owner &&
        sandium_trial_editorial_scope_.Get() != editorial_owner &&
        (editorial_owner->GetComputedStyle() ||
         editorial_owner->GetLayoutObject()) &&
        !SandiumScopedBeforeFirstPaint()) {
      break;  // The selected editorial owner is fixed for the rest of this scan.
    }
"""
NEW = ANCHOR.replace("    // Cover", GUARD + "    // Cover", 1)
POST = "85df3312d0ee697980d47a9e6af5e12cdf2fecf53e2209c63add8bfbcfe46c99"
HEAD_GUARDS = (
    "  WeakMember<Element> sandium_trial_editorial_scope_;",
    "  bool SandiumScopedBeforeFirstPaint() const;",
)

def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def span(source, sig):
    if source.count(sig) != 1:
        raise ValueError("nonunique C75 SAT function: " + sig)
    a = source.index(sig)
    b = source.index("\n}\n", a) + 3
    return a, b, source[a:b]

def transform(source):
    for sig, pin in PINS.items():
        if digest(span(source, sig)[2]) != pin:
            raise ValueError("exact C75 SAT function drift: " + sig)
    a, b, body = span(source, TARGET)
    if body.count(ANCHOR) != 1 or GUARD in body:
        raise ValueError("exact editorial scope guard anchor missing")
    new = body.replace(ANCHOR, NEW, 1)
    if digest(new) != POST or new.replace(GUARD, "", 1) != body:
        raise ValueError("reviewed output pin/inverse mismatch")
    return source[:a] + new + source[b:]

def stage(root, check=False):
    root = root.resolve(strict=True)
    path, header = root / REL, root / HEADER
    for x in (path, header):
        if not x.is_file() or x.is_symlink() or not x.resolve().is_relative_to(root):
            raise ValueError("missing exact SAT source path")
    raw, hh = path.read_bytes(), header.read_bytes()
    for guard in HEAD_GUARDS:
        if hh.decode("utf-8").count(guard) != 1:
            raise ValueError("C75 SAT declaration drift: " + guard)
    new = transform(raw.decode("utf-8")).encode("utf-8")
    print("SANDIUM_SAT_LATE_EDITORIAL_SCOPE_FUNCTION_PIN", PINS[TARGET], "->", POST, flush=True)
    print("SANDIUM_SAT_LATE_EDITORIAL_SCOPE_FILE_PIN",
          hashlib.sha256(raw).hexdigest(), "->", hashlib.sha256(new).hexdigest(), flush=True)
    if not check:
        if path.read_bytes() != raw or header.read_bytes() != hh:
            raise ValueError("SAT source changed after validation")
        path.write_bytes(new)
        print("SANDIUM_SAT_LATE_EDITORIAL_SCOPE_STAGED", flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("src", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    stage(args.src, args.check)
