"""Preserve compact text and reading headings during the automatic fallback."""
from hashlib import sha256
from pathlib import Path
import sys

FONT = Path("third_party/blink/renderer/core/css/resolver/font_builder.cc")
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
AUTO_END = 'text-size-adjust:inherit !important;}})sandium");\n    }'
HEADING_RULE = (
    '\n      if (settings->RawSPageTextScalePercent() == 100) {\n'
    '        css.Append(R"sandium(@media screen and (forced-colors: none){'
    + READING_HEADINGS + '})sandium");\n'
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
"""
REPLACEMENT = """      float multiplier = builder.GetTextSizeAdjust().Multiplier();
      // Manual text scaling and accessibility zoom retain normal behavior.
      // Native 20/15 article styles use a 100% text-size adjustment.
      if (multiplier == 0.90f && settings->SandiumAutoTypography() &&
          settings->RawSPageTextScalePercent() == 100 &&
          document_->GetFrame() && document_->GetFrame()->IsMainFrame() &&
          !document_->Printing() && !document_->InForcedColorsMode()) {
        multiplier = SandiumCompactFontScale(specified_size, multiplier);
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

def stage(root):
    path, doc = root / FONT, root / DOCUMENT
    if any(p.is_symlink() or not p.is_file() for p in (path, doc)):
        raise ValueError("Missing exact Blink stage inputs")
    original = doc.read_bytes().decode()
    guarded = transform(path.read_bytes().decode(), original)
    heading_policy = preserve_reading_headings(original)
    path.write_bytes(guarded.encode())
    doc.write_bytes(heading_policy.encode())
    print("SANDIUM_COMPACT_FONT_GUARD_STAGED", flush=True)
    print("SANDIUM_READING_HEADINGS_NATIVE_SCALE_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
