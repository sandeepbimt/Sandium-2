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
String SandiumFoldHeadlineTypography(const String& input) {
  if (input.length() > 512)
    return String();
  StringBuilder out;
  bool pending_space = false;
  bool last_punctuation = false;
  for (unsigned i = 0; i < input.length(); ++i) {
    const auto c = input[i];
    if (c == 0x27 || c == 0x22 || c == 0x2018 || c == 0x2019 ||
        c == 0x201c || c == 0x201d) {
      continue;
    }
    if (c == 0x20 || c == 0xa0) {
      pending_space = true;
      continue;
    }
    const bool punctuation = c == ':' || c == ',' || c == ';';
    if (pending_space && !out.empty() && !last_punctuation && !punctuation)
      out.Append(' ');
    out.Append(c);
    pending_space = false;
    last_punctuation = punctuation;
  }
  return out.ToString();
}

bool SandiumFormattedHeadlineMatches(const String& visible,
                                     const String& metadata,
                                     const String& publisher,
                                     bool in_an_article) {
  if (visible.length() < 24 || metadata.empty())
    return false;
  const String folded = SandiumFoldHeadlineTypography(visible);
  if (folded.length() < 24)
    return false;
  const String other = SandiumFoldHeadlineTypography(metadata);
  if (folded == other)
    return true;
  // Allow a bounded display suffix only for the exact publisher name or
  // for a heading independently inside a semantic article.
  for (const char* separator : {" | ", " - "}) {
    const auto at = metadata.rfind(separator);
    if (at != String::npos && at >= 24 && metadata.length() - at <= 80 &&
        (in_an_article || (!publisher.empty() &&
                           metadata.substr(at + 3) == publisher)) &&
        SandiumFoldHeadlineTypography(metadata.substr(0, at)) == folded) {
      return true;
    }
  }
  if (other.length() >= 42 && other.ends_with(StringView(u"…"))) {
    return folded.starts_with(other.substr(0, other.length() - 1));
  }
  // A short category kicker can appear only on the page or only in
  // metadata. The rest of the title must match exactly after type folding.
  const auto without_kicker = [](const String& text) {
    const auto i = text.find(": ");
    if (i == String::npos || i < 2 || i > 28 || text.length() - i < 28)
      return String();
    return SandiumFoldHeadlineTypography(text.substr(i + 2));
  };
  return other == without_kicker(visible) || folded == without_kicker(metadata);
}

bool SandiumHasSpecificArticlePath(const KURL& url) {
  StringView path = url.GetPath();
  if (path.length() < 40 || path.length() > 512)
    return false;
  if (path.ends_with(static_cast<UChar>('/')))
    path = path.substr(0, path.length() - 1);
  const auto slash = path.rfind(static_cast<UChar>('/'));
  const auto tail = slash == StringView::npos ? path : path.substr(slash + 1);
  // A short CMS terminal ID is only a shape hint. Require a long
  // descriptive parent slug; neither a section URL nor the ID itself
  // supplies headline authority.
  if (tail.length() < 28) {
    if (tail.length() < 8 || slash == StringView::npos || !slash)
      return false;
    const auto is_short_id = [](auto chars) {
      unsigned label = 0, digits = 0;
      bool separator_seen = false;
      for (const auto c : chars) {
        if (!separator_seen && c >= 'a' && c <= 'z') {
          if (++label > 14)
            return false;
        } else if (!separator_seen && label && (c == '-' || c == '_')) {
          separator_seen = true;
        } else if (separator_seen && c >= '0' && c <= '9') {
          if (++digits > 14)
            return false;
        } else {
          return false;
        }
      }
      return separator_seen && digits >= 6;
    };
    if (!(tail.Is8Bit() ? is_short_id(tail.Span8())
                        : is_short_id(tail.Span16()))) {
      return false;
    }
    auto parent = path.substr(0, slash);
    const auto parent_slash = parent.rfind(static_cast<UChar>('/'));
    if (parent_slash != StringView::npos)
      parent = parent.substr(parent_slash + 1);
    if (parent.length() < 28)
      return false;
    const auto descriptive = [](auto chars) {
      unsigned separators = 0;
      for (const auto c : chars) {
        if ((c == '-' || c == '_') && ++separators >= 5)
          return true;
      }
      return false;
    };
    return parent.Is8Bit() ? descriptive(parent.Span8())
                           : descriptive(parent.Span16());
  }
  const auto matches = [](auto chars) {
    unsigned separators = 0, digits = 0;
    for (const auto c : chars) {
      separators += c == '-' || c == '_';
      if (c >= '0' && c <= '9') {
        if (++digits >= 6)
          return true;
      } else {
        digits = 0;
      }
    }
    return separators >= 5;
  };
  return tail.Is8Bit() ? matches(tail.Span8()) : matches(tail.Span16());
}

