"""Preserve compact text and reading headings during the automatic fallback."""
from hashlib import sha256
from pathlib import Path
import sys

FONT = Path("third_party/blink/renderer/core/css/resolver/font_builder.cc")
CONVERTER = Path("third_party/blink/renderer/core/css/resolver/style_builder_converter.cc")
CONVERTER_SHA = "4724651fd87900923f3b75ca0118ee5d0856ef68544a2f67a316ff5b8fcab498"
DOCUMENT = Path("third_party/blink/renderer/core/dom/document.cc")
FONT_SHA = "ae85754a748fc199980e638a0ad4f38ad389a4d2576fef56dfcddc2a6696eee3"
FALLBACK = "html{ -webkit-text-size-adjust:90% !important;text-size-adjust:90% !important;}"
MANUAL = """    if (settings->RawSPageTextScalePercent() != 100 &&
        settings->GetTextSizeAdjustEnabled()) {
      css.Append("*{-webkit-text-size-adjust:");
      css.AppendNumber(settings->RawSPageTextScalePercent());
      css.Append("% !important;text-size-adjust:");
      css.AppendNumber(settings->RawSPageTextScalePercent());
      css.Append("% !important;}");
    }
"""
# Match reading landmarks, without granting a font exception to headings in
# controls, site chrome, secondary panels, or editable content.
_NON_READING = (
    ':where(nav,aside,footer,form,dialog,button,input,select,textarea,'
    '[role="navigation"],[role="complementary"],[role="banner"],'
    '[role="contentinfo"],[role="menu"],[role="dialog"],[role="button"],'
    '[contenteditable]:not([contenteditable="false"]))'
)
_HEADING = (
    ':where(main,article,[role="main"],[role="article"],[itemprop="articleBody"]) '
    ':is(h1,h2,[role="heading"][aria-level="1"],[role="heading"][aria-level="2"])'
    f':not({_NON_READING},{_NON_READING} *)'
)
READING_HEADINGS = (
    _HEADING
    + '{-webkit-text-size-adjust:100% !important;text-size-adjust:100% !important;}'
    + f'{_HEADING} {_NON_READING}'
    + '{-webkit-text-size-adjust:90% !important;text-size-adjust:90% !important;}'
)
# Opt in only real editorial card text. Repeated title/description semantics,
# linked article headings, and headline/summary field names cover different
# page structures; these are not host rules. Keep metadata and controls out.
_CARD_TEXT_EXCLUSION = (
    ':not(' + _NON_READING + ', ' + _NON_READING + ' *, '
    'body > header, body > header *, [itemprop="articleBody"], [itemprop="articleBody"] *, '
    'time, time *, cite, cite *, small, small *, figcaption, figcaption *, '
    '[rel="author"], [rel="author"] *, .byline, .byline *, .by-line, .by-line *, '
    '.badge, .badge *, sup, sup *, sub, sub *, [aria-hidden="true"], [aria-hidden="true"] *)'
)
_STORY_LINK = 'a[href]:not([href^="#"],[href^="javascript:" i],[href^="mailto:" i],[href^="tel:" i])'
_LINKED_HEADING = (
    ':is(h1,h2,h3,h4,[role="heading"]):is(:has(> ' + _STORY_LINK + '), '
    + _STORY_LINK + ' *)'
)
_CARD_TITLE = (
    ':is(' + _LINKED_HEADING + ', '
    ':is(h2,h3,h4,[role="heading"]):is([class*="card-headline" i],'
    '[data-testid*="card-headline" i]), '
    ':is(a[href],h2,h3,h4,span)[data-testid*="TitleLink" i])'
)
_SUMMARY_TOKEN = (
    ':is(.sub-text,.standfirst,.excerpt,[itemprop="description"],'
    '[class*="card-excerpt" i],[class*="card-description" i],'
    '[class*="card__excerpt" i],[class*="card__description" i],'
    '[class*="card__text" i],[data-testid*="description" i],'
    '[data-testid*="summary" i])'
)
_CARD_SUMMARY = (
    ':is(:is(h1,h2,h3,h4):has(> ' + _STORY_LINK + ')'
    ' + :is(p,' + _SUMMARY_TOKEN + '),'
    ':is(article,li,[role="listitem"],div):has(> '
    ':is(a[href][data-testid*="TitleLink" i],'
    'a[href]:has(> :is(h2,h3,h4)),'
    '[data-testid*="card-headline" i],'
    ':is(h2,h3,h4):has(> a[href]))) > ' + _SUMMARY_TOKEN + ','
    ':is(article,li,[role="listitem"],div):has(> '
    '[data-testid*="TitleLink" i]) > p,'
    ':is(li,[role="listitem"]):has(a[data-testid*="TitleLink" i]) p,'
    ':is(article,[data-testid*="card" i],[class*="article-card" i]) '
    ':is(p' + _SUMMARY_TOKEN + ',div' + _SUMMARY_TOKEN + '))'
)

def _story_rule(selector, marker):
    matched = selector + _CARD_TEXT_EXCLUSION
    inline = ':is(a[href],span,em,strong,b,i)'
    inherited_match = matched + ' ' + inline + _CARD_TEXT_EXCLUSION
    return (
        f'{matched},{inherited_match}'
        f'{{-webkit-text-size-adjust:{marker}% !important;'
        f'text-size-adjust:{marker}% !important;}}'
        f':is({matched},{inherited_match}) > :is(:not({inline}),:not({_CARD_TEXT_EXCLUSION}))'
        '{-webkit-text-size-adjust:90% !important;text-size-adjust:90% !important;}'
    )

