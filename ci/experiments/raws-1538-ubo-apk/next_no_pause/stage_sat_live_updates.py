from pathlib import Path
import sys
D=Path('third_party/blink/renderer/core/dom/document.cc')
H=D.with_suffix('.h')
HELP=r'''
namespace {
String SandiumLiveDocumentKey(const String& url) {
  const auto hash = url.find('#');
  return hash == kNotFound ? url : url.substr(0, hash);
}

struct SandiumLiveMeta {
  bool article = false;
  bool live = false;
  Vector<String> titles;
  Vector<String> ids;
};

void SandiumCollectLiveMeta(const base::Value& value, const String& heading,
                            const String& url, unsigned depth, unsigned& budget,
                            bool update, SandiumLiveMeta& out) {
  if (!depth || !budget)
    return;
  --budget;
  if (const auto* list = value.GetIfList()) {
    for (const auto& item : *list) {
      if (!budget)
        break;
      SandiumCollectLiveMeta(item, heading, url, depth - 1, budget, update, out);
    }
    return;
  }
  const auto* object = value.GetIfDict();
  if (!object)
    return;
  const auto* type = object->FindString("@type");
  const auto* raw = object->FindString("headline");
  const auto* date = object->FindString("datePublished");
  const String title = raw && raw->size() <= 1536
                           ? String::FromUtf8(*raw).SimplifyWhiteSpace()
                           : String();
  if (type && date && date->size() >= 10 && date->size() <= 48) {
    if (!update && title == heading) {
      out.article |= *type == "NewsArticle";
      out.live |= *type == "LiveBlogPosting";
    }
    if (update && *type == "BlogPosting" && title.length() >= 8 &&
        title.length() <= 512 && out.titles.size() < 64) {
      const auto* raw_url = object->FindString("url");
      String id;
      for (const auto* raw_ref : {raw_url, object->FindString("@id")}) {
        if (!raw_ref || raw_ref->size() > 4096)
          continue;
        const String entry = String::FromUtf8(*raw_ref);
        const auto hash = entry.find('#');
        if (hash != kNotFound && entry.substr(0, hash) == url &&
            entry.length() - hash <= 129) {
          const String candidate = entry.substr(hash + 1);
          if (!id.empty() && id != candidate)
            return;
          id = candidate;
        }
      }
      for (wtf_size_t i = 0; i < out.titles.size(); ++i) {
        if (out.titles[i] == title && out.ids[i] == id)
          return;
      }
      out.titles.push_back(title);
      out.ids.push_back(id);
    }
  }
  if (!update && type && *type == "LiveBlogPosting") {
    if (const auto* entries = object->Find("liveBlogUpdate"))
      SandiumCollectLiveMeta(*entries, heading, url, depth - 1, budget, true, out);
  }
  if (const auto* graph = object->Find("@graph"))
    SandiumCollectLiveMeta(*graph, heading, url, depth - 1, budget, update, out);
}

SandiumLiveMeta SandiumLiveSchema(const Element& head, const String& heading,
                                 const String& url) {
  SandiumLiveMeta result;
  unsigned depth = 256, scripts = 32, remaining = 100000, budget = 384;
  bool canonical = false;
  for (auto* e = ElementTraversal::FirstChild(head); e && depth--;
       e = ElementTraversal::NextSibling(*e)) {
    if (e->HasTagName(html_names::kLinkTag) &&
        e->FastGetAttribute(html_names::kRelAttr) == "canonical")
      canonical |= e->FastGetAttribute(html_names::kHrefAttr).GetString() == url;
    if (!scripts || !budget || !e->HasTagName(html_names::kScriptTag) ||
        e->FastGetAttribute(html_names::kTypeAttr) != "application/ld+json")
      continue;
    --scripts;
    const auto* child = DynamicTo<Text>(e->firstChild());
    if (!child || child->nextSibling() || child->data().length() > 49152 ||
        child->data().length() > remaining)
      continue;
    remaining -= child->data().length();
    const auto raw = child->data().Utf8();
    if (raw.length() > 100000)
      continue;
    if (auto value = base::JSONReader::Read(raw, base::JSON_PARSE_RFC, 12))
      SandiumCollectLiveMeta(*value, heading, url, 7, budget, false, result);
  }
  return canonical ? std::move(result) : SandiumLiveMeta();
}

bool SandiumLiveUnlinkedHeading(const Element& h) {
  unsigned budget = 24;
  for (const Element* a = h.parentElement(); a && budget--; a = a->parentElement()) {
    if (a->HasTagName(html_names::kATag))
      return false;
    if (a->HasTagName(html_names::kBodyTag))
      return true;
  }
  return false;
}

bool SandiumHasLandmarkEditorialHeader(const Element& h, const Element& body) {
  unsigned budget = 12;
  bool header = false;
  for (const Element* e = h.parentElement(); e && e != &body && budget--;
       e = e->parentElement()) {
    if (e->HasTagName(html_names::kNavTag) ||
        e->HasTagName(html_names::kFooterTag) ||
        e->HasTagName(html_names::kAsideTag) ||
        e->HasTagName(html_names::kFigureTag) ||
        e->HasTagName(html_names::kButtonTag) ||
        e->HasTagName(html_names::kATag))
      return false;
    header |= e->HasTagName(html_names::kHeaderTag);
    if (SandiumIsMain(*e))
      return header;
  }
  return false;
}

bool SandiumLiveProse(Element& p, const Element& body,
                     const Vector<String>& titles, const Vector<String>& ids) {
  unsigned depth = 12;
  Element* entry = nullptr;
  bool list_item = false;
  bool anchored = false;
  for (Element* a = &p; a && a != &body && depth--; a = a->parentElement()) {
    if (a->HasTagName(html_names::kHeaderTag) || a->HasTagName(html_names::kFooterTag) ||
        a->HasTagName(html_names::kAsideTag) || a->HasTagName(html_names::kNavTag) ||
        a->HasTagName(html_names::kFigureTag) || a->HasTagName(html_names::kButtonTag) ||
        a->HasTagName(html_names::kATag) || a->FastHasAttribute(html_names::kRoleAttr) ||
        a->FastHasAttribute(html_names::kTabindexAttr) ||
        SandiumHasExplicitSizingConstraint(*a))
      return false;
    const Element* parent = a->parentElement();
    if (parent && a->HasTagName(html_names::kLiTag) &&
        (parent->HasTagName(html_names::kUlTag) || parent->HasTagName(html_names::kOlTag))) {
      const Element* sibling = ElementTraversal::NextSibling(*a);
      if (!sibling)
        sibling = ElementTraversal::PreviousSibling(*a);
      if (!sibling || !sibling->HasTagName(html_names::kLiTag))
        return false;
      entry = a;
      list_item = true;
      break;
    }
    const auto id = a->FastGetAttribute(html_names::kIdAttr).GetString();
    if (!id.empty() && ids.Contains(id)) {
      entry = a;
      anchored = true;
      break;
    }
  }
  if (!entry)
    return false;
  unsigned scan = 144, matches = 0;
  bool time = false;
  for (Element& e : ElementTraversal::DescendantsOf(*entry)) {
    if (!scan--)
      break;
    if (e.HasTagName(html_names::kTimeTag))
      time = true;
    if (!e.HasTagName(html_names::kH2Tag))
      continue;
    unsigned budget = 64;
    const String h = SandiumReadingText(e, budget).SimplifyWhiteSpace();
    unsigned identities = 0;
    for (wtf_size_t i = 0; i < titles.size(); ++i) {
      if (h == titles[i] && (list_item ||
          ids[i] == entry->FastGetAttribute(html_names::kIdAttr).GetString()))
        ++identities;
    }
    if (identities == 1)
      ++matches;
  }
  unsigned prose_budget = 64;
  if (matches != 1 || (anchored && !time))
    return false;
  // Once the exact update owns this paragraph, allow a compact sentence
  // within the same uninterrupted run of ordinary prose.
  return SandiumReadingText(p, prose_budget, true, true).length() >= 65 ||
         SandiumCompactProseNeighbors(p);
}
}  // namespace

'''
FLOW=r'''
    // Keep this lane independent of ordinary article ownership.
    const String live_document_key = SandiumLiveDocumentKey(Url().GetString());
    if (element.HasTagName(html_names::kH1Tag) && sandium_live_titles_.empty() &&
        sandium_live_title_probes_ && head() &&
        SandiumEditorialSafePath(element, *document_body, nullptr)) {
      if (SandiumLiveUnlinkedHeading(element)) {
        --sandium_live_title_probes_;
        unsigned text_budget = 64;
        const String heading = SandiumReadingText(element, text_budget).SimplifyWhiteSpace();
        if (heading.length() >= 16 && heading.length() <= 512) {
          auto meta = SandiumLiveSchema(*head(), heading, live_document_key);
          if (meta.article && meta.live && !meta.titles.empty()) {
            sandium_live_titles_ = std::move(meta.titles);
            sandium_live_ids_ = std::move(meta.ids);
            sandium_live_heading_ = heading;
            sandium_live_url_ = live_document_key;
          } else if (meta.article &&
                     SandiumHasLandmarkEditorialHeader(element, *document_body)) {
            // Exact dated schema + canonical establish the heading only.
            // They do not establish ownership of any feed prose.
            sandium_live_heading_ = heading;
            sandium_live_url_ = live_document_key;
          }
        }
      }
    }
    if (!sandium_live_heading_.empty() && sandium_live_url_ == live_document_key) {
      unsigned live_pixels = 0;
      if (element.HasTagName(html_names::kH1Tag) &&
          SandiumLiveUnlinkedHeading(element) &&
          SandiumEditorialSafePath(element, *document_body, nullptr) &&
          (!sandium_live_titles_.empty() ||
           SandiumHasLandmarkEditorialHeader(element, *document_body))) {
        unsigned budget = 64;
        if (SandiumReadingText(element, budget).SimplifyWhiteSpace() == sandium_live_heading_)
          live_pixels = 20;
      } else if (!legacy && !sandium_live_titles_.empty() &&
                 element.HasTagName(html_names::kPTag) &&
                 SandiumLiveProse(element, *document_body, sandium_live_titles_,
                                  sandium_live_ids_)) {
        live_pixels = 15;  // Existing declaration maps the prose role to 16 CSS px.
      }
      if (live_pixels) {
        if (it == sandium_explicit_first_style_parents_.end())
          sandium_explicit_first_style_parents_.insert(&element, element.parentElement());
        return live_pixels;
      }
    }
'''
def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError(a)
    return s.replace(a,b,1)
def transform(cc,hh):
    cc=once(cc,'unsigned Document::SandiumTypographyPixels(Element& element) {',
            HELP+'unsigned Document::SandiumTypographyPixels(Element& element) {')
    n='    unsigned pixels = SandiumExplicitFirstStylePixels(element, *document_body);'
    cc=once(cc,n,FLOW+n)
    n='  unsigned sandium_editorial_title_probes_ = 8;'
    hh=once(hh,n,'  unsigned sandium_live_title_probes_ = 4;\n'
                 '  Vector<String> sandium_live_titles_;\n'
                 '  Vector<String> sandium_live_ids_;\n'
                 '  String sandium_live_heading_;\n'
                 '  String sandium_live_url_;\n'+n)
    return cc,hh
if __name__=='__main__':
    a,b=(Path(sys.argv[1])/x for x in (D,H))
    if any(p.is_symlink() or not p.is_file() for p in (a,b)):
        raise ValueError('Missing reviewed source')
    s,t=transform(a.read_text(),b.read_text())
    a.write_text(s)
    b.write_text(t)