bool SandiumIsDeclaredArticleHeading(const Element& element) {
  if (element.FastGetAttribute(html_names::kItempropAttr) == "headline")
    return true;
  if (!element.HasClass() ||
      element.FastGetAttribute(html_names::kClassAttr).length() > 256)
    return false;
  const auto& classes = element.ClassNames();
  return classes.Contains(AtomicString("article-title")) ||
         classes.Contains(AtomicString("article-headline")) ||
         classes.Contains(AtomicString("story-title")) ||
         classes.Contains(AtomicString("post-title")) ||
         classes.Contains(AtomicString("entry-title")) ||
         classes.Contains(AtomicString("articleTitle")) ||
         classes.Contains(AtomicString("article_title")) ||
         classes.Contains(AtomicString("post_title")) ||
         classes.Contains(AtomicString("storyTitle"));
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
         classes.Contains(AtomicString("story-content")) ||
         classes.Contains(AtomicString("post-content")) ||
         classes.Contains(AtomicString("wp-block-post-content")) ||
         classes.Contains(AtomicString("gutenberg-content")) ||
         classes.Contains(AtomicString("article__body")) ||
         classes.Contains(AtomicString("post__content")) ||
         classes.Contains(AtomicString("storyContent"));
}

bool SandiumIsMain(const Element& element) {
  return element.HasTagName(html_names::kMainTag) ||
         element.FastGetAttribute(html_names::kRoleAttr) == "main";
}

// JSON-LD is only a corroborating title/intent source. Never use it to
// choose a body or execute anything. Treat conflicting articles as unknown.
struct SandiumSchemaTitle {
  String headline;
  bool conflicting = false;
};

void ReadSandiumSchemaValue(const base::Value& value,
                            SandiumSchemaTitle& out,
                            unsigned& budget,
                            unsigned depth) {
  if (!budget || !depth || out.conflicting)
    return;
  --budget;
  if (const auto* list = value.GetIfList()) {
    for (const auto& child : *list) {
      if (!budget || out.conflicting)
        break;
      ReadSandiumSchemaValue(child, out, budget, depth - 1);
    }
    return;
  }
  const auto* object = value.GetIfDict();
  if (!object)
    return;
  const auto* type = object->FindString("@type");
  if (type && (*type == "Article" || *type == "NewsArticle" ||
               *type == "BlogPosting" || *type == "AnalysisNewsArticle" ||
               *type == "ReportageNewsArticle" || *type == "OpinionNewsArticle" ||
               *type == "ReviewNewsArticle" || *type == "LiveBlogPosting" ||
               *type == "TechArticle" || *type == "BackgroundNewsArticle")) {
    const auto* title = object->FindString("headline");
    if (title && title->size() >= 12 && title->size() <= 1536) {
      const String normalized = String::FromUtf8(*title).SimplifyWhiteSpace();
      if (normalized.length() >= 12 && normalized.length() <= 512) {
        if (!out.headline.empty() && normalized != out.headline)
          out.conflicting = true;
        else
          out.headline = normalized;
      }
    }
  }
  for (const char* key : {"@graph", "mainEntity"}) {
    if (const auto* child = object->Find(key))
      ReadSandiumSchemaValue(*child, out, budget, depth - 1);
  }
}

