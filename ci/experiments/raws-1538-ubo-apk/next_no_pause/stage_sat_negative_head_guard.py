#!/usr/bin/env python3
"""Narrow SAT negative HEAD-evidence fast path for the exact #1957 atomic lane.

No cache, no policy/admission/style change, no new include. Pin the entire
function being modified and the four metadata decision functions relied on by
the implication proof. Other Chromium overlays may affect unrelated lines.
This stage must run after stage_sat_scoped_schema_prepaint_retry_r1.py.
"""
import argparse
import hashlib
from pathlib import Path

REL = Path("third_party/blink/renderer/core/dom/document.cc")
PINS = {
    "void Document::PrepareSandiumSchemaEntryTypography() {":
        "67a5014f344717c23957202bb4b06bfb15ef473cf9ebdc2bc2ad84b6ca596697",
    "bool Document::SandiumKeepDeclaredLiveProseAuthored() {":
        "fcac193736c77112e6c884c1423b55dde409fca94534b75768b777e5bae9834c",
    "SandiumLiveMeta SandiumLiveSchema(const Element& head, const String& heading,":
        "cb6aa88903f34fa3465894d951dd59f07a977aba62de1374d700550498bc6b32",
    "bool SandiumMatchesEditorialTitle(Element& element, Element& head,":
        "a40b49f8f515b8706d46cd1e0df1d010b1bf8d4ae757c4627b0fc14b79b78547",
    "String SandiumArticleSchemaHeadline(const Element& head,":
        "83b6b150595f8cac3877d3af74f9c0c92785a9223866c20a4b237924a10be390",
}
TARGET = next(iter(PINS))
POST = "66ae06a55c731c20c46d4e6b193e4083a412170c235bcffe4b9ed38cb0100e84"
ANCHOR = """  if (SandiumKeepDeclaredLiveProseAuthored())
    return;
  auto& root = *body();
"""
NORMAL_TAIL = "  auto& root = *body();\n"
GUARD = """  // This atomic HEAD-evidence publication can only qualify a live/schema
  // or semantic editorial owner. Without a qualifying direct HEAD signal
  // neither route can succeed, regardless of the body. Keep the immutable
  // live decision above, repeat this cheap guard at each call, and leave
  // all positive, legacy, inferred-main and pre-paint retry routes intact.
  // The largest existing HEAD budget is 256 elements (live schema);
  // editorial metadata and schema headline scan at most 192.
  bool possible_schema_entry = false;
  unsigned head_remaining = 256;
  for (auto* e = ElementTraversal::FirstChild(*head()); e && head_remaining--;
       e = ElementTraversal::NextSibling(*e)) {
    if (e->HasTagName(html_names::kScriptTag) &&
        e->FastGetAttribute(html_names::kTypeAttr) == "application/ld+json") {
      possible_schema_entry = true;
      break;
    }
    const auto* meta = DynamicTo<HTMLMetaElement>(e);
    if (!meta)
      continue;
    const auto& name = meta->FastGetAttribute(html_names::kPropertyAttr);
    const auto& value = meta->Content();
    if ((name == "og:type" && (value == "article" || value == "Article")) ||
        (name == "article:published_time" && !value.empty())) {
      possible_schema_entry = true;
      break;
    }
  }
  if (!possible_schema_entry)
    return;
"""


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def span(source, signature):
    if source.count(signature) != 1:
        raise ValueError("non-unique exact SAT function: " + signature)
    a = source.index(signature)
    # All reviewed function bodies use Chromium's column-zero closing brace.
    # The entire resulting block is pinned, so any alternate delimiter fails.
    b = source.index("\n}\n", a) + 3
    return a, b, source[a:b]


def transform(source):
    for signature, expected in PINS.items():
        _, _, text = span(source, signature)
        if digest(text) != expected:
            raise ValueError("unexpected #1957 SAT function input: " + signature)
    a, b, before = span(source, TARGET)
    if before.count(ANCHOR) != 1 or GUARD in before:
        raise ValueError("missing or duplicate exact negative metadata anchor")
    if ANCHOR.count(NORMAL_TAIL) != 1:
        raise ValueError("guard target drift")
    after = before.replace(ANCHOR,
        ANCHOR.replace(NORMAL_TAIL, GUARD + NORMAL_TAIL), 1)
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
    print("SANDIUM_SAT_NEGATIVE_HEAD_GUARD_FUNCTION_PIN",
          PINS[TARGET], "->", POST, flush=True)
    print("SANDIUM_SAT_NEGATIVE_HEAD_GUARD_FILE_PIN",
          hashlib.sha256(raw).hexdigest(), "->",
          hashlib.sha256(post).hexdigest(), flush=True)
    if not check:
        if p.read_bytes() != raw:
            raise ValueError("source drift between validation and write")
        p.write_bytes(post)
        print("SANDIUM_SAT_NEGATIVE_HEAD_GUARD_STAGED", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    stage(args.src, args.check)
