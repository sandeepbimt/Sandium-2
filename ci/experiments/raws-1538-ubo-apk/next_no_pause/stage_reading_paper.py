"""Normalize a flat semantic reading surface above the document canvas."""
from hashlib import sha256
from pathlib import Path
import sys

TARGET = Path("third_party/blink/renderer/core/paint/box_painter_base.cc")
BEFORE = "408bab464d4242258c93cc2072464f11d34e2927bf38589de45e8f5a4f9ff31d"
HELPER = """#if BUILDFLAG(IS_ANDROID)
constexpr bool SandiumIsPaperRgb(int r, int g, int b) {
  const int lo = std::min({r, g, b});
  const int hi = std::max({r, g, b});
  return lo >= 224 && hi - lo <= 32;
}

bool IsSandiumReadingPaper(const Document& document,
                          const ComputedStyle& style,
                          const Node* node,
                          const Color& color,
                          const FillLayer& layer,
                          const PhysicalRect& rect) {
  if (!style.ForceDark() || !node || !IsA<HTMLElement>(node) ||
      !To<HTMLElement>(*node).HasTagName(html_names::kMainTag) ||
      rect.Height() < LayoutUnit(320) || !color.IsOpaque() ||
      (color.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
       color.GetColorSpace() != Color::ColorSpace::kSRGB) ||
      !SandiumIsPaperRgb(color.Red(), color.Green(), color.Blue()) ||
      !sandium_brand::EligibleDocument(document)) {
    return false;
  }
  const auto& element = To<HTMLElement>(*node);
  if (element.IsInShadowTree() ||
      element.FastHasAttribute(html_names::kRoleAttr) ||
      element.FastHasAttribute(html_names::kContenteditableAttr) ||
      style.SandiumManualColorOverride() ||
      layer.GetType() != EFillLayerType::kBackground || layer.Next() ||
      layer.GetImage() || layer.Clip() != EFillBox::kBorder ||
      style.HasBorderRadius() || style.BorderShape() ||
      style.HasCurrentBackgroundColorAnimation() || style.HasTransform() ||
      style.HasNonInitialOpacity() || style.HasBlendMode() ||
      style.HasFilter() || style.HasBackdropFilter() ||
      style.HasMask() || style.HasClipPath()) {
    return false;
  }
  const auto* body = document.body();
  const auto* view = document.View();
  if (!body || !view || view->GetLayoutSize().width() <= 0)
    return false;
  const LayoutUnit width(view->GetLayoutSize().width());
  if (rect.Width() < width - width / 10 || rect.Width() > width + LayoutUnit(2))
    return false;
  // The main surface can sit inside a transparent layout wrapper. A second
  // colored, layered or manually overridden panel is not document paper.
  const Element* parent = element.parentElement();
  for (unsigned i = 0; i < 6 && parent && parent != body;
       ++i, parent = parent->parentElement()) {
    const auto* s = parent->GetComputedStyle();
    if (!s || sandium_brand::IsReadingOrFooterBoundary(*parent) ||
        s->SandiumManualColorOverride() || s->HasBackgroundImage() ||
        s->HasNonInitialOpacity() || s->HasTransform() || s->HasBlendMode() ||
        s->HasFilter() || s->HasBackdropFilter() || s->HasMask() ||
        s->HasClipPath() ||
        !s->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())
             .IsFullyTransparent()) {
      return false;
    }
  }
  const auto* body_style = parent == body ? body->GetComputedStyle() : nullptr;
  if (!body_style || body_style->HasBackgroundImage() ||
      body_style->SandiumManualColorOverride() || body_style->HasNonInitialOpacity() ||
      body_style->HasBlendMode() || body_style->HasFilter() ||
      body_style->HasBackdropFilter() || body_style->HasTransform() ||
      body_style->HasMask() || body_style->HasClipPath())
    return false;
  const Color base = body_style->VisitedDependentColorFast(
      GetCSSPropertyBackgroundColor());
  if (!base.IsOpaque() ||
      (base.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
       base.GetColorSpace() != Color::ColorSpace::kSRGB) ||
      !SandiumIsPaperRgb(base.Red(), base.Green(), base.Blue())) {
    return false;
  }
  return std::max({std::abs(color.Red() - base.Red()),
                   std::abs(color.Green() - base.Green()),
                   std::abs(color.Blue() - base.Blue())}) <= 8;
}
#endif

"""
BRANCH = """  if (fill_layer_info.should_paint_color &&
      !fill_layer_info.background_forced_to_white &&
      !paint_info.context.IsAutoDarkModePaused() &&
      IsSandiumReadingPaper(document_, style_, node_, color, bg_layer, rect)) {
    fill_layer_info.color = Color::FromRGB(16, 16, 16);
    fill_layer_info.sandium_panel_mapped = true;
  }
"""
HELPER_ANCHOR = "constexpr bool IsSandiumDarkPanelColor("
BRANCH_ANCHOR = "    fill_layer_info.sandium_panel_mapped = true;\n  }\n#endif"

def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Sandium reading paper anchor drift")
    return text.replace(before, after, 1)

def transform(source):
    if "IsSandiumReadingPaper(" in source:
        raise ValueError("Sandium reading paper already staged")
    source = once(source, '#include <algorithm>\n',
                  '#include <algorithm>\n#include <cstdlib>\n')
    source = once(source, '#if BUILDFLAG(IS_ANDROID)\n' + HELPER_ANCHOR,
                  HELPER + '#if BUILDFLAG(IS_ANDROID)\n' + HELPER_ANCHOR)
    return once(source, BRANCH_ANCHOR,
                BRANCH_ANCHOR.removesuffix('#endif') + BRANCH + '#endif')

def stage(root):
    target = Path(root) / TARGET
    if not target.is_file() or target.is_symlink():
        raise ValueError("Sandium reading paper must be a pinned source file")
    raw = target.read_bytes()
    if sha256(raw).hexdigest() != BEFORE:
        raise ValueError("Unexpected Blink reading paper preimage")
    target.write_bytes(transform(raw.decode("utf-8")).encode("utf-8"))
    print("SANDIUM_READING_PAPER_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