String SandiumArticleSchemaHeadline(const Element& head) {
  constexpr unsigned kMaxSchemaCodeUnits = 4096;
  unsigned head_budget = 192, scripts = 2, schema_values = 24;
  SandiumSchemaTitle result;
  for (auto* entry = ElementTraversal::FirstChild(head); entry;
       entry = ElementTraversal::NextSibling(*entry)) {
    if (!head_budget-- || !scripts || !schema_values || result.conflicting)
      break;
    if (!entry->HasTagName(html_names::kScriptTag) ||
        entry->FastGetAttribute(html_names::kTypeAttr) != "application/ld+json")
      continue;
    --scripts;
    const Node* child = entry->firstChild();
    const auto* text = DynamicTo<Text>(child);
    if (!text || child->nextSibling() ||
        text->data().length() > kMaxSchemaCodeUnits) {
      continue;
    }
    const auto raw = text->data().Utf8();
    if (raw.length() > 8192)
      continue;
    if (auto value = base::JSONReader::Read(raw, base::JSON_PARSE_RFC, 12))
      ReadSandiumSchemaValue(*value, result, schema_values, 5);
  }
  return result.conflicting ? String() : result.headline;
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
  bool in_main = false;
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
    p.in_main |= SandiumIsMain(*e);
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

// This lane is additive: it styles timestamped live prose only inside
// the exact story root selected by the existing first-style classifier.
bool IsSandiumLiveUpdate(const Element& entry) {
  const auto& prop = entry.FastGetAttribute(html_names::kItempropAttr);
  if (prop == "liveBlogUpdate")
    return true;
  const auto& cls = entry.FastGetAttribute(html_names::kClassAttr);
  return entry.HasClass() && cls.length() <= 160 &&
         (entry.ClassNames().Contains(AtomicString("live-update")) ||
          entry.ClassNames().Contains(AtomicString("live-event")) ||
          cls.GetString().contains("-live-event"));
}

// Scan bounded code-unit spans instead of StringView's unsafe index API.
template <typename Span>
bool SandiumLiveStampUnits(Span units) {
  unsigned digits = 0;
  unsigned number = 0;
  bool year = false;
  bool clock = false;
  bool after_hour = false;
  const auto finish = [&] {
    year |= digits == 4 && number >= 1900 && number <= 2099;
    clock |= after_hour && digits == 2 && number <= 59;
  };
  for (const auto unit : units) {
    if (unit >= '0' && unit <= '9') {
      if (digits < 5)
        number = number * 10 + (unit - '0');
      ++digits;
      continue;
    }
    finish();
    after_hour = unit == ':' && digits >= 1 && digits <= 2 && number < 24;
    number = 0;
    digits = 0;
  }
  finish();
  return year && clock;
}

bool IsSandiumLiveStamp(StringView value) {
  if (value.length() < 12 || value.length() > 80)
    return false;
  return value.Is8Bit() ? SandiumLiveStampUnits(value.Span8())
                        : SandiumLiveStampUnits(value.Span16());
}

String SandiumLiveTime(const Element& entry) {
  unsigned left = 18;
  for (Node* n = entry.firstChild(); n && left--;
       n = NodeTraversal::Next(*n, &entry)) {
    auto* e = DynamicTo<Element>(n);
    if (!e)
      continue;
    if (e->HasTagName(html_names::kPTag) ||
        e->HasTagName(html_names::kBlockquoteTag))
      return String();
    if (e->HasTagName(html_names::kTimeTag)) {
      const String value =
          e->FastGetAttribute(html_names::kDatetimeAttr).GetString();
      if (IsSandiumLiveStamp(value))
        return value;
    }
    if (e->HasTagName(html_names::kTimeTag) ||
        (e->HasClass() &&
         (e->ClassNames().Contains(AtomicString("time")) ||
          e->ClassNames().Contains(AtomicString("timestamp"))))) {
      unsigned budget = 12;
      const String value = SandiumReadingText(*e, budget);
      return IsSandiumLiveStamp(value) ? value : String();
    }
  }
  return String();
}

const Element* SandiumLiveOwner(const Element& prose, const Element& root) {
  unsigned depth = 12;
  const Element* entry = nullptr;
  for (const Element* a = prose.parentElement(); a && depth--;
       a = a->parentElement()) {
    if (a == &root)
      return entry;
    if (a->HasTagName(html_names::kBlockquoteTag))
      return nullptr;
    if (!a->HasTagName(html_names::kLiTag))
      continue;
    if (entry || !IsSandiumLiveUpdate(*a))
      return nullptr;
    const Element* list = a->parentElement();
    if (!list || (!list->HasTagName(html_names::kUlTag) &&
                  !list->HasTagName(html_names::kOlTag)))
      return nullptr;
    const auto& cls = list->FastGetAttribute(html_names::kClassAttr);
    if (a->FastGetAttribute(html_names::kItempropAttr) != "liveBlogUpdate" &&
        (!list->HasClass() || cls.length() > 180 ||
         (!list->ClassNames().Contains(AtomicString("timeline")) &&
          !cls.GetString().contains("live-update") &&
          !cls.GetString().contains("liveblog"))))
      return nullptr;
    entry = a;
  }
  return nullptr;
}

bool SandiumLivePeer(const Element& entry) {
  const String time = SandiumLiveTime(entry);
  if (time.empty())
    return false;
  const Element* list = entry.parentElement();
  if (!list)
    return false;
  unsigned left = 12;
  for (Node* n = list->firstChild(); n && left--; n = n->nextSibling()) {
    const auto* peer = DynamicTo<Element>(n);
    if (!peer || peer == &entry || !peer->HasTagName(html_names::kLiTag) ||
        !IsSandiumLiveUpdate(*peer) ||
        peer->FastHasAttribute(html_names::kHiddenAttr) ||
        peer->FastGetAttribute(html_names::kAriaHiddenAttr) == "true")
      continue;
    const String other = SandiumLiveTime(*peer);
    if (!other.empty() && other != time)
      return true;
  }
  return false;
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
  String alternate_headline;
  String publisher;
  bool alternate_conflict = false;
  bool has_schema_script = false;
  unsigned head_budget = 192;
  for (Element* e = ElementTraversal::FirstChild(*head_element); e;
       e = ElementTraversal::NextSibling(*e)) {
    if (!head_budget--)
      return;
    auto* meta = DynamicTo<HTMLMetaElement>(e);
    if (!meta) {
      if (!has_schema_script && e->HasTagName(html_names::kScriptTag) &&
          e->FastGetAttribute(html_names::kTypeAttr) == "application/ld+json") {
        const auto* text = DynamicTo<Text>(e->firstChild());
        has_schema_script = text && text->data().length() <= 4096;
      }
      continue;
    }
    const auto& prop = meta->FastGetAttribute(html_names::kPropertyAttr);
    const auto& value = meta->Content();
    intent |= (prop == "og:type" && (value == "article" || value == "Article")) ||
              (prop == "article:published_time" && !value.empty());
    if (prop == "og:site_name" && value.length() <= 80)
      publisher = value.GetString().SimplifyWhiteSpace();
    if (prop == "og:title" && value.length() >= 12 && value.length() <= 512) {
      if (!headline.empty())
        return;
      headline = value.GetString().SimplifyWhiteSpace();
    }
    if ((meta->FastGetAttribute(html_names::kItempropAttr) == "headline" ||
         prop == "headline") &&
        value.length() >= 12 && value.length() <= 512) {
      const String alternate = value.GetString().SimplifyWhiteSpace();
      if (!alternate_headline.empty() && alternate_headline != alternate)
        alternate_conflict = true;
      alternate_headline = alternate;
    }
  }
  if (alternate_conflict)
    alternate_headline = String();
  // Do not parse or allocate JSON metadata until a real, eligible heading
  // fails both regular exact comparisons. A bare homepage without a bounded
  // schema candidate keeps the existing early return.
  String schema_headline;
  bool schema_examined = !has_schema_script;
  // The extra route is never active for a home page or ordinary short
  // URL. Article-shaped URLs still need a corroborated document headline
  // and an editorial element; the URL is not itself authority to resize.
  const bool can_try_document_title =
      !intent && SandiumHasSpecificArticlePath(Url());
  const String raw_title = this->title();
  const String page_title =
      (intent || has_schema_script || can_try_document_title) &&
              raw_title.length() <= 512
          ? raw_title.SimplifyWhiteSpace()
          : String();
  const bool has_document_title =
      can_try_document_title && page_title.length() >= 24;
  if ((!intent || (headline.empty() && alternate_headline.empty())) &&
      !has_schema_script && !has_document_title) {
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
    Element* prose_branch = nullptr;
    unsigned chars = 0;
    ReadingElements paragraphs;
  };
  // Fixed stack storage: never put Oilpan references in an off-heap vector.
  constexpr unsigned kMaxClusters = 12;
  std::array<Cluster, kMaxClusters> clusters;
  unsigned cluster_count = 0;
  HeapVector<Member<Element>, 7> roots;
  ReadingElements marked, named, plain;
  // Direct prose can supplement a proven compact story only. Do not let it
  // bootstrap ownership or enter the same-parent / merged-branch lanes.
  constexpr unsigned kMaxDirectCompactProse = 8;
  ReadingElements direct_compact_prose;
  bool direct_compact_overflow = false;
  unsigned budget = 4096, post_title = 0, checks = 128;
  Element* title = nullptr;
  unsigned title_strength = 0;
  bool title_tied = false;
  Element* article = nullptr;
  Element* marked_body = nullptr;
  Element* marked_outer_body = nullptr;
  Element* named_body = nullptr;
  bool marked_multiple_sections = false;
  bool named_multiple_siblings = false;
  bool marked_has_substantial_prose = false;
  bool named_has_substantial_prose = false;
  bool named_is_ambiguous = false;
  unsigned plain_chars = 0;
  Element* selected_root = nullptr;
  Element* compact_root = nullptr;
  // This is an explicitly identified compact editorial container, not
  // body/main itself.
  const auto is_compact_story = [](const Element& element) {
    if (SandiumIsMain(element) ||
        (!element.HasTagName(html_names::kDivTag) &&
         !element.HasTagName(html_names::kSectionTag))) {
      return false;
    }
    if (SandiumIsNamedProseBody(element))
      return true;
    if (!element.HasClass())
      return false;
    const auto& c = element.ClassNames();
    return c.Contains(AtomicString("entry-content")) ||
           c.Contains(AtomicString("articlebodycontent")) ||
           c.Contains(AtomicString("article-body-content"));
  };
  const bool reuters = Url().Host() == "www.reuters.com" ||
                       Url().Host() == "reuters.com";
  for (Node* n = body_element->firstChild(); n;) {
    if (!budget--)
      return;
    auto* e = DynamicTo<Element>(n);
    // The path check below already excludes every descendant of these
    // subtrees. Skip them at their root instead of spending the editorial
    // budget on menus, widgets, video and hidden panels.
    const bool skip_subtree = e &&
        (e->HasTagName(html_names::kScriptTag) ||
         e->HasTagName(html_names::kStyleTag) ||
         e->HasTagName(html_names::kNavTag) ||
         e->HasTagName(html_names::kAsideTag) ||
         e->HasTagName(html_names::kFooterTag) ||
         e->HasTagName(html_names::kFormTag) ||
         e->HasTagName(html_names::kButtonTag) ||
         e->HasTagName(html_names::kFigureTag) ||
         e->HasTagName(html_names::kTableTag) ||
         e->HasTagName(html_names::kVideoTag) ||
         e->HasTagName(html_names::kAudioTag) ||
         e->FastHasAttribute(html_names::kHiddenAttr) ||
         e->FastHasAttribute(html_names::kInertAttr) ||
         e->FastGetAttribute(html_names::kAriaHiddenAttr) == "true");
    n = skip_subtree ? NodeTraversal::NextSkippingChildren(*n, body_element)
                     : NodeTraversal::Next(*n, body_element);
    if (skip_subtree)
      continue;
    if (title && post_title <= kMaxRootSpan)
      ++post_title;
    if (!e)
      continue;
    const bool heading =
        e->HasTagName(html_names::kH1Tag) ||
        ((e->HasTagName(html_names::kDivTag) ||
          e->HasTagName(html_names::kSpanTag)) &&
         e->FastGetAttribute(html_names::kRoleAttr) == "heading" &&
         e->FastGetAttribute(html_names::kAriaLevelAttr) == "1");
    if (!heading && (!title || title_tied))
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
      const String candidate = SandiumReadingText(*e, budget);
      if (candidate.empty())
        continue;
      const bool primary_match = intent && !headline.empty() &&
          SandiumReadingTitleMatches(candidate, headline);
      const bool alternate_match = intent && !alternate_headline.empty() &&
          SandiumReadingTitleMatches(candidate, alternate_headline);
      unsigned strength = primary_match ? 4u : (alternate_match ? 3u : 0u);
      if (!strength) {
        if (!schema_examined) {
          schema_examined = true;
          schema_headline = SandiumArticleSchemaHeadline(*head_element);
        }
        if (!schema_headline.empty() &&
            SandiumReadingTitleMatches(candidate, schema_headline)) {
          strength = 3;
        } else if (intent || !schema_headline.empty()) {
          const bool semantic_title_scope = p.article || p.in_main;
          if (SandiumFormattedHeadlineMatches(candidate, headline, publisher,
                                              semantic_title_scope) ||
              SandiumFormattedHeadlineMatches(candidate, alternate_headline,
                                              publisher, semantic_title_scope) ||
              SandiumFormattedHeadlineMatches(candidate, schema_headline,
                                              publisher, semantic_title_scope) ||
              SandiumFormattedHeadlineMatches(candidate, page_title, publisher,
                                              semantic_title_scope)) {
            strength = 2;
          } else if (candidate.length() >= 24 &&
                     (p.article || SandiumIsDeclaredArticleHeading(*e))) {
            // Only a unique H1 inside a real article may carry a different
            // wording (e.g. localized or editorial title vs SEO title).
            strength = 1;
          }
        } else if (has_document_title &&
                   (p.article || SandiumIsDeclaredArticleHeading(*e)) &&
                   (SandiumReadingTitleMatches(candidate, page_title) ||
                    (p.article && SandiumFormattedHeadlineMatches(
                                      candidate, page_title, publisher,
                                      /*in_an_article=*/true)))) {
          strength = 1;
        }
      }
      if (!strength)
        continue;
      // Keep match quality dominant; use real article ownership and an
      // explicit headline attribute only as tie-breakers. Equal candidates
      // still cause a refusal to guess.
      strength = strength * 4 + (p.article ? 2 : 0) +
          (e->FastGetAttribute(html_names::kItempropAttr) == "headline" ? 1 : 0);
      if (strength < title_strength)
        continue;
      if (title && strength == title_strength) {
        title_tied = true;
        continue;
      }
      if (title) {
        roots.clear();
        for (unsigned i = 0; i < cluster_count; ++i)
          clusters[i].paragraphs.clear();
        cluster_count = 0;
        post_title = 0;
        marked.clear();
        named.clear();
        plain.clear();
        direct_compact_prose.clear();
        direct_compact_overflow = false;
        marked_body = nullptr;
        marked_outer_body = nullptr;
        named_body = nullptr;
        marked_multiple_sections = false;
        named_multiple_siblings = false;
        marked_has_substantial_prose = false;
        named_has_substantial_prose = false;
        named_is_ambiguous = false;
        plain_chars = 0;
      }
      title = e;
      title_strength = strength;
      title_tied = false;
      article = p.article;
      if (!article) {
        compact_root = nullptr;
        if (title_strength >= 12) {
          Element* ancestor = title->parentElement();
          for (unsigned i = 0; ancestor && ancestor != body_element && i < 4;
               ++i, ancestor = ancestor->parentElement()) {
            if (is_compact_story(*ancestor)) {
              compact_root = ancestor;
              break;
            }
          }
        }
        for (auto* a = e->parentElement(); a && a != body_element && roots.size() < 7;
             a = a->parentElement()) {
          roots.push_back(a);
          if (SandiumIsMain(*a))
            break;
        }
      }
      continue;
    }
    if ((article && p.article != article) || (p.in_header && !p.body) ||
        (!article && (roots.empty() || post_title > kMaxRootSpan)))
      continue;
    // Keep the broad inference route strict. A declared or consistently
    // named body inside the matching semantic article has stronger evidence.
    // List summaries and embedded quotations are not that article's prose.
    const bool within_marked_article_body = article && p.body;
    const bool within_named_article_body =
        article && !p.body && p.named_body && !div_prose && !p.in_header;
    if (p.in_auxiliary_prose && !within_marked_article_body)
      continue;
    const unsigned chars =
        SandiumReadingText(*e, budget, !div_prose,
                           div_prose || within_named_article_body || !article)
            .length();
    if (!chars || (!within_marked_article_body && !within_named_article_body &&
                   chars < (article ? 55u : 65u)))
      continue;
    if (article) {
      if (p.body) {
        if (!marked_body) {
          marked_body = p.body;
          marked_outer_body = p.named_body;
        } else if (marked_body != p.body) {
          // Repeated ArticleBody sections may be siblings in one positively
          // identified editorial wrapper. Keep unrelated bodies ambiguous.
          if (!marked_outer_body || p.named_body != marked_outer_body ||
              marked_body->parentElement() != marked_outer_body ||
              p.body->parentElement() != marked_outer_body) {
            return;
          }
          marked_multiple_sections = true;
        }
        marked_has_substantial_prose |= chars >= 55;
      }
      if (within_named_article_body) {
        if (!named_body) {
          named_body = p.named_body;
        } else if (named_body != p.named_body) {
          if (named_body->parentElement() == article &&
              p.named_body->parentElement() == article)
            named_multiple_siblings = true;
          else
            named_is_ambiguous = true;
        }
        named_has_substantial_prose |= chars >= 160;
        if (named.size() >= kMaxParagraphs)
          return;
        named.push_back(e);
        continue;
      }
      auto& out = p.body ? marked : plain;
      if (!p.body)
        plain_chars += chars;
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
    Element* owner = p.body ? p.body :
                              (p.article ? p.article : e->parentElement());
    if (!shared || !owner)
      continue;
    if (owner == shared && !SandiumIsMain(*shared)) {
      if (shared == compact_root && !div_prose && !p.body && !p.article &&
          e->parentElement() == compact_root) {
        if (direct_compact_prose.size() < kMaxDirectCompactProse)
          direct_compact_prose.push_back(e);
        else
          direct_compact_overflow = true;
      }
      continue;
    }
    bool inside = owner == shared;
    depth = 24;
    for (Element* a = owner->parentElement(); a && depth--; a = a->parentElement()) {
      if (a == shared) {
        inside = true;
        break;
      }
    }
    if (!inside)
      continue;
    // Retain the original conservative same-parent decision. An editorial
    // branch spanning several wrapper parents is considered only as a
    // fallback when none of the original groups can prove a body.
    Element* branch = owner;
    depth = 24;
    while (branch && branch != shared && depth-- &&
           branch->parentElement() != shared) {
      branch = branch->parentElement();
    }
    if (!branch || (branch != shared && branch->parentElement() != shared))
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
      found->prose_branch = branch;
      found->chars = 0;
    }
    if (found->paragraphs.size() >= kMaxParagraphs)
      return;
    if (found->common_root != shared)
      return;
    found->chars += chars;
    found->paragraphs.push_back(e);
  }

  const ReadingElements* selected = nullptr;
  ReadingElements merged;
  if (article) {
    selected_root = article;
    if (marked_has_substantial_prose)
      selected = &marked;
    else if (!marked_body && !named_is_ambiguous &&
             named_has_substantial_prose)
      selected = &named;
    else if (!named_is_ambiguous &&
             (plain.size() >= 3 || (plain.size() == 2 && plain_chars >= 320)))
      selected = &plain;
  } else {
    for (unsigned i = 0; i < cluster_count; ++i) {
      const auto& c = clusters[i];
      if (c.paragraphs.size() < 3 || c.chars < 240)
        continue;
      if (selected) {
        // The same editor can emit several substantial subgroups. Try the
        // broader route only if all qualifying groups fall into its one
        // common editorial branch; genuinely competing branches still fail.
        selected = nullptr;
        selected_root = nullptr;
        break;
      }
      selected = &c.paragraphs;
      selected_root = c.common_root;
    }
    if (!selected) {
      for (unsigned i = 0; i < cluster_count; ++i) {
        const auto& first = clusters[i];
        bool earlier_branch = false;
        for (unsigned j = 0; j < i; ++j) {
          earlier_branch |= clusters[j].prose_branch == first.prose_branch &&
                            clusters[j].common_root == first.common_root;
        }
        if (!earlier_branch) {
          unsigned count = 0, chars = 0;
          for (unsigned j = i; j < cluster_count; ++j) {
            const auto& c = clusters[j];
            if (c.prose_branch != first.prose_branch ||
                c.common_root != first.common_root)
              continue;
            count += c.paragraphs.size();
            chars += c.chars;
          }
          const bool substantial_short_body =
              first.prose_branch && SandiumIsNamedProseBody(*first.prose_branch) &&
              count == 2 && chars >= 320;
          if (((count >= 3 && count <= kMaxParagraphs && chars >= 240) ||
               substantial_short_body)) {
            if (selected)
              return;  // Two plausible editorial branches.
            for (unsigned j = i; j < cluster_count; ++j) {
              const auto& c = clusters[j];
              if (c.prose_branch != first.prose_branch ||
                  c.common_root != first.common_root)
                continue;
              for (const auto& e : c.paragraphs)
                merged.push_back(e);
            }
            selected = &merged;
            selected_root = first.common_root;
          }
        }
      }
    }
  }
  // Reuse the bounded paragraph scan. Do not load a reader engine, rescan
  // the document, or promote an already selected result to a wider owner.
  ReadingElements compact;
  if (!selected && !article && !title_tied && title &&
      title_strength >= 12 && cluster_count >= 2) {
    if (compact_root) {
      bool unambiguous = true;
      unsigned paragraph_count = 0;
      unsigned total_chars = 0;
      for (unsigned i = 0; i < cluster_count; ++i) {
        const auto& c = clusters[i];
        // Validate the entire group using its already-proven owner.
        Element* owner = c.owner;
        unsigned steps = 0;
        while (owner && owner != compact_root && steps++ < 5) {
          // Check the starting owner too, not only its ancestors:
          // an inner independently labeled story is not this story.
          if (is_compact_story(*owner)) {
            owner = nullptr;
            break;
          }
          owner = owner->parentElement();
        }
        if (owner != compact_root || c.paragraphs.empty() ||
            c.paragraphs.size() > 32u - paragraph_count) {
          unambiguous = false;
          break;
        }
        paragraph_count += static_cast<unsigned>(c.paragraphs.size());
        total_chars += c.chars;
      }
      if (unambiguous && paragraph_count >= 3 && total_chars >= 320) {
        for (unsigned i = 0; i < cluster_count; ++i) {
          for (const auto& p : clusters[i].paragraphs)
            compact.push_back(p);
        }
        // Optional direct children must not veto proven wrapped prose.
        // If the supplemental group is oversized, keep the independently
        // proven wrapped-only result rather than styling a partial group.
        if (!direct_compact_overflow &&
            direct_compact_prose.size() <= 32u - paragraph_count) {
          for (const auto& p : direct_compact_prose) {
            if (p->parentElement() == compact_root)
              compact.push_back(p);
          }
        }
        selected = &compact;
        selected_root = compact_root;
      }
    }
  }
  if (!title || title_tied || !selected || !selected_root)
    return;
  // Share the proven editorial owner with the optional paint fallback,
  // even if its targets are already styled and typography must not reflow
  // them. The fallback reads the same bounded detection, not a second scan.
  if (article && selected_root == article && selected->size() >= 3) {
    sandium_reading_paper_root_ = article;
    sandium_reading_paper_parent_ = article->parentElement();
  }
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
  // Only a positively identified body may accept never-styled late prose,
  // and only under the same immediate parent as the original paragraphs.
  Element* late_body = nullptr;
  if (selected == &marked && !marked_multiple_sections)
    late_body = marked_body;
  else if (selected == &named && !named_multiple_siblings)
    late_body = named_body;
  if (late_body && !selected->empty() && !selected_div_count) {
    Element* parent = selected->front()->parentElement();
    bool same_parent = parent != nullptr;
    for (const Element* e : *selected)
      same_parent &= e->parentElement() == parent;
    if (same_parent) {
      sandium_typography_late_body_ = late_body;
      sandium_typography_late_body_parent_ = late_body->parentElement();
      sandium_typography_late_prose_parent_ = parent;
      sandium_typography_late_budget_ = 32;
    }
  }
  for (Element* e : *selected)
    sandium_typography_prose_parents_.insert(e, e->parentElement());
}

