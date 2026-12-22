#!/usr/bin/env python3
"""One exact legacy article identity handoff after detached framework hydration.

The original pre-style classifier remains authoritative. Only a previously
selected, nonsemantic/no-main legacy H1 with exact OG + Twitter article metadata
and unchanged URL can retry it once. Do not change the accepted font family,
article sizes, authored-sizing veto, or the semantic/main/split rebind lanes.
A whole legacy prose group is transferred only if its old members all received
the legacy role and the replacement selection has identical ordered text.
Otherwise transfer the headline alone (the prose keeps its existing authored/
atomic treatment). Never make a previously styled target a new SAT admission.
"""
from pathlib import Path
import hashlib
import sys

D = Path("third_party/blink/renderer/core/dom/document.cc")
H = D.with_suffix(".h")

HELPERS = r"""namespace {

// A previously proven, nonsemantic legacy article may live in a wrapper
// without <article> or <main>. Use exact, independently corroborated metadata
// solely to carry this already selected identity through detached hydration.
String SandiumLegacyHydrationIdentity(Element& title, Element& root,
                                      const Element& body, Element& head) {
  if (!title.HasTagName(html_names::kH1Tag) ||
      !(root.HasTagName(html_names::kDivTag) ||
        root.HasTagName(html_names::kSectionTag)) || SandiumIsMain(root))
    return String();
  const auto path = SandiumReadPath(title, body);
  if (path.blocked || path.article || path.in_main || path.in_auxiliary_prose)
    return String();
  unsigned budget = 64;
  const String exact = SandiumReadingText(title, budget).SimplifyWhiteSpace();
  if (exact.length() < 16 || exact.length() > 512)
    return String();
  bool article = false, og = false, twitter = false;
  unsigned remaining = 192;
  for (auto* e = ElementTraversal::FirstChild(head); e;
       e = ElementTraversal::NextSibling(*e)) {
    if (!remaining--)
      return String();
    const auto* meta = DynamicTo<HTMLMetaElement>(e);
    if (!meta)
      continue;
    const auto& property = meta->FastGetAttribute(html_names::kPropertyAttr);
    const auto& value = meta->Content();
    if (property == "og:type") {
      if (value != "article" && value != "Article")
        return String();
      article = true;
    }
    const bool is_og = property == "og:title";
    const bool is_twitter = property == "twitter:title" ||
        meta->FastGetAttribute(html_names::kNameAttr) == "twitter:title";
    if (is_og || is_twitter) {
      if (value.length() > 512 ||
          value.GetString().SimplifyWhiteSpace() != exact)
        return String();
      og |= is_og;
      twitter |= is_twitter;
    }
  }
  return article && og && twitter ? exact : String();
}

// Preserve a complete original reading group only when it can be compared
// exactly within a strict budget. No hashes or text fragments stand in for
// equality. The snapshot is not used to discover additional prose.
Vector<String> SandiumLegacyHydrationProse(
    const HeapVector<Member<Element>>& elements) {
  Vector<String> result;
  if (elements.size() > 32u)
    return result;
  unsigned remaining = 16384;
  for (const Element* e : elements) {
    if (!e || !e->HasTagName(html_names::kPTag))
      return Vector<String>();
    unsigned budget = 64;
    String text = SandiumReadingText(*e, budget, false, true).SimplifyWhiteSpace();
    if (text.empty() || text.length() > 512 || text.length() > remaining)
      return Vector<String>();
    remaining -= text.length();
    result.push_back(text);
  }
  return result;
}

}  // namespace

void Document::MaybeRebindSandiumLegacyTypographyBeforeFirstStyle() {
  if (!sandium_typography_decided_ || sandium_legacy_hydration_rebound_ ||
      sandium_legacy_hydration_title_.empty() ||
      sandium_legacy_hydration_url_ != Url().GetString() ||
      !GetSettings() || !GetSettings()->SandiumAutoTypography() ||
      !IsActive() || InForcedColorsMode() || Printing() ||
      !body() || !head())
    return;
  const Element* old_title = sandium_typography_title_.Get();
  const Element* old_root = sandium_typography_root_.Get();
  if ((old_title && old_title->isConnected()) ||
      (old_root && old_root->isConnected()))
    return;
  // The original selection was already visible, but the title and its full
  // reading owner are gone. Re-run the existing classifier once before any
  // styles of the replacement. A failed or incomplete attempt stays authored.
  sandium_legacy_hydration_rebound_ = true;
  sandium_typography_attempts_ = 0;
  sandium_typography_decided_ = false;
  MaybeSetSandiumTypographyBeforeFirstStyle();
  sandium_typography_decided_ = true;
}

"""

