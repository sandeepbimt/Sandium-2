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

// Only use corroborating metadata, never a URL, class substring, or site list
// as proof that an H1 owns an article.
bool SandiumMatchesEditorialTitle(Element& element, Element& head,
                                  bool main_fallback) {
  unsigned budget = 64;
  const String candidate = SandiumReadingText(element, budget);
  if (candidate.length() < 16)
    return false;
  String og_title;
  String publisher;
  String twitter_title;
  bool twitter_conflict = false;
  bool article_intent = false;
  unsigned remaining = 192;
  for (auto* e = ElementTraversal::FirstChild(head); e && remaining--;
       e = ElementTraversal::NextSibling(*e)) {
    const auto* meta = DynamicTo<HTMLMetaElement>(e);
    if (!meta)
      continue;
    const auto& name = meta->FastGetAttribute(html_names::kPropertyAttr);
    const auto& value = meta->Content();
    if (name == "og:title" && value.length() <= 512) {
      const String title = value.GetString().SimplifyWhiteSpace();
      if (!og_title.empty() && og_title != title)
        return false;
      og_title = title;
    }
    if ((name == "twitter:title" ||
         meta->FastGetAttribute(html_names::kNameAttr) == "twitter:title") &&
        value.length() <= 512) {
      const String title = value.GetString().SimplifyWhiteSpace();
      twitter_conflict |= !twitter_title.empty() && twitter_title != title;
      twitter_title = title;
    }
    if (name == "og:site_name" && value.length() <= 80)
      publisher = value.GetString().SimplifyWhiteSpace();
    article_intent |= (name == "og:type" &&
                       (value == "article" || value == "Article")) ||
                      (name == "article:published_time" && !value.empty());
  }
  const String exact = candidate.SimplifyWhiteSpace();
  const bool exact_twitter = !twitter_conflict && twitter_title == exact;
  if (main_fallback) {
    if (!article_intent || og_title != exact)
      return false;
    if (exact_twitter)
      return true;
    const String schema_title = SandiumArticleSchemaHeadline(head);
    return schema_title.SimplifyWhiteSpace() == exact;
  }
  if (article_intent &&
      (exact_twitter || (!og_title.empty() &&
          (SandiumReadingTitleMatches(candidate, og_title) ||
           SandiumFormattedHeadlineMatches(candidate, og_title, publisher, true)))))
    return true;
  const String schema_title = SandiumArticleSchemaHeadline(head);
  return !schema_title.empty() &&
      (SandiumReadingTitleMatches(candidate, schema_title) ||
       SandiumFormattedHeadlineMatches(candidate, schema_title, publisher, true));
}

bool SandiumEditorialSafePath(Element& element, const Element& body) {
  unsigned depth = 24;
  for (Element* e = &element; e && e != &body && depth--; e = e->parentElement()) {
    const auto& role = e->FastGetAttribute(html_names::kRoleAttr);
    const auto& cls = e->FastGetAttribute(html_names::kClassAttr);
    if ((!role.empty() && role != "main" && role != "article") ||
        e->FastHasAttribute(html_names::kTabindexAttr) ||
        cls.GetString().contains("card") ||
        cls.GetString().contains("promo") ||
        cls.GetString().contains("carousel") ||
        cls.GetString().contains("Carousel") ||
        SandiumHasExplicitSizingConstraint(*e))
      return false;
  }
  return true;
}

// A main landmark alone is too broad. Admit only a non-landmark content
// subtree at most two ancestors above the independently corroborated H1.
Element* SandiumEditorialTitleOwner(Element& title,
                                    const SandiumReadingPath& path) {
  if (path.article)
    return path.article;
  if (!path.in_main)
    return nullptr;
  Element* parent = title.parentElement();
  if (!parent || SandiumIsMain(*parent) ||
      parent->HasTagName(html_names::kATag))
    return nullptr;
  Element* wrapper = parent->parentElement();
  if (!wrapper || SandiumIsMain(*wrapper) ||
      !(wrapper->HasTagName(html_names::kDivTag) ||
        wrapper->HasTagName(html_names::kSectionTag)) ||
      wrapper->FastHasAttribute(html_names::kRoleAttr))
    return nullptr;
  return wrapper;
}

