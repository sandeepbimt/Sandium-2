"""Review-only Chromium 158 text-style hook. Requires Document role gate."""
from pathlib import Path
import sys

INC='#include "third_party/blink/renderer/core/css/resolver/style_resolver.h"'
HELPER=r'''
namespace {

const ComputedStyle* SandiumStyleForMixedProseText(Text& text,
                                                  const ComputedStyle* base) {
  // The paragraph's authored style and the control's style remain untouched.
  // LayoutTreeBuilderForText uses its existing anonymous inline style wrapper
  // when the text has different inherited metrics from its layout parent.
  if (!base || base->IsEnsuredInDisplayNone() ||
      base->HasPseudoElementStyle(kPseudoIdFirstLine) ||
      base->HasPseudoElementStyle(kPseudoIdFirstLetter) ||
      !text.GetDocument().SandiumMixedProseText(text))
    return base;

  ComputedStyleBuilder candidate(*base);
  FontBuilder font(&text.GetDocument());
  font.SetSize(FontDescription::Size(0, 16.0f, true));
  font.CreateFont(candidate, base);
  return candidate.TakeStyle();
}

}  // namespace

'''

def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError(f'Unexpected text layout anchor: {a[:85]}')
    return s.replace(a,b,1)

def transform(t):
    t=once(t, INC, '#include "third_party/blink/renderer/core/css/resolver/font_builder.h"\n'+INC)
    t=once(t,'void Text::AttachLayoutTree(AttachContext& context) {',
           HELPER+'void Text::AttachLayoutTree(AttachContext& context) {')
    t=once(t,'''      if (TextLayoutObjectIsNeeded(context, style)) {
        LayoutTreeBuilderForText(*this, context, style).CreateLayoutObject();''',
             '''      if (TextLayoutObjectIsNeeded(context, style)) {
        const auto* text_style = SandiumStyleForMixedProseText(*this, &style);
        LayoutTreeBuilderForText(*this, context, *text_style).CreateLayoutObject();''')
    t=once(t,'''    LayoutTreeBuilderForText(*this, context, style_parent->ComputedStyleRef())
        .CreateLayoutObject();''',
             '''    const auto* text_style = SandiumStyleForMixedProseText(
        *this, &style_parent->ComputedStyleRef());
    LayoutTreeBuilderForText(*this, context, *text_style).CreateLayoutObject();''')
    t=once(t,'''  const ComputedStyle* new_style =
      GetDocument().GetStyleResolver().StyleForText(this);''',
             '''  const ComputedStyle* new_style = SandiumStyleForMixedProseText(
      *this, GetDocument().GetStyleResolver().StyleForText(this));''')
    return t

if __name__=='__main__':
    src=Path(sys.argv[1])/'third_party/blink/renderer/core/dom'
    h=src/'document.h'
    if 'bool SandiumMixedProseText(const Text&) const;' not in h.read_text():
        raise ValueError('No reviewed Document eligibility gate; refusing to patch text layout')
    t=src/'text.cc'
    t.write_text(transform(t.read_text()))
