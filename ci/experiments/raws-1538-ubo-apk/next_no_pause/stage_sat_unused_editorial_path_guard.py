#!/usr/bin/env python3
"""Avoid a provably unused first-style editorial ancestry proof on #1957.

Pin the full caller and all recursively relevant predicate bodies. Preserve
all earlier explicit/legacy/live/atomic decisions; no cached result or state
mutation is added. Run after the scoped prepaint retry stage.
"""
import argparse
import hashlib
from pathlib import Path

REL = Path("third_party/blink/renderer/core/dom/document.cc")
PINS = {
    "unsigned Document::SandiumTypographyPixels(Element& element) {":
        "006660e41ca2245886d301e0c648cf8d29d62eb42af114081421506ce41dc546",
    "SandiumReadingPath SandiumReadPath(Element& element, const Element& body,":
        "e1259b08331660618e3ae45af8a42005e16013670b104beeca06408309634b13",
    "bool SandiumEditorialSafePath(Element& element, const Element& body,":
        "9509f13d526ebf87d85523a36ac56cb8473bdff1294b8cbd2b5cc51ba2bc4f27",
    "bool SandiumHasExplicitSizingConstraint(const Element& element,":
        "3f941d5ace1f52d3f7b3ae70c3d24fc5db486ed9cae57cd7877ad04067c84257",
    "bool SandiumAllowsFluidArticleOverflow(const Element& element,":
        "7196ea9afab58a78f53e736ea8361065d7ce9a28d57b46f697b4a9aaf704778a",
    "bool SandiumIsMain(const Element& element) {":
        "f6b0ba91056a04b01af7997b929621e77a6d7614f58f68b153e90a5cd270aac3",
    "bool SandiumIsNamedProseBody(const Element& element) {":
        "d9ddf4327671b2132a03d34ef761555d17f3a465bb314e86bd5f32ad13755d0b",
}
TARGET = next(iter(PINS))
POST = "15aadf7b5e5981adfa60c0e397461bfc65d6839822d0cab9fc78382812624bfd"
OLD = """    unsigned pixels = SandiumExplicitFirstStylePixels(element, *document_body);
    if (!pixels || element.HasTagName(html_names::kH1Tag)) {
      const auto path = SandiumReadPath(element, *document_body, true);
      const bool heading = element.HasTagName(html_names::kH1Tag);
"""
NEW = """    unsigned pixels = SandiumExplicitFirstStylePixels(element, *document_body);
    const bool heading = element.HasTagName(html_names::kH1Tag);
    // A non-H1 editorial fallback cannot size anything without both of its
    // selected owners. Avoid two ancestor proof walks for ordinary prose;
    // the explicit, legacy, live and atomic decisions above are unchanged.
    if (heading || (!pixels && sandium_editorial_title_ &&
                    sandium_editorial_owner_)) {
      const auto path = SandiumReadPath(element, *document_body, true);
"""


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def span(source, signature):
    if source.count(signature) != 1:
        raise ValueError("non-unique exact SAT function: " + signature)
    a = source.index(signature)
    b = source.index("\n}\n", a) + 3
    return a, b, source[a:b]


def transform(source):
    for signature, expected in PINS.items():
        _, _, text = span(source, signature)
        if digest(text) != expected:
            raise ValueError("unexpected #1957 SAT function input: " + signature)
    a, b, before = span(source, TARGET)
    if before.count(OLD) != 1 or NEW in before:
        raise ValueError("missing or duplicate exact unused editorial-path anchor")
    after = before.replace(OLD, NEW, 1)
    if digest(after) != POST:
        raise ValueError("unexpected reviewed SAT function output")
    return source[:a] + after + source[b:]


def stage(root, check=False):
    p = root / REL
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("missing reviewed regular SAT source")
    raw = p.read_bytes()
    source = raw.decode("utf-8")
    post = transform(source).encode("utf-8")
    print("SANDIUM_SAT_UNUSED_EDITORIAL_PATH_FUNCTION_PIN",
          PINS[TARGET], "->", POST, flush=True)
    print("SANDIUM_SAT_UNUSED_EDITORIAL_PATH_FILE_PIN",
          hashlib.sha256(raw).hexdigest(), "->",
          hashlib.sha256(post).hexdigest(), flush=True)
    if not check:
        if p.read_bytes() != raw:
            raise ValueError("source drift between validation and write")
        p.write_bytes(post)
        print("SANDIUM_SAT_UNUSED_EDITORIAL_PATH_GUARD_STAGED", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    stage(args.src, args.check)
