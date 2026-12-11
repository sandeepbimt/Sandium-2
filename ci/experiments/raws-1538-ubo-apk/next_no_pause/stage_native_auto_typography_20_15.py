"""Reconstructed native V2 prototype. Use only for source preflight."""
from pathlib import Path
import importlib.util, argparse
D='third_party/blink/renderer/core/dom/document.cc'
H='third_party/blink/renderer/core/dom/document.h'
S='third_party/blink/renderer/core/css/resolver/style_resolver.cc'
SCAN=r"""
namespace {
bool SandiumReutersParagraphMarker(const AtomicString& marker) {
  constexpr auto kPrefix = std::to_array("paragraph-");
  constexpr unsigned kPrefixLength = kPrefix.size() - 1;
  if (marker.length() <= kPrefixLength ||
      marker.length() > kPrefixLength + 6)
    return false;
  for (unsigned i = 0; i < kPrefixLength; ++i) {
    if (marker[i] != kPrefix.at(i))
      return false;
  }
  for (unsigned i = kPrefixLength; i < marker.length(); ++i) {
    if (marker[i] < '0' || marker[i] > '9')
      return false;
  }
  return true;
}

bool SandiumIsReutersProseDiv(const Element& element) {
  if (!element.HasTagName(html_names::kDivTag))
    return false;
  DEFINE_STATIC_LOCAL(const AtomicString, testid, ("data-testid"));
  return SandiumReutersParagraphMarker(element.getAttribute(testid)) &&
         !element.FastHasAttribute(html_names::kRoleAttr) &&
         !element.FastHasAttribute(html_names::kTabindexAttr);
}

bool SandiumReutersProseInline(const Element& element) {
  if (element.FastHasAttribute(html_names::kRoleAttr) ||
      element.FastHasAttribute(html_names::kTabindexAttr) ||
      element.FastHasAttribute(html_names::kHiddenAttr) ||
      element.FastHasAttribute(html_names::kInertAttr) ||
      element.FastHasAttribute(html_names::kContenteditableAttr) ||
      element.FastGetAttribute(html_names::kAriaHiddenAttr) == "true")
    return false;
  return element.HasTagName(html_names::kATag) ||
         element.HasTagName(html_names::kSpanTag) ||
         element.HasTagName(html_names::kEmTag) ||
         element.HasTagName(html_names::kStrongTag) ||
         element.HasTagName(html_names::kBTag) ||
         element.HasTagName(html_names::kITag) ||
         element.HasTagName(html_names::kBrTag) ||
         element.HasTagName(html_names::kSupTag) ||
         element.HasTagName(html_names::kSubTag);
}

bool SandiumIsReutersPromo(const Element& element) {
  DEFINE_STATIC_LOCAL(const AtomicString, testid, ("data-testid"));
  return element.HasTagName(html_names::kPTag) &&
         element.getAttribute(testid) == "promo-box";
}

String SandiumReadingText(const Element& element,
                          unsigned& budget,
                          bool allow_bounded_prose_prefix = false,
                          bool strict_inline = false) {
  StringBuilder text;
  unsigned local = 64;
  for (Node* n = element.firstChild(); n; n = NodeTraversal::Next(*n, &element)) {
    if (!budget || !local)
      return String();
    --budget;
    --local;
    if (auto* child = DynamicTo<Text>(n)) {
      const auto& data = child->data();
      const unsigned remaining = 512 - text.length();
      if (data.length() > remaining) {
        if (!allow_bounded_prose_prefix)
          return String();
        for (unsigned i = 0; i < remaining; ++i)
          text.Append(data[i]);
        // Keep checking inline descendants after filling the bounded sample.
        // Never interpret text after the sampled prefix as a size threshold.
        if (!strict_inline)
          break;
        continue;
      }
      text.Append(data);
    } else if (strict_inline) {
      if (auto* element_child = DynamicTo<Element>(n);
          element_child && !SandiumReutersProseInline(*element_child))
        return String();
    }
  }
  return text.ToString().SimplifyWhiteSpace();
}


// Recognize only U+00A0 or two explicit encodings; do not decode metadata.
unsigned SandiumMetadataNbspWidthAt(const String& text, unsigned offset) {
  const auto ch = text[offset];
  if (ch == 0x00A0)
    return 1;
  if (ch != '&' || text.length() - offset < 6 || text[offset + 1] != '#' ||
      text[offset + 5] != ';')
    return 0;
  const auto first = text[offset + 2];
  const auto second = text[offset + 3];
  const auto third = text[offset + 4];
  if ((first == '1' && second == '6' && third == '0') ||
      ((first == 'x' || first == 'X') && (second == 'a' || second == 'A') &&
       third == '0'))
    return 6;
  return 0;
}

// Preserve the normal exact match. A fallback may drop only one metadata-tail
// NBSP after the exact visible title, never embedded/repeated NBSP markers.
bool SandiumReadingTitleMatches(const String& visible, const String& metadata) {
  if (visible == metadata)
    return true;
  const unsigned visible_length = visible.length();
  const unsigned metadata_length = metadata.length();
  if (visible_length < 12 || metadata_length > 512 ||
      metadata_length <= visible_length)
    return false;
  const unsigned tail_length = metadata_length - visible_length;
  if ((tail_length != 1 && tail_length != 6) ||
      SandiumMetadataNbspWidthAt(metadata, visible_length) != tail_length)
    return false;
  for (unsigned i = 0; i < visible_length; ++i) {
    const auto ch = visible[i];
    if (ch != metadata[i] ||
        ((ch == '&' || ch == 0x00A0) && SandiumMetadataNbspWidthAt(visible, i)))
      return false;
  }
  return true;
}
bool SandiumIsNamedProseBody(const Element& element) {
  if (!element.HasTagName(html_names::kDivTag) &&
      !element.HasTagName(html_names::kSectionTag))
    return false;
  const auto& id = element.FastGetAttribute(html_names::kIdAttr);
  if (id == "articleBody" || id == "article-body" || id == "story-body")
    return true;
  if (!element.HasClass())
    return false;
  const auto& classes = element.ClassNames();
  return classes.Contains(AtomicString("article-desc")) ||
         classes.Contains(AtomicString("article-body")) ||
         classes.Contains(AtomicString("article-content")) ||
         classes.Contains(AtomicString("story-body")) ||
         classes.Contains(AtomicString("story-content"));
}

struct SandiumReadingPath {
  STACK_ALLOCATED();

 public:
  Element* article = nullptr;
  Element* body = nullptr;
  Element* named_body = nullptr;
  bool in_auxiliary_prose = false;
  bool blocked = false;
  bool in_header = false;
};

SandiumReadingPath SandiumReadPath(Element& element, const Element& body) {
  SandiumReadingPath p;
  unsigned depth = 24;
  for (Element* e = &element; e != &body; e = e->parentElement()) {
    if (!e || !depth--) {
      p.blocked = true;
      return p;
    }
    const auto& prop = e->FastGetAttribute(html_names::kItempropAttr);
    const auto& role = e->FastGetAttribute(html_names::kRoleAttr);
    const auto& cls = e->FastGetAttribute(html_names::kClassAttr);
    const auto& id = e->FastGetAttribute(html_names::kIdAttr);
    // A positively identified content wrapper may carry utility CSS. Keep a
    // hard upper bound and run the same exclusion checks on the entire string.
    const bool named_body =
        cls.length() <= 384 && !p.article && SandiumIsNamedProseBody(*e);
    if (prop == "author" || cls.length() > (named_body ? 384u : 256u) ||
        id.length() > 256 ||
        cls.GetString().contains("caption") || cls.GetString().contains("byline") ||
        cls.GetString().contains("author") || cls.GetString().contains("related") || cls.GetString().contains("comment") ||
        cls.GetString().contains("paywall") || cls.GetString().contains("teaser") ||
        cls.GetString().contains("recommend") || cls.GetString().contains("consent") || cls.GetString().contains("subscription") ||
        id.GetString().contains("paywall") || id.GetString().contains("teaser") ||
        role == "navigation" || role == "banner" || role == "complementary" ||
        role == "dialog" || role == "search" ||
        e->FastHasAttribute(html_names::kHiddenAttr) ||
        e->FastHasAttribute(html_names::kInertAttr) ||
        e->FastHasAttribute(html_names::kContenteditableAttr) ||
        e->FastGetAttribute(html_names::kAriaHiddenAttr) == "true" ||
        e->HasTagName(html_names::kAsideTag) || e->HasTagName(html_names::kFooterTag) ||
        e->HasTagName(html_names::kNavTag) || e->HasTagName(html_names::kFormTag) ||
        e->HasTagName(html_names::kButtonTag) || e->HasTagName(html_names::kFigureTag) ||
        e->HasTagName(html_names::kFigcaptionTag) || e->HasTagName(html_names::kTableTag) ||
        e->HasTagName(html_names::kPreTag) || e->HasTagName(html_names::kVideoTag) ||
        e->HasTagName(html_names::kAudioTag)) {
      p.blocked = true;
      return p;
    }
    p.in_header |= e->HasTagName(html_names::kHeaderTag);
    p.in_auxiliary_prose |= e->HasTagName(html_names::kLiTag) ||
                            e->HasTagName(html_names::kBlockquoteTag);
    if (named_body && !p.named_body)
      p.named_body = e;
    if (!p.article && (e->HasTagName(html_names::kArticleTag) || role == "article"))
      p.article = e;
    if (!p.body && prop == "articleBody")
      p.body = e;
  }
  return p;
}
}  // namespace

void Document::MaybeSetSandiumTypographyBeforeFirstStyle() {
  if (sandium_typography_decided_ || !IsActive() || !IsHTMLDocument() ||
      !IsInOutermostMainFrame() || !Url().ProtocolIsInHttpFamily() ||
      !GetSettings() || !GetSettings()->SandiumAutoTypography())
    return;
  Element* head_element = head();
  Element* body_element = body();
  if (InForcedColorsMode() || Printing() || !head_element || !body_element)
    return;

  // Never repeat the scan without a structural change. Bound document work
  // even when a publisher streams content across several frames.
  const uint64_t version = DomTreeVersion();
  if (sandium_typography_attempts_ &&
      sandium_typography_last_dom_version_ == version)
    return;
  if (sandium_typography_attempts_ == 4) {
    sandium_typography_decided_ = true;
    return;
  }
  ++sandium_typography_attempts_;
  sandium_typography_last_dom_version_ = version;

  bool intent = false;
  String headline;
  unsigned head_budget = 192;
  for (Element* e = ElementTraversal::FirstChild(*head_element); e;
       e = ElementTraversal::NextSibling(*e)) {
    if (!head_budget--)
      return;
    auto* meta = DynamicTo<HTMLMetaElement>(e);
    if (!meta)
      continue;
    const auto& prop = meta->FastGetAttribute(html_names::kPropertyAttr);
    const auto& value = meta->Content();
    intent |= (prop == "og:type" && (value == "article" || value == "Article")) ||
              (prop == "article:published_time" && !value.empty());
    if (prop == "og:title" && value.length() >= 12 && value.length() <= 512) {
      if (!headline.empty())
        return;
      headline = value.GetString().SimplifyWhiteSpace();
    }
  }
  if (!intent || headline.empty()) {
    if (!Parsing())
      sandium_typography_decided_ = true;
    return;
  }

  constexpr unsigned kMaxParagraphs = 96;
  constexpr unsigned kMaxRootSpan = 720;
  using ReadingElements = HeapVector<Member<Element>>;
  struct Cluster {
    STACK_ALLOCATED();

   public:
    Element* owner = nullptr;
    Element* common_root = nullptr;
    unsigned chars = 0;
    ReadingElements paragraphs;
  };
  // Fixed stack storage: never put Oilpan references in an off-heap vector.
  constexpr unsigned kMaxClusters = 12;
  std::array<Cluster, kMaxClusters> clusters;
  unsigned cluster_count = 0;
  HeapVector<Member<Element>, 7> roots;
  ReadingElements marked, named, plain;
  unsigned budget = 4096, post_title = 0, checks = 128;
  Element* title = nullptr;
  Element* article = nullptr;
  Element* marked_body = nullptr;
  Element* named_body = nullptr;
  bool marked_has_substantial_prose = false;
  bool named_has_substantial_prose = false;
  bool named_is_ambiguous = false;
  Element* selected_root = nullptr;
  const bool reuters = Url().Host() == "www.reuters.com" ||
                       Url().Host() == "reuters.com";
  for (Node* n = body_element->firstChild(); n; n = NodeTraversal::Next(*n, body_element)) {
    if (!budget--)
      return;
    if (title && post_title <= kMaxRootSpan)
      ++post_title;
    auto* e = DynamicTo<Element>(n);
    if (!e)
      continue;
    bool heading = e->HasTagName(html_names::kH1Tag);
    if (!heading && !title)
      continue;
    const bool div_prose = reuters && !heading && SandiumIsReutersProseDiv(*e);
    if (reuters && !heading && SandiumIsReutersPromo(*e))
      continue;
    if (!heading && !e->HasTagName(html_names::kPTag) && !div_prose)
      continue;
    const auto p = SandiumReadPath(*e, *body_element);
    if (p.blocked)
      continue;
    if (heading) {
      if (!SandiumReadingTitleMatches(SandiumReadingText(*e, budget), headline))
        continue;
      if (title)
        return;
      title = e;
      article = p.article;
      if (!article) {
        for (auto* a = e->parentElement(); a && a != body_element && roots.size() < 7;
             a = a->parentElement()) {
          if (a->HasTagName(html_names::kMainTag) ||
              a->FastGetAttribute(html_names::kRoleAttr) == "main")
            break;
          roots.push_back(a);
        }
      }
      continue;
    }
    if (p.article != article || (p.in_header && !p.body) ||
        (!article && (roots.empty() || post_title > kMaxRootSpan)))
      continue;
    // Keep the broad inference route strict. A declared or consistently
    // named body inside the matching semantic article has stronger evidence.
    // List summaries and embedded quotations are not that article's prose.
    const bool within_marked_article_body = article && p.body;
    const bool within_named_article_body =
        article && !p.body && p.named_body && !div_prose && !p.in_header;
    if (article && p.in_auxiliary_prose && !within_marked_article_body)
      continue;
    const unsigned chars =
        SandiumReadingText(*e, budget, article && !div_prose,
                           div_prose || within_named_article_body).length();
    if (!chars || (!within_marked_article_body && !within_named_article_body &&
                   chars < (article ? 55u : 65u)))
      continue;
    if (article) {
      if (p.body) {
        if (marked_body && marked_body != p.body)
          return;
        marked_body = p.body;
        marked_has_substantial_prose |= chars >= 55;
      }
      if (within_named_article_body) {
        if (named_body && named_body != p.named_body)
          named_is_ambiguous = true;
        named_body = p.named_body;
        named_has_substantial_prose |= chars >= 160;
        if (named.size() >= kMaxParagraphs)
          return;
        named.push_back(e);
        continue;
      }
      auto& out = p.body ? marked : plain;
      if (out.size() >= kMaxParagraphs)
        return;
      out.push_back(e);
      continue;
    }
    if (!checks--)
      return;
    Element* shared = nullptr;
    unsigned depth = 24;
    for (Element* a = e->parentElement(); a && depth--; a = a->parentElement()) {
      if (roots.Contains(a)) {
        shared = a;
        break;
      }
    }
    Element* owner = p.body ? p.body : e->parentElement();
    if (!shared || !owner || owner == shared)
      continue;
    bool inside = false;
    depth = 24;
    for (Element* a = owner->parentElement(); a && depth--; a = a->parentElement()) {
      if (a == shared) {
        inside = true;
        break;
      }
    }
    if (!inside)
      continue;
    Cluster* found = nullptr;
    for (unsigned i = 0; i < cluster_count; ++i) {
      if (clusters[i].owner == owner) {
        found = &clusters[i];
        break;
      }
    }
    if (!found) {
      if (cluster_count == kMaxClusters)
        return;
      found = &clusters[cluster_count++];
      found->owner = owner;
      found->common_root = shared;
    }
    if (found->paragraphs.size() >= kMaxParagraphs)
      return;
    if (found->common_root != shared)
      return;
    found->chars += chars;
    found->paragraphs.push_back(e);
  }

  const ReadingElements* selected = nullptr;
  if (article) {
    selected_root = article;
    if (marked_has_substantial_prose)
      selected = &marked;
    else if (!marked_body && !named_is_ambiguous &&
             named_has_substantial_prose)
      selected = &named;
    else if (!named_is_ambiguous && plain.size() >= 3)
      selected = &plain;
  } else {
    for (unsigned i = 0; i < cluster_count; ++i) {
      const auto& c = clusters[i];
      if (c.paragraphs.size() < 3 || c.chars < 240)
        continue;
      if (selected)
        return;
      selected = &c.paragraphs;
      selected_root = c.common_root;
    }
  }
  if (!title || !selected || !selected_root)
    return;
  // A masthead may have painted without article content. Still decline any
  // article if even one target already has style or layout.
  sandium_typography_decided_ = true;
  if (title->GetComputedStyle() || title->GetLayoutObject())
    return;
  unsigned selected_div_count = 0;
  for (const Element* e : *selected) {
    if (e->GetComputedStyle() || e->GetLayoutObject())
      return;
    if (reuters && e->HasTagName(html_names::kDivTag))
      ++selected_div_count;
  }
  if (selected_div_count && selected_div_count < 3)
    return;
  sandium_typography_title_ = title;
  sandium_typography_title_parent_ = title->parentElement();
  sandium_typography_root_ = selected_root;
  sandium_typography_root_parent_ = selected_root->parentElement();
  sandium_typography_selected_div_prose_ = selected_div_count >= 3;
  for (Element* e : *selected)
    sandium_typography_prose_parents_.insert(e, e->parentElement());
}

unsigned Document::SandiumTypographyPixels(Element& element) const {
  if (!sandium_typography_title_ || &element.GetDocument() != this ||
      !GetSettings() || !GetSettings()->SandiumAutoTypography() ||
      InForcedColorsMode() || Printing())
    return 0;
  const bool title = sandium_typography_title_.Get() == &element;
  Element* expected_parent = sandium_typography_title_parent_.Get();
  if (!title) {
    if (!element.HasTagName(html_names::kPTag) &&
        (!sandium_typography_selected_div_prose_ ||
         !element.HasTagName(html_names::kDivTag)))
      return 0;
    auto match = sandium_typography_prose_parents_.find(&element);
    if (match == sandium_typography_prose_parents_.end())
      return 0;
    if (element.HasTagName(html_names::kDivTag) &&
        !SandiumIsReutersProseDiv(element))
      return 0;
    expected_parent = match->value.Get();
  }
  Element* root = sandium_typography_root_.Get();
  if (!root || !expected_parent || expected_parent != element.parentElement() ||
      root->parentElement() != sandium_typography_root_parent_.Get())
    return 0;
  unsigned depth = 24;
  for (Element* a = expected_parent; a && depth--; a = a->parentElement()) {
    if (a == root)
      return title ? 20 : 15;
  }
  return 0;
}
"""
DECL=r"""
static CSSPropertyValueSet* SandiumTypographyDeclaration(unsigned pixels) {
  DEFINE_STATIC_LOCAL(
      Persistent<MutableCSSPropertyValueSet>, title,
      (MakeGarbageCollected<MutableCSSPropertyValueSet>(kHTMLStandardMode)));
  DEFINE_STATIC_LOCAL(
      Persistent<MutableCSSPropertyValueSet>, prose,
      (MakeGarbageCollected<MutableCSSPropertyValueSet>(kHTMLStandardMode)));
  auto* set = pixels == 20 ? title.Get() : prose.Get();
  if (set->IsEmpty()) {
    const auto* value = CSSNumericLiteralValue::Create(
        pixels, CSSPrimitiveValue::UnitType::kPixels);
    set->SetProperty(CSSPropertyID::kFontSize, *value, true /* important */);
  }
  return set;
}
"""
PLAN={
 D:[
 ('  CHECK(Lifecycle().StateAllowsTreeMutations());\n\n  // No SVG resources should be scheduled for invalidation outside of', '  CHECK(Lifecycle().StateAllowsTreeMutations());\n\n  if (!sandium_typography_decided_)\n    MaybeSetSandiumTypographyBeforeFirstStyle();\n\n  // No SVG resources should be scheduled for invalidation outside of'),
 ('#include <algorithm>', '#include <algorithm>\n#include <array>'),
 ('#include "third_party/blink/renderer/core/dom/node_traversal.h"',
  '#include "third_party/blink/renderer/core/dom/node_traversal.h"\n#include "third_party/blink/renderer/core/dom/text.h"'),
 ('void Document::FinishedParsing() {', SCAN+'\nvoid Document::FinishedParsing() {'),
 ('  DocumentParserTiming::From(*this).MarkParserStop();',
  '  DocumentParserTiming::From(*this).MarkParserStop();\n  MaybeSetSandiumTypographyBeforeFirstStyle();'),
 ('void Document::Trace(Visitor* visitor) const {',
  'void Document::Trace(Visitor* visitor) const {\n  visitor->Trace(sandium_typography_title_);\n  visitor->Trace(sandium_typography_title_parent_);\n  visitor->Trace(sandium_typography_root_);\n  visitor->Trace(sandium_typography_root_parent_);\n  visitor->Trace(sandium_typography_prose_parents_);'),
 ],
 H:[
 ('  void MarkFirstPaint();','  void MarkFirstPaint();\n  unsigned SandiumTypographyPixels(Element&) const;'),
 ('  WeakMember<Element> css_target_;','  WeakMember<Element> css_target_;\n  void MaybeSetSandiumTypographyBeforeFirstStyle();\n  bool sandium_typography_decided_ = false;\n  unsigned sandium_typography_attempts_ = 0;\n  uint64_t sandium_typography_last_dom_version_ = 0;\n  bool sandium_typography_selected_div_prose_ = false;\n  WeakMember<Element> sandium_typography_title_;\n  WeakMember<Element> sandium_typography_title_parent_;\n  WeakMember<Element> sandium_typography_root_;\n  WeakMember<Element> sandium_typography_root_parent_;\n  HeapHashMap<WeakMember<Element>, WeakMember<Element>> sandium_typography_prose_parents_;'),
 ],
 S:[
 ('DISABLE_CFI_PERF\nvoid StyleResolver::MatchAllRules(StyleResolverState& state,', DECL+'\nDISABLE_CFI_PERF\nvoid StyleResolver::MatchAllRules(StyleResolverState& state,'),
 ('  MatchUserRules(collector);\n\n  // Now check author rules',
  '  MatchUserRules(collector);\n  if (!state.IsForPseudoElement()) {\n    const unsigned pixels = GetDocument().SandiumTypographyPixels(element);\n    if (pixels) {\n      collector.AddElementStyleProperties(SandiumTypographyDeclaration(pixels),\n                                          CascadeOrigin::kUser, false, false);\n    }\n  }\n\n  // Now check author rules'),
 ],
}
def once(text,a,b):
    if text.count(a)!=1 or (b and b in text):
        raise ValueError(f'exact anchor mismatch: {a[:100]}')
    return text.replace(a,b,1)
def stage(root, legacy=None, flat=False):
    out={}
    for rel,edits in PLAN.items():
        path=Path(root)/(Path(rel).name if flat else rel)
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'unsafe input {rel}')
        source=path.read_bytes().decode()
        if rel==D and not flat:
            if legacy is None:
                raise ValueError('exact reviewed #1766 typography generator required')
            spec=importlib.util.spec_from_file_location('legacy_typography',legacy)
            m=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            old=('    if (settings->SandiumAutoTypography() && GetFrame()->IsMainFrame()) {\n'
                 '      css.Append(R"sandium('+m.RULE+')sandium");\n'
                 '      css.Append(R"sandium('+m.HEADLINE_RULE+')sandium");\n'
                 '    }\n')
            source=once(source,old,'')
        for a,b in edits:
            source=once(source,a,b)
        out[path]=source.encode()
    for path,contents in out.items():
        path.write_bytes(contents)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('--legacy-1766',type=Path)
    p.add_argument('--pinned-reference',action='store_true')
    a=p.parse_args()
    stage(a.root,a.legacy_1766,a.pinned_reference)
