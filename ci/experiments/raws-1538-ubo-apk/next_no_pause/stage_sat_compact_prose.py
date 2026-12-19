"""Review: compact prose only inside established article or live-update flow."""
from pathlib import Path
import sys

HELP=r'''
bool SandiumCompactProseNeighbors(const Element& p) {
  if (!p.HasTagName(html_names::kPTag) ||
      p.FastHasAttribute(html_names::kRoleAttr) ||
      p.FastHasAttribute(html_names::kTabindexAttr) ||
      p.FastHasAttribute(html_names::kContenteditableAttr) ||
      SandiumHasExplicitSizingConstraint(p))
    return false;
  unsigned budget = 64;
  const String sentence = SandiumReadingText(p, budget, true, true);
  const unsigned size = sentence.length();
  if (size < 32 || size >= 65)
    return false;
  const auto last = sentence[size - 1];
  if (last != '.' && last != '?' && last != '!' && last != 0x201d)
    return false;
  const auto has_long_sibling = [&p](bool earlier) {
    const Element* s = &p;
    for (unsigned n = 0; n < 3; ++n) {
      s = earlier ? ElementTraversal::PreviousSibling(*s)
                  : ElementTraversal::NextSibling(*s);
      if (!s || !s->HasTagName(html_names::kPTag) ||
          s->FastHasAttribute(html_names::kRoleAttr) ||
          s->FastHasAttribute(html_names::kTabindexAttr) ||
          s->FastHasAttribute(html_names::kContenteditableAttr) ||
          SandiumHasExplicitSizingConstraint(*s))
        return false;
      unsigned text_budget = 64;
      const unsigned length = SandiumReadingText(*s, text_budget, true, true).length();
      if (length >= 65)
        return true;
      if (length < 32)
        return false;
    }
    return false;
  };
  return has_long_sibling(true) && has_long_sibling(false);
}

'''
def once(s,a,b):
    if s.count(a)!=1 or b in s:raise ValueError(f'Unexpected anchor {a[:68]}')
    return s.replace(a,b,1)
def transform(s):
    anchor='bool SandiumEditorialBodyMember(Element& element, Element& owner,'
    s=once(s,anchor,HELP+anchor)
    start=s.index(anchor)
    code=s[start:]
    old='  if (length < 65)\n    return false;'
    idx=code.index(old)
    i=start+idx
    s=s[:i]+'''  if (length < 65) {
    // Compact sentences are classified only once the article ownership is
    // already established. Never use them to bootstrap a reading region.
    return path.article == &owner &&
           owner.HasTagName(html_names::kArticleTag) &&
           (path.body || path.named_body) &&
           SandiumCompactProseNeighbors(element);
  }'''+s[i+len(old):]
    return s
if __name__=='__main__':
    d=Path(sys.argv[1])/'third_party/blink/renderer/core/dom/document.cc'
    d.write_text(transform(d.read_text()))