const Element* Document::SandiumReadingPaperRoot() const {
  const auto* root = sandium_reading_paper_root_.Get();
  return root && root->isConnected() &&
                 root->parentElement() == sandium_reading_paper_parent_.Get()
             ? root
             : nullptr;
}

unsigned Document::SandiumTypographyPixels(Element& element) {
  if (!sandium_typography_title_ || &element.GetDocument() != this ||
      !GetSettings() || !GetSettings()->SandiumAutoTypography() ||
      InForcedColorsMode() || Printing())
    return 0;
  Element* root = sandium_typography_root_.Get();
  if (!root || root->parentElement() != sandium_typography_root_parent_.Get())
    return 0;
  const bool title = sandium_typography_title_.Get() == &element;
  Element* expected_parent = sandium_typography_title_parent_.Get();
  if (!title) {
    if (!element.HasTagName(html_names::kPTag) &&
        (!sandium_typography_selected_div_prose_ ||
         !element.HasTagName(html_names::kDivTag)))
      return 0;
    auto match = sandium_typography_prose_parents_.find(&element);
    if (match == sandium_typography_prose_parents_.end()) {
      if (sandium_typography_live_probes_ &&
          element.HasTagName(html_names::kPTag) &&
          !element.GetComputedStyle() && !element.GetLayoutObject() &&
          sandium_typography_title_->parentElement() ==
              sandium_typography_title_parent_.Get()) {
        --sandium_typography_live_probes_;
        if (const auto* entry = SandiumLiveOwner(element, *root)) {
          if (Element* document_body = body()) {
            const auto path = SandiumReadPath(element, *document_body);
            unsigned budget = 64;
            if (!path.blocked && !path.in_header &&
                SandiumReadingText(element, budget, true, true).length() >= 65 &&
                SandiumLivePeer(*entry)) {
              sandium_typography_prose_parents_.insert(
                  &element, element.parentElement());
              return 15;
            }
          }
        }
      }
      Element* late_body = sandium_typography_late_body_.Get();
      Element* late_parent = sandium_typography_late_prose_parent_.Get();
      if (!sandium_typography_late_budget_ ||
          !element.HasTagName(html_names::kPTag) || !late_body || !late_parent ||
          element.GetComputedStyle() || element.GetLayoutObject() ||
          element.parentElement() != late_parent ||
          late_body->parentElement() != sandium_typography_late_body_parent_.Get() ||
          sandium_typography_title_->parentElement() !=
              sandium_typography_title_parent_.Get()) {
        return 0;
      }
      Element* document_body = body();
      if (!document_body)
        return 0;
      --sandium_typography_late_budget_;
      const auto p = SandiumReadPath(element, *document_body);
      if (p.blocked || p.in_header || p.in_auxiliary_prose || p.article != root ||
          (p.body ? p.body : p.named_body) != late_body)
        return 0;
      unsigned budget = 64;
      if (SandiumReadingText(element, budget, true, true).empty())
        return 0;
      sandium_typography_prose_parents_.insert(&element, late_parent);
      return 15;
    }
    if (element.HasTagName(html_names::kDivTag) &&
        !SandiumIsReutersProseDiv(element))
      return 0;
    expected_parent = match->value.Get();
  }
  if (!expected_parent || expected_parent != element.parentElement())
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
    // Keep the native role markers stable; SAT prose renders at 16 CSS px.
    const auto* value = CSSNumericLiteralValue::Create(
        pixels == 15 ? 16 : pixels, CSSPrimitiveValue::UnitType::kPixels);
    set->SetProperty(CSSPropertyID::kFontSize, *value, true /* important */);
    const auto* adjust = CSSNumericLiteralValue::Create(
        100, CSSPrimitiveValue::UnitType::kPercentage);
    set->SetProperty(CSSPropertyID::kTextSizeAdjust, *adjust,
                     true /* important */);
  }
  return set;
}
"""
PLAN={
 D:[
 ('  CHECK(Lifecycle().StateAllowsTreeMutations());\n\n  // No SVG resources should be scheduled for invalidation outside of', '  CHECK(Lifecycle().StateAllowsTreeMutations());\n\n  if (!sandium_typography_decided_)\n    MaybeSetSandiumTypographyBeforeFirstStyle();\n\n  // No SVG resources should be scheduled for invalidation outside of'),
 ('#include <algorithm>', '#include <algorithm>\n#include <array>\n\n#include "base/json/json_reader.h"\n#include "base/values.h"'),
 ('#include "third_party/blink/renderer/core/dom/node_traversal.h"',
  '#include "third_party/blink/renderer/core/dom/node_traversal.h"\n#include "third_party/blink/renderer/core/dom/text.h"'),
 ('void Document::FinishedParsing() {', SCAN+'\nvoid Document::FinishedParsing() {'),
 ('  DocumentParserTiming::From(*this).MarkParserStop();',
  '  DocumentParserTiming::From(*this).MarkParserStop();\n  MaybeSetSandiumTypographyBeforeFirstStyle();'),
 ('void Document::Trace(Visitor* visitor) const {',
  'void Document::Trace(Visitor* visitor) const {\n  visitor->Trace(sandium_typography_title_);\n  visitor->Trace(sandium_typography_title_parent_);\n  visitor->Trace(sandium_reading_paper_root_);\n  visitor->Trace(sandium_reading_paper_parent_);\n  visitor->Trace(sandium_typography_root_);\n  visitor->Trace(sandium_typography_root_parent_);\n  visitor->Trace(sandium_typography_late_body_);\n  visitor->Trace(sandium_typography_late_body_parent_);\n  visitor->Trace(sandium_typography_late_prose_parent_);\n  visitor->Trace(sandium_typography_prose_parents_);'),
 ],
 H:[
 ('  void MarkFirstPaint();','  void MarkFirstPaint();\n  unsigned SandiumTypographyPixels(Element&);\n  const Element* SandiumReadingPaperRoot() const;'),
 ('  WeakMember<Element> css_target_;','  WeakMember<Element> css_target_;\n  void MaybeSetSandiumTypographyBeforeFirstStyle();\n  bool sandium_typography_decided_ = false;\n  unsigned sandium_typography_attempts_ = 0;\n  uint64_t sandium_typography_last_dom_version_ = 0;\n  bool sandium_typography_selected_div_prose_ = false;\n  WeakMember<Element> sandium_typography_title_;\n  WeakMember<Element> sandium_typography_title_parent_;\n  WeakMember<Element> sandium_reading_paper_root_;\n  WeakMember<Element> sandium_reading_paper_parent_;\n  WeakMember<Element> sandium_typography_root_;\n  WeakMember<Element> sandium_typography_root_parent_;\n  WeakMember<Element> sandium_typography_late_body_;\n  WeakMember<Element> sandium_typography_late_body_parent_;\n  WeakMember<Element> sandium_typography_late_prose_parent_;\n  unsigned sandium_typography_late_budget_ = 0;\n  unsigned sandium_typography_live_probes_ = 128;\n  HeapHashMap<WeakMember<Element>, WeakMember<Element>> sandium_typography_prose_parents_;'),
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
            fallback = (
                '    if (settings->SandiumAutoTypography() && GetFrame()->IsMainFrame() &&\n'
                '        settings->GetTextSizeAdjustEnabled()) {\n'
                '      css.Append(R"sandium(@media screen and (forced-colors: none){'
                'html{ -webkit-text-size-adjust:90% !important;text-size-adjust:90% !important;}'
                ':where(body,body *){-webkit-text-size-adjust:inherit !important;'
                'text-size-adjust:inherit !important;}})sandium");\n'
                '    }\n')
            source=once(source,old,fallback)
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
