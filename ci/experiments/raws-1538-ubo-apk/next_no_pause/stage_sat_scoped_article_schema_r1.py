#!/usr/bin/env python3
"""Narrow inferred main-article admission when typed schema lives beside its
reading owner rather than in HEAD. Requires exact OG + Twitter headline,
no declared og:type, one bounded local article schema with exact headline and
current document URL plus substantial articleBody. No page-wide scan, domain
rule, late admission, or relaxed per-element authored-sizing constraint.
"""
from pathlib import Path
import hashlib
import sys

D = Path("third_party/blink/renderer/core/dom/document.cc")

HELPER = r"""// Some server-rendered article documents place their independent JSON-LD
// just after the reading wrapper. Search only HEAD and the direct children of
// the established owner and its immediate parent; never traverse a broad
// page tree or the related cards. This is a new, stricter evidence lane only
// for main fallback when og:type is absent.
String SandiumScopedArticlePageKey(const String& url) {
  const auto query = url.find('?');
  const auto fragment = url.find('#');
  if (query == kNotFound)
    return fragment == kNotFound ? url : url.substr(0, fragment);
  return fragment == kNotFound || query < fragment
             ? url.substr(0, query) : url.substr(0, fragment);
}

bool SandiumScopedArticleSchemaMatches(Element& title, const Element& head,
                                       const String& exact) {
  const auto* lead = title.parentElement();
  const auto* owner = lead ? lead->parentElement() : nullptr;
  const auto* parent = owner ? owner->parentElement() : nullptr;
  if (!owner || !parent ||
      !(owner->HasTagName(html_names::kDivTag) ||
        owner->HasTagName(html_names::kSectionTag)) ||
      !(parent->HasTagName(html_names::kDivTag) ||
        parent->HasTagName(html_names::kSectionTag)) ||
      SandiumIsMain(*owner) || SandiumIsMain(*parent) ||
      owner->FastHasAttribute(html_names::kRoleAttr) ||
      parent->FastHasAttribute(html_names::kRoleAttr))
    return false;
  const String current =
      SandiumScopedArticlePageKey(title.GetDocument().Url().GetString());
  if (current.empty() || current.length() > 2048)
    return false;

  bool found = false;
  unsigned scripts = 12, remaining_code_units = 32768;
  for (const Element* scope : {&head, owner, parent}) {
    unsigned children = scope == &head ? 192 : 48;
    for (auto* e = ElementTraversal::FirstChild(*scope); e;
         e = ElementTraversal::NextSibling(*e)) {
      if (!children--)
        return false;
      if (!e->HasTagName(html_names::kScriptTag) ||
          e->FastGetAttribute(html_names::kTypeAttr) != "application/ld+json")
        continue;
      if (!scripts--)
        return false;
      const auto* text = DynamicTo<Text>(e->firstChild());
      if (!text || text->nextSibling() ||
          text->data().length() > 8192 ||
          text->data().length() > remaining_code_units)
        return false;
      remaining_code_units -= text->data().length();
      // Cheap bounded rejection of unrelated structured data. Never parse
      // untyped body text, ordinary JS, or the site's application state.
      if (!text->data().contains("headline") ||
          !text->data().contains("Article"))
        continue;
      const auto raw = text->data().Utf8();
      if (raw.length() > 12288)
        return false;
      auto value = base::JSONReader::Read(raw, base::JSON_PARSE_RFC, 12);
      if (!value)
        return false;
      const auto* object = value->GetIfDict();
      if (!object)
        return false;
      const auto* type = object->FindString("@type");
      if (!type || (*type != "Article" && *type != "NewsArticle" &&
                    *type != "AnalysisNewsArticle" &&
                    *type != "ReportageNewsArticle" &&
                    *type != "OpinionNewsArticle" &&
                    *type != "TechArticle" &&
                    *type != "BackgroundNewsArticle"))
        return false;  // Do not silently ignore a conflicting graph.
      const auto* title_value = object->FindString("headline");
      const auto* url = object->FindString("url");
      const auto* prose = object->FindString("articleBody");
      if (found || !title_value || title_value->size() > 1536 ||
          String::FromUtf8(*title_value).SimplifyWhiteSpace() != exact ||
          !url || url->size() > 2048 ||
          SandiumScopedArticlePageKey(String::FromUtf8(*url)) != current ||
          !prose || prose->size() < 240 || prose->size() > 8192)
        return false;
      found = true;
    }
  }
  return found;
}

"""

TITLE = "bool SandiumMatchesEditorialTitle(Element& element, Element& head,"
OGDECL = """  bool twitter_conflict = false;
  bool article_intent = false;
  unsigned remaining = 192;"""
OGNEW = """  bool twitter_conflict = false;
  bool article_intent = false;
  bool og_type_present = false;
  unsigned remaining = 192;"""
INTENT = """    article_intent |= (name == "og:type" &&
                       (value == "article" || value == "Article")) ||
                      (name == "article:published_time" && !value.empty());"""
INTENT_NEW = """    og_type_present |= name == "og:type";
""" + INTENT
OLD = """  if (main_fallback) {
    if (!article_intent || og_title != exact)
      return false;
    if (exact_twitter)
      return true;
    const String schema_title = SandiumArticleSchemaHeadline(head);
    return schema_title.SimplifyWhiteSpace() == exact;
  }"""
NEW = """  if (main_fallback) {
    if (og_title != exact)
      return false;
    if (!article_intent) {
      // Never contradict a supplied non-article og:type. This fallback
      // needs both exact social titles and local typed article body evidence.
      return !og_type_present && exact_twitter &&
             SandiumScopedArticleSchemaMatches(element, head, exact);
    }
    if (exact_twitter)
      return true;
    const String schema_title = SandiumArticleSchemaHeadline(head);
    return schema_title.SimplifyWhiteSpace() == exact;
  }"""

def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError("Unexpected scoped schema input: "+a[:80])
    return s.replace(a,b,1)

def transform(s):
    for a in ("SandiumEditorialSafePath(element, *document_body, path.article)",
              "if (element.GetComputedStyle() || element.GetLayoutObject()",
              "verified_main_owner == sandium_editorial_identity_main_fallback_"):
        if a not in s:
            raise ValueError("Missing existing main admission guard: "+a)
    # Replace only the exact original editorial metadata gate. The legacy
    # scanner, paragraph matching, and split/semantic routes remain unchanged.
    s=once(s,TITLE,HELPER+TITLE)
    s=once(s,OGDECL,OGNEW)
    s=once(s,INTENT,INTENT_NEW)
    return once(s,OLD,NEW)

def stage(root):
    p=root/D
    if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("Missing reviewed scoped schema source")
    pre=p.read_bytes()
    post=transform(pre.decode()).encode()
    print("SANDIUM_SCOPED_ARTICLE_SCHEMA_PIN",hashlib.sha256(pre).hexdigest(),
          "->",hashlib.sha256(post).hexdigest(),flush=True)
    if p.read_bytes()!=pre:
        raise ValueError("Scoped schema source drift")
    p.write_bytes(post)
    print("SANDIUM_SAT_SCOPED_ARTICLE_SCHEMA_STAGED",flush=True)

if __name__=="__main__":
    stage(Path(sys.argv[1]))
