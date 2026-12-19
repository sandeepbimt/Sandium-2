"""Admit separate headline and reading branches on corroborated articles."""
from pathlib import Path
import sys

D = Path('third_party/blink/renderer/core/dom/document.cc')
HELPERS = r"""
// Compare equivalent apostrophe typography, not title fragments or words.
bool SandiumSplitTitlesEqual(const String& a, const String& b) {
  if (a.length() != b.length() || a.length() < 16 || a.length() > 512)
    return false;
  auto fold = [](UChar c) -> UChar { return c == 0x2019 ? 0x27 : c; };
  for (unsigned i = 0; i < a.length(); ++i) {
    if (fold(a[i]) != fold(b[i]))
      return false;
  }
  return true;
}

bool SandiumSplitTitleCorroborated(Element& title, Element& head) {
  unsigned text_budget = 64;
  const String value = SandiumReadingText(title, text_budget).SimplifyWhiteSpace();
  bool og = false;
  bool twitter = false;
  bool article = false;
  unsigned head_budget = 192;
  for (auto* e = ElementTraversal::FirstChild(head); e && head_budget--;
       e = ElementTraversal::NextSibling(*e)) {
    const auto* meta = DynamicTo<HTMLMetaElement>(e);
    if (!meta)
      continue;
    const auto& property = meta->FastGetAttribute(html_names::kPropertyAttr);
    if (property == "og:type" && meta->Content() == "article")
      article = true;
    if (property == "og:title" || property == "twitter:title" ||
        meta->FastGetAttribute(html_names::kNameAttr) == "twitter:title") {
      if (meta->Content().length() > 512 ||
          !SandiumSplitTitlesEqual(value,
              meta->Content().GetString().SimplifyWhiteSpace()))
        return false;
      og |= property == "og:title";
      twitter |= property == "twitter:title" ||
          meta->FastGetAttribute(html_names::kNameAttr) == "twitter:title";
    }
  }
  return article && og && twitter &&
      !SandiumArticleSchemaHeadline(head).empty();
}

Element* SandiumSplitMainLandmark(Element& owner) {
  Element* main = nullptr;
  unsigned budget = 24;
  for (auto* child = ElementTraversal::FirstChild(owner); child;
       child = ElementTraversal::NextSibling(*child)) {
    if (!budget--)
      return nullptr;
    if (SandiumIsMain(*child)) {
      if (main)
        return nullptr;
      main = child;
      continue;
    }
    for (auto* inner = ElementTraversal::FirstChild(*child); inner;
         inner = ElementTraversal::NextSibling(*inner)) {
      if (!budget--)
        return nullptr;
      if (SandiumIsMain(*inner)) {
        if (main)
          return nullptr;
        main = inner;
      }
    }
  }
  return main;
}

// Only admit an outside headline in a distinct lead branch of a page wrapper
// that also owns exactly one nearby main landmark.
Element* SandiumSplitTitleOwner(Element& title, const Element& body,
                                const SandiumReadingPath& path) {
  if (path.blocked || path.article || path.in_main ||
      title.FastHasAttribute(html_names::kRoleAttr))
    return nullptr;
  Element* parent = title.parentElement();
  Element* lead = parent ? parent->parentElement() : nullptr;
  Element* owner = lead ? lead->parentElement() : nullptr;
  if (!parent || !lead || !owner || owner->parentElement() != &body ||
      !parent->HasTagName(html_names::kDivTag) ||
      !lead->HasTagName(html_names::kDivTag) ||
      !owner->HasTagName(html_names::kDivTag))
    return nullptr;
  Element* main = SandiumSplitMainLandmark(*owner);
  return main && main->parentElement() != lead ? owner : nullptr;
}

bool SandiumSplitBodyMember(Element& element, Element& owner,
                            const SandiumReadingPath& path) {
  if (path.blocked || !path.in_main || path.article || path.in_header ||
      path.in_auxiliary_prose || !element.HasTagName(html_names::kPTag))
    return false;
  auto* cluster = element.parentElement();
  auto* main = SandiumSplitMainLandmark(owner);
  if (!cluster || !main ||
      !(cluster->HasTagName(html_names::kDivTag) ||
        cluster->HasTagName(html_names::kSectionTag)))
    return false;
  unsigned depth = 5;
  Element* ancestor = cluster;
  for (; ancestor && ancestor != main && depth--;
       ancestor = ancestor->parentElement()) {}
  if (ancestor != main)
    return false;
  unsigned text_budget = 64;
  if (SandiumReadingText(element, text_budget, true, true).length() < 65)
    return false;
  // Demand multiple substantial first paragraphs in the same direct flow.
  // Do not admit isolated paragraphs from a sidebar, byline or embedded tile.
  auto* peer = ElementTraversal::FirstChild(*cluster);
  for (unsigned i = 0; i != 4; ++i) {
    if (!peer || !peer->HasTagName(html_names::kPTag) ||
        peer->FastHasAttribute(html_names::kRoleAttr))
      return false;
    unsigned peer_budget = 64;
    if (SandiumReadingText(*peer, peer_budget, true, true).length() < 65)
      return false;
    peer = ElementTraversal::NextSibling(*peer);
  }
  return true;
}

"""

def transform(cc):
    def once(old, new):
        nonlocal cc
        if cc.count(old) != 1 or new in cc:
            raise ValueError('Missing or duplicate anchor: ' + old[:80])
        cc = cc.replace(old, new, 1)
    anchor = 'bool SandiumEditorialBodyMember(Element& element, Element& owner,'
    once(anchor, HELPERS + anchor)
    once('(path.article || (path.in_main && (heading || sandium_editorial_owner_))) &&',
         '(heading || path.article || (path.in_main && sandium_editorial_owner_)) &&')
    once('          Element* owner = SandiumEditorialTitleOwner(element, path);',
         '''          Element* split_owner = SandiumSplitTitleOwner(element, *document_body, path);
          Element* owner = split_owner ? split_owner
                                       : SandiumEditorialTitleOwner(element, path);''')
    once('                SandiumMatchesEditorialTitle(element, *head(), !path.article,\n'
         '                                             semantic_article)) {',
         '''                (split_owner ? SandiumSplitTitleCorroborated(element, *head())
                             : SandiumMatchesEditorialTitle(element, *head(), !path.article,
                                                            semantic_article))) {''')
    old = '''              SandiumEditorialTitleOwner(*sandium_editorial_title_, title_path) ==
                  sandium_editorial_owner_.Get() &&
              SandiumEditorialBodyMember(element, *sandium_editorial_owner_, path))'''
    once(old, '''              ((SandiumEditorialTitleOwner(*sandium_editorial_title_, title_path) ==
                    sandium_editorial_owner_.Get() &&
                SandiumEditorialBodyMember(element, *sandium_editorial_owner_, path)) ||
               (SandiumSplitTitleOwner(*sandium_editorial_title_, *document_body, title_path) ==
                    sandium_editorial_owner_.Get() &&
                SandiumSplitBodyMember(element, *sandium_editorial_owner_, path))))''')
    return cc

if __name__ == '__main__':
    p = Path(sys.argv[1]) / D
    if p.is_symlink() or not p.is_file():
        raise ValueError('Missing staged document.cc')
    p.write_text(transform(p.read_text()))
    print('SANDIUM_SAT_SPLIT_BODY_STAGED', flush=True)
