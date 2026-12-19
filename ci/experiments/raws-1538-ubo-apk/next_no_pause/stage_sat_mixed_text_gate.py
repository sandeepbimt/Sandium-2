"""Guard the optional text-only lane using exact existing live editorial ownership."""
from pathlib import Path
import sys

D=Path('third_party/blink/renderer/core/dom/document.cc')
H=D.with_suffix('.h')
R=Path('third_party/blink/renderer/core/css/resolver/style_resolver.cc')

MIXED=r'''
const Element* SandiumSingleInlineProseControl(const Element& paragraph) {
  const Element* control = nullptr;
  unsigned count = 64;
  for (const Element& e : ElementTraversal::DescendantsOf(paragraph)) {
    if (!count--)
      return nullptr;
    if (!e.HasTagName(html_names::kButtonTag))
      continue;
    // Do not admit compound widgets or authored alternative activations.
    if (control || e.FastHasAttribute(html_names::kRoleAttr) ||
        e.FastHasAttribute(html_names::kHiddenAttr) ||
        e.FastHasAttribute(html_names::kInertAttr) ||
        e.FastHasAttribute(html_names::kContenteditableAttr))
      return nullptr;
    control = &e;
  }
  return control;
}

'''
QUERY=r'''
bool Document::SandiumMixedProseText(const Text& text) const {
  if (sandium_mixed_prose_paragraphs_.empty() || !GetSettings() ||
      !GetSettings()->SandiumAutoTypography() || !IsActive() ||
      !IsHTMLDocument() || !IsInOutermostMainFrame() ||
      !Url().ProtocolIsInHttpFamily() || InForcedColorsMode() ||
      BeforePrintingOrPrinting() || !text.isConnected() ||
      text.IsInShadowTree() || &text.GetDocument() != this)
    return false;

  unsigned depth = 6;
  for (Element* p = text.parentElement(); p && depth--;
       p = p->parentElement()) {
    if (p->HasTagName(html_names::kPTag)) {
      const auto it = sandium_mixed_prose_paragraphs_.find(p);
      if (it == sandium_mixed_prose_paragraphs_.end() ||
          it->value.Get() != p->parentElement() ||
          SandiumLiveDocumentKey(Url().GetString()) != sandium_live_url_ ||
          sandium_constrained_typography_.Contains(p) ||
          SandiumHasExplicitSizingConstraint(*p))
        return false;
      const auto* style = p->GetComputedStyle();
      return style && !style->HasPseudoElementStyle(kPseudoIdFirstLine) &&
             !style->HasPseudoElementStyle(kPseudoIdFirstLetter);
    }
    // Preserve controls, fine print, superscripts and every non-prose leaf.
    if (!SandiumReutersProseInline(*p) ||
        p->HasTagName(html_names::kSubTag) ||
        p->HasTagName(html_names::kSupTag) ||
        SandiumHasExplicitSizingConstraint(*p))
      return false;
  }
  return false;
}

bool Document::SandiumIsMixedProseParagraph(Element& p) const {
  return sandium_mixed_prose_paragraphs_.Contains(&p);
}

'''
def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError(f'Unexpected mixed prose gate anchor: {a[:75]}')
    return s.replace(a,b,1)

def transform(s,h,r):
    s=once(s,'                          bool strict_inline = false) {',
           '                          bool strict_inline = false,\n                          const Element* excluded_control = nullptr) {')
    s=once(s,'  for (Node* n = element.firstChild(); n; n = NodeTraversal::Next(*n, &element)) {\n    if (!budget || !local)',
           '''  for (Node* n = element.firstChild(); n;
       n = n == excluded_control ? NodeTraversal::NextSkippingChildren(*n, &element)
                                : NodeTraversal::Next(*n, &element)) {
    if (n == excluded_control)
      continue;
    if (!budget || !local)''')
    s=once(s,'bool SandiumLiveProse(Element& p, const Element& body,', MIXED+'bool SandiumLiveProse(Element& p, const Element& body,')
    s=once(s,'const Vector<String>& titles, const Vector<String>& ids) {\n  unsigned depth = 12;',
           'const Vector<String>& titles, const Vector<String>& ids,\n                     bool& mixed) {\n  unsigned depth = 12;')
    s=once(s,'''  return SandiumReadingText(p, prose_budget, true, true).length() >= 65 ||
         SandiumCompactProseNeighbors(p);''','''  if (SandiumReadingText(p, prose_budget, true, true).length() >= 65 ||
      SandiumCompactProseNeighbors(p))
    return true;
  if (const auto* button = SandiumSingleInlineProseControl(p)) {
    unsigned budget = 64;
    mixed = SandiumReadingText(p, budget, true, true, button).length() >= 65;
  }
  return mixed;''')
    s=once(s,'      unsigned live_pixels = 0;', '      unsigned live_pixels = 0;\n      bool mixed = false;')
    s=once(s,'sandium_live_ids_)) {', 'sandium_live_ids_, mixed)) {')
    s=once(s,'''        return live_pixels;
''','''        if (mixed) {
          // Commit the text-only exception instead of changing any P property.
          sandium_mixed_prose_paragraphs_.Set(&element, element.parentElement());
          return 0;
        }
        sandium_mixed_prose_paragraphs_.erase(&element);
        return live_pixels;
''')
    s=once(s,'unsigned Document::SandiumTypographyPixels(Element& element) {',
           QUERY+'unsigned Document::SandiumTypographyPixels(Element& element) {\n'
                 '  if (!sandium_mixed_prose_paragraphs_.empty() && element.HasTagName(html_names::kPTag))\n'
                 '    sandium_mixed_prose_paragraphs_.erase(&element);')
    s=once(s,'  visitor->Trace(sandium_timed_live_heading_);','  visitor->Trace(sandium_mixed_prose_paragraphs_);\n  visitor->Trace(sandium_timed_live_heading_);')
    s=once(s,'void Document::RejectSandiumTypographyConstrained(Element& element) {',
           'void Document::RejectSandiumTypographyConstrained(Element& element) {\n  sandium_mixed_prose_paragraphs_.erase(&element);')
    h=once(h,'  void RejectSandiumTypographyConstrained(Element&);',
           '''  void RejectSandiumTypographyConstrained(Element&);
  bool SandiumIsMixedProseParagraph(Element&) const;
  bool SandiumMixedProseText(const Text&) const;''')
    h=once(h,'  WeakMember<Element> sandium_timed_live_heading_;',
           '''  HeapHashMap<WeakMember<Element>, WeakMember<Element>>
      sandium_mixed_prose_paragraphs_;
  WeakMember<Element> sandium_timed_live_heading_;''')
    r=once(r,'''  if (sandium_typography &&
      SandiumMatchedAuthorSizingConstraint(collector.MatchedResult())) {''',
           '''  if ((sandium_typography || GetDocument().SandiumIsMixedProseParagraph(element)) &&
      SandiumMatchedAuthorSizingConstraint(collector.MatchedResult())) {''')
    r=once(r,'    collector.RemoveSandiumTypographyRule(sandium_typography);',
           '    if (sandium_typography)\n      collector.RemoveSandiumTypographyRule(sandium_typography);')
    return s,h,r

if __name__=='__main__':
    root=Path(sys.argv[1])
    targets=[root/path for path in (D,H,R)]
    if any(p.is_symlink() or not p.is_file() for p in targets):
        raise ValueError('Missing reviewed source')
    result=transform(*(p.read_text() for p in targets))
    for p,s in zip(targets,result):
        p.write_text(s)
