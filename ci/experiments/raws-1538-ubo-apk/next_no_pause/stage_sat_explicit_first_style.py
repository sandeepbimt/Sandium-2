"""Additive SAT role recognition for exact #1858 typography staging.

Never alter the established classifier, reading-paper owner, typography size,
or fallback. Admit a narrow, explicit editorial role only on its first style.
"""
from pathlib import Path
import sys

ROOT = Path("third_party/blink/renderer/core/dom")
D, H = ROOT / "document.cc", ROOT / "document.h"
METHOD = "unsigned Document::SandiumTypographyPixels(Element& element) {"
NEW = r"""
namespace {

bool SandiumHasExplicitSizingConstraint(const Element& element) {
  // Do not trigger a style or layout update to check an unstyled element.
  // Inspect authored inline constraints and already-computed ancestor overflow.
  if (const auto* values = element.InlineStyle()) {
    for (CSSPropertyID id : {CSSPropertyID::kHeight, CSSPropertyID::kMaxHeight,
                             CSSPropertyID::kBlockSize, CSSPropertyID::kMaxBlockSize,
                             CSSPropertyID::kWebkitLineClamp,
                             CSSPropertyID::kOverflowX, CSSPropertyID::kOverflowY}) {
      if (values->GetPropertyCSSValue(id))
        return true;
    }
  }
  if (const auto* style = element.GetComputedStyle()) {
    if (style->OverflowX() == EOverflow::kHidden ||
        style->OverflowX() == EOverflow::kClip ||
        style->OverflowY() == EOverflow::kHidden ||
        style->OverflowY() == EOverflow::kClip)
      return true;
  }
  return false;
}

unsigned SandiumExplicitFirstStylePixels(Element& element, const Element& body) {
  const bool title = element.HasTagName(html_names::kH1Tag) &&
      element.FastGetAttribute(html_names::kItempropAttr) == "headline";
  if (!title && !element.HasTagName(html_names::kPTag) &&
      !SandiumIsReutersProseDiv(element))
    return 0;

  Element* parent = element.parentElement();
  if (!parent)
    return 0;
  Element* article = parent;
  if (title && parent->HasTagName(html_names::kHeaderTag))
    article = parent->parentElement();
  if (!title) {
    if (parent->FastGetAttribute(html_names::kItempropAttr) != "articleBody" ||
        !(parent->HasTagName(html_names::kDivTag) ||
          parent->HasTagName(html_names::kSectionTag)))
      return 0;
    article = parent->parentElement();
  }
  if (!article || !article->HasTagName(html_names::kArticleTag))
    return 0;
  Element* main = article->parentElement();
  if (!main || !SandiumIsMain(*main) || main->parentElement() != &body ||
      ElementTraversal::FirstChild(*main) != article)
    return 0;
  if (title &&
      (ElementTraversal::FirstChild(*parent) != &element ||
       (parent != article && ElementTraversal::FirstChild(*article) != parent)))
    return 0;

  const auto path = SandiumReadPath(element, body);
  if (path.blocked || path.in_auxiliary_prose || path.article != article ||
      (!title && (path.in_header || path.body != parent)))
    return 0;
  // There are at most five nodes here in the verified direct chain.
  for (Element* e = &element; e && e != &body; e = e->parentElement()) {
    const auto& role = e->FastGetAttribute(html_names::kRoleAttr);
    const auto& cls = e->FastGetAttribute(html_names::kClassAttr);
    if ((!role.empty() && role != "main" && role != "article") ||
        e->FastHasAttribute(html_names::kTabindexAttr) ||
        cls.GetString().contains("card") || cls.GetString().contains("promo") ||
        SandiumHasExplicitSizingConstraint(*e))
      return 0;
  }
  return title ? 20 : 15;
}

}  // namespace

unsigned Document::SandiumTypographyPixels(Element& element) {
  // The established route stays authoritative and exactly as in #1858.
  if (unsigned legacy = SandiumLegacyTypographyPixels(element))
    return legacy;
  if (!GetSettings() || !GetSettings()->SandiumAutoTypography() ||
      !IsActive() || !IsHTMLDocument() || !IsInOutermostMainFrame() ||
      !Url().ProtocolIsInHttpFamily() || InForcedColorsMode() ||
      BeforePrintingOrPrinting() || !element.isConnected() ||
      &element.GetDocument() != this || element.IsInShadowTree())
    return 0;
  // Reject ordinary elements before any allocation or structural work.
  if (!element.HasTagName(html_names::kH1Tag) &&
      !element.HasTagName(html_names::kPTag) &&
      !SandiumIsReutersProseDiv(element))
    return 0;

  auto it = sandium_explicit_first_style_parents_.find(&element);
  if (it == sandium_explicit_first_style_parents_.end()) {
    if (element.GetComputedStyle() || element.GetLayoutObject() ||
        sandium_explicit_first_style_parents_.size() >= 256u)
      return 0;
  } else if (it->value.Get() != element.parentElement()) {
    return 0;
  }

  const Element* document_body = body();
  const unsigned pixels = document_body
      ? SandiumExplicitFirstStylePixels(element, *document_body)
      : 0;
  if (pixels && it == sandium_explicit_first_style_parents_.end())
    sandium_explicit_first_style_parents_.insert(&element, element.parentElement());
  return pixels;
}

"""

def once(text, old, new):
    if text.count(old) != 1 or new in text:
        raise ValueError(f"Wrong or already staged SAT input: {old[:65]}")
    return text.replace(old, new, 1)

def transform(cc, hh):
    if "SandiumReadingPaperRoot() const" not in cc:
        raise ValueError("Required #1858 SDM owner accessor missing")
    cc = once(cc, METHOD, NEW + METHOD.replace("SandiumTypographyPixels", "SandiumLegacyTypographyPixels"))
    cc = once(cc, "  visitor->Trace(sandium_typography_title_);",
              "  visitor->Trace(sandium_explicit_first_style_parents_);\n  visitor->Trace(sandium_typography_title_);")
    hh = once(hh, "  void MaybeSetSandiumTypographyBeforeFirstStyle();",
              "  unsigned SandiumLegacyTypographyPixels(Element&);\n"
              "  HeapHashMap<WeakMember<Element>, WeakMember<Element>>\n"
              "      sandium_explicit_first_style_parents_;\n"
              "  void MaybeSetSandiumTypographyBeforeFirstStyle();")
    return cc, hh

def stage(src):
    cc, hh = src / D, src / H
    if any(p.is_symlink() or not p.is_file() for p in (cc, hh)):
        raise ValueError("Missing exact staged document source")
    nc, nh = transform(cc.read_text(), hh.read_text())
    cc.write_text(nc)
    hh.write_text(nh)
    print("SANDIUM_SAT_EXPLICIT_FIRST_STYLE_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