bool SandiumEditorialBodyMember(Element& element, Element& owner,
                                const SandiumReadingPath& path) {
  if (path.blocked || path.in_header || path.in_auxiliary_prose)
    return false;
  if (path.article && path.article != &owner)
    return false;
  if (!path.article) {
    if (!path.in_main || !element.HasTagName(html_names::kPTag))
      return false;
    const Element* ancestor = element.parentElement();
    unsigned depth = 12;
    while (ancestor && ancestor != &owner && depth--) {
      if (SandiumIsMain(*ancestor))
        return false;
      ancestor = ancestor->parentElement();
    }
    if (ancestor != &owner)
      return false;
  }
  if (!path.article && element.parentElement() == &owner &&
      !owner.HasTagName(html_names::kSectionTag))
    return false;
  // Require real prose even inside labeled regions; references and metadata can
  // use an articleBody ancestor too. Reject button-like inline descendants.
  unsigned budget = 64;
  const unsigned length =
      SandiumReadingText(element, budget, true, true).length();
  if (length < 65)
    return false;
  if (path.body || path.named_body)
    return true;
  if (!element.HasTagName(html_names::kPTag) || length < 90)
    return false;
  // Plain article prose can have a different wrapper for each paragraph.
  // Require an editorial article owner, a corroborated H1 and a substantial
  // paragraph, not an arbitrary main region or one off-site widget.
  return true;
}

}  // namespace

unsigned Document::SandiumTypographyPixels(Element& element) {
  // The established route stays authoritative and exactly as in #1858.
  const unsigned legacy = SandiumLegacyTypographyPixels(element);
  auto first_style = [&]() -> unsigned {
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
    if (!document_body)
      return 0;
    unsigned pixels = SandiumExplicitFirstStylePixels(element, *document_body);
    if (!pixels || element.HasTagName(html_names::kH1Tag)) {
      const auto path = SandiumReadPath(element, *document_body);
      const bool heading = element.HasTagName(html_names::kH1Tag);
      if (!path.blocked &&
          (path.article || (path.in_main && (heading || sandium_editorial_owner_))) &&
          SandiumEditorialSafePath(element, *document_body)) {
        if (heading) {
          Element* owner = SandiumEditorialTitleOwner(element, path);
          if (owner && sandium_editorial_title_.Get() == &element &&
              sandium_editorial_owner_.Get() == owner) {
            pixels = 20;
          } else if (owner && !sandium_editorial_title_ &&
                     sandium_editorial_title_probes_ && head()) {
            --sandium_editorial_title_probes_;
            if (SandiumMatchesEditorialTitle(element, *head(), !path.article)) {
              sandium_editorial_title_ = &element;
              sandium_editorial_title_parent_ = element.parentElement();
              sandium_editorial_owner_ = owner;
              sandium_editorial_owner_parent_ = owner->parentElement();
              pixels = 20;
            }
          }
        } else if (!pixels && sandium_editorial_title_ && sandium_editorial_owner_ &&
                   sandium_editorial_title_->parentElement() == sandium_editorial_title_parent_.Get() &&
                   sandium_editorial_owner_->parentElement() == sandium_editorial_owner_parent_.Get()) {
          const auto title_path = SandiumReadPath(*sandium_editorial_title_, *document_body);
          if (!title_path.blocked &&
              SandiumEditorialTitleOwner(*sandium_editorial_title_, title_path) ==
                  sandium_editorial_owner_.Get() &&
              SandiumEditorialBodyMember(element, *sandium_editorial_owner_, path))
            pixels = 15;
        }
      }
    }
    if (pixels && it == sandium_explicit_first_style_parents_.end())
      sandium_explicit_first_style_parents_.insert(&element, element.parentElement());
    return pixels;
  };
  if (legacy && !element.HasTagName(html_names::kH1Tag))
    return legacy;
  const unsigned admitted = first_style();
  return legacy ? legacy : admitted;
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
              "  visitor->Trace(sandium_explicit_first_style_parents_);\n  visitor->Trace(sandium_editorial_title_);\n  visitor->Trace(sandium_editorial_title_parent_);\n  visitor->Trace(sandium_editorial_owner_);\n  visitor->Trace(sandium_editorial_owner_parent_);\n  visitor->Trace(sandium_typography_title_);")
    hh = once(hh, "  void MaybeSetSandiumTypographyBeforeFirstStyle();",
              "  unsigned SandiumLegacyTypographyPixels(Element&);\n"
              "  HeapHashMap<WeakMember<Element>, WeakMember<Element>>\n"
              "      sandium_explicit_first_style_parents_;\n"
              "  WeakMember<Element> sandium_editorial_title_;\n"
              "  WeakMember<Element> sandium_editorial_title_parent_;\n"
              "  WeakMember<Element> sandium_editorial_owner_;\n"
              "  WeakMember<Element> sandium_editorial_owner_parent_;\n"
              "  unsigned sandium_editorial_title_probes_ = 8;\n"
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