SELECT = """  if (!title || title_tied || !selected || !selected_root)
    return;"""
SELECT_REBIND = SELECT + r"""
  bool legacy_rebind_prose = false;
  if (sandium_legacy_hydration_rebound_) {
    // No change in semantic lane, document URL, exact headline or owner kind.
    // The scan still requires the same independently selected reading group.
    if (sandium_legacy_hydration_url_ != Url().GetString() ||
        sandium_legacy_hydration_section_ !=
            selected_root->HasTagName(html_names::kSectionTag) ||
        SandiumLegacyHydrationIdentity(*title, *selected_root, *body_element,
                                       *head_element) !=
            sandium_legacy_hydration_title_)
      return;
    // Re-publish original per-paragraph roles only if the whole selected
    // body originally used the legacy route and every replacement paragraph
    // is text-equivalent and in the same elected order. An authored or
    // atomic/mixed body must not be promoted by this headline repair.
    if (!sandium_legacy_hydration_prose_.empty() &&
        sandium_legacy_hydration_applied_prose_ ==
            sandium_legacy_hydration_prose_.size() &&
        selected->size() == sandium_legacy_hydration_prose_.size()) {
      const auto replacement = SandiumLegacyHydrationProse(*selected);
      legacy_rebind_prose =
          replacement.size() == sandium_legacy_hydration_prose_.size();
      for (wtf_size_t i = 0; i < replacement.size() && legacy_rebind_prose; ++i)
        legacy_rebind_prose = replacement[i] == sandium_legacy_hydration_prose_[i];
    }
  }"""

ASSIGN = """  sandium_typography_title_ = title;
  sandium_typography_title_parent_ = title->parentElement();"""
ASSIGN_NEW = r"""  if (!sandium_legacy_hydration_rebound_) {
    const String identity = SandiumLegacyHydrationIdentity(
        *title, *selected_root, *body_element, *head_element);
    const String url = Url().GetString();
    if (!identity.empty() && !url.empty() && url.length() <= 2048) {
      sandium_legacy_hydration_title_ = identity;
      sandium_legacy_hydration_url_ = url;
      sandium_legacy_hydration_section_ =
          selected_root->HasTagName(html_names::kSectionTag);
      sandium_legacy_hydration_prose_ = SandiumLegacyHydrationProse(*selected);
      if (!sandium_legacy_hydration_prose_.empty()) {
        for (Element* e : *selected)
          sandium_legacy_hydration_candidate_prose_.insert(e);
      }
    }
  } else {
    // These maps held detached elements; no old pointer is reused.
    sandium_typography_prose_parents_.clear();
    sandium_typography_late_budget_ = 0;
    sandium_typography_live_probes_ = 0;
  }
""" + ASSIGN

PROSE = """  for (Element* e : *selected)
    sandium_typography_prose_parents_.insert(e, e->parentElement());"""
PROSE_NEW = """  if (!sandium_legacy_hydration_rebound_ || legacy_rebind_prose) {
    for (Element* e : *selected)
      sandium_typography_prose_parents_.insert(e, e->parentElement());
  }"""

RETURN = """  if (legacy && !element.HasTagName(html_names::kH1Tag))
    return legacy;"""
RETURN_NEW = r"""  if (legacy && !element.HasTagName(html_names::kH1Tag)) {
    // Count original legacy body members only after all earlier authored,
    // atomic and mixed-text branches have declined to handle this element.
    // The existing matched-author veto erases a rejected entry below.
    if (legacy == 15 && !sandium_legacy_hydration_rebound_ &&
        !sandium_legacy_hydration_title_.empty() &&
        !sandium_legacy_hydration_prose_.empty() &&
        sandium_legacy_hydration_candidate_prose_.Contains(&element) &&
        !sandium_legacy_hydration_seen_prose_.Contains(&element)) {
      sandium_legacy_hydration_seen_prose_.insert(&element);
      ++sandium_legacy_hydration_applied_prose_;
    }
    return legacy;
  }"""

REJECT = """void Document::RejectSandiumTypographyConstrained(Element& element) {
  sandium_mixed_prose_paragraphs_.erase(&element);"""
