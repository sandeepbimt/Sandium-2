"""Stage Muted Silver text, base surfaces and semantic reading paper together."""
from hashlib import sha256
from pathlib import Path
import sys

PREFIX = Path("third_party/blink/renderer/core/paint")
EDITS = {
    PREFIX / "text_painter.cc": (
        "547980a226711c20f54b5f8868a9514dd85ee787d90347afb6fc038392e54863",
        [
            ("const auto off_white = Color::FromRGB(0xde, 0xde, 0xde);",
             "const auto off_white = Color::FromRGB(0xc2, 0xc2, 0xc2);"),
            ("graphics_context_.SetFillColor(Color::FromRGB(0xde, 0xde, 0xde));",
             "graphics_context_.SetFillColor(Color::FromRGB(0xc2, 0xc2, 0xc2));"),
        ],
    ),
    PREFIX / "box_painter_base.cc": (
        "408bab464d4242258c93cc2072464f11d34e2927bf38589de45e8f5a4f9ff31d",
        [
            ('    const bool is_generic_surface =\n'
             '        !host.starts_with("google.") &&\n'
             '        !host.contains(".google.") && node_ != body && body_style &&',
             '    const bool google_family =\n'
             '        host.starts_with("google.") || host.contains(".google.");\n'
             '    const bool is_generic_surface =\n'
             '        !google_family && node_ != body && body_style &&'),
            ('const int level = is_generic_surface ? 0x1b : 0x12;',
             'const int level = google_family ? 0x12 : (is_generic_surface ? 0x18 : 0x10);'),
        ],
    ),
}

def transform(source, edits):
    for old, new in edits:
        if source.count(old) != 1 or new in source:
            raise ValueError("Unexpected Muted Silver anchor: " + repr(old))
        source = source.replace(old, new, 1)
    return source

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

def transform_reading_paper(source):
    if "IsSandiumReadingPaper(" in source:
        raise ValueError("Sandium reading paper already staged")
    source = once(source, '#include <algorithm>\n',
                  '#include <algorithm>\n#include <cstdlib>\n')
    source = once(source, '#if BUILDFLAG(IS_ANDROID)\n' + HELPER_ANCHOR,
                  HELPER + '#if BUILDFLAG(IS_ANDROID)\n' + HELPER_ANCHOR)
    return once(source, BRANCH_ANCHOR,
                BRANCH_ANCHOR.removesuffix('#endif') + BRANCH + '#endif')


def stage(root):
    staged = {}
    for rel, (pin, edits) in EDITS.items():
        target = root / rel
        if target.is_symlink() or not target.is_file():
            raise ValueError("Expected regular reviewed paint source: " + str(rel))
        raw = target.read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("Unexpected #1776 final paint input: " + str(rel))
        source = transform(raw.decode("utf-8"), edits)
        # Both box changes share the same verified original bytes. Prepare all
        # outputs before writing either box or text; no stale second-stage pin.
        if rel == PREFIX / "box_painter_base.cc":
            source = transform_reading_paper(source)
        staged[target] = source.encode("utf-8")
    for target, data in staged.items():
        target.write_bytes(data)
    print("SANDIUM_MUTED_SILVER_PAINT_PATHS_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
