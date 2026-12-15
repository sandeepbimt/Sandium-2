"""Preserve compact native text when Sandium applies its automatic fallback."""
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
    path.write_bytes(transform(path.read_bytes().decode(),
                               doc.read_bytes().decode()).encode())
    print("SANDIUM_COMPACT_FONT_GUARD_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