REJECT_NEW = REJECT + r"""
  // A constrained original title never supplies a rebind credential. Do not
  // count a paragraph whose user-origin declaration is removed by this veto.
  if (!sandium_legacy_hydration_rebound_) {
    if (sandium_typography_title_.Get() == &element)
      sandium_legacy_hydration_title_ = String();
    if (sandium_legacy_hydration_seen_prose_.Contains(&element)) {
      sandium_legacy_hydration_seen_prose_.erase(&element);
      --sandium_legacy_hydration_applied_prose_;
    }
  }"""

HEADER = """  void MaybeSetSandiumTypographyBeforeFirstStyle();"""
HEADER_NEW = """  void MaybeRebindSandiumLegacyTypographyBeforeFirstStyle();
  String sandium_legacy_hydration_title_;
  String sandium_legacy_hydration_url_;
  bool sandium_legacy_hydration_section_ = false;
  bool sandium_legacy_hydration_rebound_ = false;
  Vector<String> sandium_legacy_hydration_prose_;
  unsigned sandium_legacy_hydration_applied_prose_ = 0;
  HeapHashSet<WeakMember<Element>> sandium_legacy_hydration_candidate_prose_;
  HeapHashSet<WeakMember<Element>> sandium_legacy_hydration_seen_prose_;
""" + HEADER

def once(s, old, new):
    if s.count(old) != 1 or new in s:
        raise ValueError("Unexpected legacy hydration input: " + old[:100])
    return s.replace(old, new, 1)

def transform(cc, hh):
    # #1908 semantic and main rebind remains authoritative and unmodified.
    for guard in (
        "verified_main_owner == sandium_editorial_identity_main_fallback_",
        "if (title->GetComputedStyle() || title->GetLayoutObject())",
        "if (e->GetComputedStyle() || e->GetLayoutObject())",
        "sandium_trial_editorial_scope_",
        "SandiumMatched",
    ):
        # Matched author preflight is in style_resolver.cc, not this unit.
        if guard != "SandiumMatched" and cc.count(guard) < 1:
            raise ValueError("Missing reviewed admission guard: " + guard)
    cc = once(cc, "  if (!sandium_typography_decided_)\n    MaybeSetSandiumTypographyBeforeFirstStyle();",
              "  if (!sandium_typography_decided_)\n    MaybeSetSandiumTypographyBeforeFirstStyle();\n  else\n    MaybeRebindSandiumLegacyTypographyBeforeFirstStyle();")
    cc = once(cc, "void Document::MaybeSetSandiumTypographyBeforeFirstStyle() {",
              HELPERS + "void Document::MaybeSetSandiumTypographyBeforeFirstStyle() {")
    cc = once(cc, SELECT, SELECT_REBIND)
    cc = once(cc, ASSIGN, ASSIGN_NEW)
    cc = once(cc, PROSE, PROSE_NEW)
    cc = once(cc, "  if (late_body && !selected->empty() && !selected_div_count) {",
              "  if (!sandium_legacy_hydration_rebound_ && late_body &&\n"
              "      !selected->empty() && !selected_div_count) {")
    cc = once(cc, RETURN, RETURN_NEW)
    cc = once(cc, REJECT, REJECT_NEW)
    cc = once(cc, "  visitor->Trace(sandium_typography_title_);",
              "  visitor->Trace(sandium_legacy_hydration_candidate_prose_);\n  visitor->Trace(sandium_legacy_hydration_seen_prose_);\n  visitor->Trace(sandium_typography_title_);")
    hh = once(hh, HEADER, HEADER_NEW)
    return cc, hh

def stage(root):
    paths = (root/D, root/H)
    if any(p.is_symlink() or not p.is_file() or
           not p.resolve().is_relative_to(root.resolve()) for p in paths):
        raise ValueError("Missing reviewed legacy hydration source")
    raw = [p.read_bytes() for p in paths]
    new = [s.encode() for s in transform(*(b.decode() for b in raw))]
    for p, pre, post in zip(paths, raw, new):
        print("SANDIUM_LEGACY_HYDRATION_PIN", p.name,
              hashlib.sha256(pre).hexdigest(), "->",
              hashlib.sha256(post).hexdigest(), flush=True)
    for p, pre, post in zip(paths, raw, new):
        if p.read_bytes() != pre:
            raise ValueError("Legacy hydration source drift")
        p.write_bytes(post)
    print("SANDIUM_SAT_LEGACY_HYDRATION_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