# Exact binary fractions shared with FontBuilder. Scope them to the mobile
# default auto stylesheet; FontBuilder turns them into floors, not multipliers.
STORY_CARDS = ('@media (max-width: 650px){'
               + _story_rule(_CARD_TITLE, "100.390625")
               + _story_rule(_CARD_SUMMARY, "100.78125") + '}')

AUTO_END = 'text-size-adjust:inherit !important;}})sandium");\n    }'
HEADING_RULE = (
    '\n      if (settings->RawSPageTextScalePercent() == 100) {\n'
    '        css.Append(R"sandium(@media screen and (forced-colors: none){'
    + READING_HEADINGS + STORY_CARDS + '})sandium");\n'
    '      }'
)

def preserve_reading_headings(document):
    if document.count(AUTO_END) != 1 or READING_HEADINGS in document:
        raise ValueError("Unexpected reading-heading fallback anchor")
    sheet, end = AUTO_END.rsplit("\n", 1)
    return document.replace(AUTO_END, sheet + HEADING_RULE + "\n" + end, 1)

ANCHOR = "float FontBuilder::GetComputedSizeFromSpecifiedSize("
TUNE = "      zoom_factor *= builder.GetTextSizeAdjust().Multiplier();"
POLICY = """constexpr float SandiumCompactFontScale(float size, float multiplier) {
  // Do not enlarge a site's chosen font size. For larger text, keep the
  // automatic reduction only as far as the 15 CSS pixel reading target.
  if (!(size > 0.0f))
    return multiplier;
  if (size <= 15.0f)
    return 1.0f;
  const float floor = 15.0f / size;
  return floor > multiplier ? floor : multiplier;
}

constexpr float SandiumStoryFontScale(float size, float minimum) {
  // Respect intentionally tiny labels and invisible text even inside a card.
  // Preserve native large headings and font hierarchy; never scale up past
  // the floor. Only card-owned text is opted in by the user stylesheet.
  if (!(size >= 12.0f))
    return SandiumCompactFontScale(size, 0.90f);
  return size < minimum ? minimum / size : 1.0f;
}
"""
REPLACEMENT = """      float multiplier = builder.GetTextSizeAdjust().Multiplier();
      // Manual text scaling and accessibility zoom retain normal behavior.
      // Native 20/15 article styles use a 100% text-size adjustment.
      if (settings->SandiumAutoTypography() &&
          settings->RawSPageTextScalePercent() == 100 &&
          document_->GetFrame() && document_->GetFrame()->IsMainFrame() &&
          !document_->Printing() && !document_->InForcedColorsMode()) {
        if (multiplier == 1.00390625f) {
          multiplier = SandiumStoryFontScale(specified_size, 16.0f);
        } else if (multiplier == 1.0078125f) {
          multiplier = SandiumStoryFontScale(specified_size, 15.0f);
        } else if (multiplier == 0.90f) {
          multiplier = SandiumCompactFontScale(specified_size, multiplier);
        }
      }
      zoom_factor *= multiplier;"""

def transform(source, document):
    if sha256(source.encode()).hexdigest() != FONT_SHA:
        raise ValueError("Unexpected FontBuilder preimage")
    if document.count(FALLBACK) != 1 or document.count(MANUAL) != 1:
        raise ValueError("Expected the reviewed automatic and manual scale stages")
    if source.count(ANCHOR) != 1 or source.count(TUNE) != 1:
        raise ValueError("Unexpected font size calculation anchors")
    return source.replace(ANCHOR, "namespace {\n" + POLICY +
                          "}  // namespace\n\n" + ANCHOR, 1).replace(TUNE, REPLACEMENT, 1)

CONVERTER_ANCHOR = "      multiplier *= state.StyleBuilder().GetTextSizeAdjust().Multiplier();"
CONVERTER_REPLACEMENT = """      float text_adjust = state.StyleBuilder().GetTextSizeAdjust().Multiplier();
      // The story-card markers are font floors, not line-height scaling.
      // Unitless/percentage heights still follow the computed font normally.
      if ((text_adjust == 1.00390625f || text_adjust == 1.0078125f) &&
          settings->SandiumAutoTypography() &&
          settings->RawSPageTextScalePercent() == 100 &&
          state.GetDocument().GetFrame() &&
          state.GetDocument().GetFrame()->IsMainFrame() &&
          !state.GetDocument().Printing() &&
          !state.GetDocument().InForcedColorsMode()) {
        text_adjust = 1.0f;
      }
      multiplier *= text_adjust;"""

def preserve_story_line_spacing(source):
    if (sha256(source.encode()).hexdigest() != CONVERTER_SHA or
            source.count(CONVERTER_ANCHOR) != 1):
        raise ValueError("Unexpected explicit line-height conversion preimage")
    return source.replace(CONVERTER_ANCHOR, CONVERTER_REPLACEMENT, 1)

def stage(root):
    path, doc, converter = root / FONT, root / DOCUMENT, root / CONVERTER
    if any(p.is_symlink() or not p.is_file() for p in (path, doc, converter)):
        raise ValueError("Missing exact Blink stage inputs")
    original = doc.read_bytes().decode()
    guarded = transform(path.read_bytes().decode(), original)
    heading_policy = preserve_reading_headings(original)
    spacing = preserve_story_line_spacing(converter.read_bytes().decode())
    path.write_bytes(guarded.encode())
    doc.write_bytes(heading_policy.encode())
    converter.write_bytes(spacing.encode())
    print("SANDIUM_COMPACT_FONT_GUARD_STAGED", flush=True)
    print("SANDIUM_READING_HEADINGS_NATIVE_SCALE_STAGED", flush=True)
    print("SANDIUM_STORY_CARD_MINIMUM_STAGED", flush=True)
    print("SANDIUM_STORY_CARD_LINE_SPACING_PRESERVED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
