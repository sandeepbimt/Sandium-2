"""Admit a bounded split H1 only with exact independent article metadata."""
from pathlib import Path
import sys

DOC = Path('third_party/blink/renderer/core/dom/document.cc')
ANCHOR = 'bool SandiumMatchesEditorialTitle(Element& element, Element& head,'
HELPER = r'''// A short pre-title and its adjacent H1 can be two pieces of the same
// headline. Never use the combination without exact OG and typed schema.
String SandiumSplitEditorialHeadline(Element& heading) {
  if (ElementTraversal::FirstChild(heading))
    return String();
  Element* prefix = ElementTraversal::PreviousSibling(heading);
  if (!prefix || !prefix->HasTagName(html_names::kPTag) ||
      ElementTraversal::FirstChild(*prefix) ||
      prefix->FastHasAttribute(html_names::kRoleAttr) ||
      prefix->FastHasAttribute(html_names::kTabindexAttr))
    return String();
  unsigned budget = 16;
  const String first = SandiumReadingText(*prefix, budget).SimplifyWhiteSpace();
  const String second = SandiumReadingText(heading, budget).SimplifyWhiteSpace();
  // Leave the separate pre-title alone: it is below the minimum SAT prose
  // length. Do not concatenate a full deck or substantial lead paragraph.
  if (first.length() < 16 || first.length() >= 65 ||
      second.length() < 16 || second.length() > 200)
    return String();
  StringBuilder joined;
  joined.Append(first);
  joined.Append(' ');
  joined.Append(second);
  return joined.ToString();
}

'''
OLD = '  const bool exact_twitter = !twitter_conflict && twitter_title == exact;'
EXTRA = r'''
  if (semantic_article && article_intent && !og_title.empty() &&
      og_title != exact && !twitter_conflict) {
    const String split = SandiumSplitEditorialHeadline(element);
    if (!split.empty() && split == og_title &&
        (twitter_title.empty() || twitter_title == split) &&
        SandiumArticleSchemaHeadline(head, true) == split) {
      return true;
    }
  }'''
def once(text, a, b):
    if text.count(a) != 1 or b in text:
        raise ValueError(f'exact split heading anchor not found: {a[:75]}')
    return text.replace(a, b, 1)
def transform(source):
    source = once(source, ANCHOR, HELPER+ANCHOR)
    source = once(source, '                                  bool main_fallback) {',
                  '                                  bool main_fallback,\n                                  bool semantic_article) {')
    source = once(source, OLD, OLD+EXTRA)
    return once(source,'SandiumMatchesEditorialTitle(element, *head(), !path.article))',
                'SandiumMatchesEditorialTitle(element, *head(), !path.article,\n                                             semantic_article))')
if __name__ == '__main__':
    f = Path(sys.argv[1])/DOC
    if f.is_symlink() or not f.is_file():
        raise ValueError('Missing reviewed document.cc')
    f.write_text(transform(f.read_text()))
    print('SANDIUM_SAT_SPLIT_HEADING_STAGED',flush=True)
