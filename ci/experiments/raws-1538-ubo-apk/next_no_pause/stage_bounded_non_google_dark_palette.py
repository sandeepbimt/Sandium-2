"""Source-pinned non-Google neutral text and flat structural fills after #1752."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("third_party/blink/renderer/core/paint")
BOX = BASE / "box_painter_base.cc"
TEXT = BASE / "text_painter.cc"
HEADER = BASE / "text_painter.h"
FRAGMENT = BASE / "text_fragment_painter.cc"
PRE = {BOX: "9e37362f99f99a71807d3c12bcb57205efeee54d1bf10e2149c72796136b5088", TEXT: "06ccbdcce42160f20a1cac0906f5b0f53842243b5c41e387843ce36fadbb42c2",
       HEADER: "37fee3787968e4e92fb5d37de1d6a670998728bd0917bf1f19508507ebf209f9", FRAGMENT: "3eefff78c7187ba7851d522d8022e0324e131bbd6f3a8e9c63f796883c18a5cf"}
POST = {BOX: "4947aa560255b7ccad5acc5a151de8718ea7d66b6310c029d1f6847ffe8ffe55", TEXT: "1f16d30aa0f1d8ce30babb3b5e7e8b5988c0b145f7c5caacaab9cf89c240269b",
        HEADER: "e4dad4a07dea5308e665034f9c7fc9e0d51065bfaa09ef6d7426e58795e76fc8", FRAGMENT: "3fd137c8ad2efa59085e0132675ada63285e60a72081fd69e66ea8a3ca80294f"}

HELPER = "#if BUILDFLAG(IS_ANDROID)\n// Keep the generic palette out of Google-family documents. This is a\n// fail-closed exclusion, not authorization to style Google Search.\nbool IsSandiumGenericPaletteDocument(const Document& document) {\n  const auto& url = document.Url();\n  if (!(url.ProtocolIs(\"https\") || url.ProtocolIs(\"http\")))\n    return false;\n  const auto host = url.Host();\n  return !host.starts_with(\"google.\") &&\n         !host.contains(\".google.\");\n}\n\nbool IsSandiumSrgbColor(const Color& color) {\n  return color.IsOpaque() &&\n         (color.GetColorSpace() == Color::ColorSpace::kSRGBLegacy ||\n          color.GetColorSpace() == Color::ColorSpace::kSRGB);\n}\n\nbool IsSandiumPrimaryNeutralText(const Color& color) {\n  if (!IsSandiumSrgbColor(color))\n    return false;\n  const int lo = std::min({color.Red(), color.Green(), color.Blue()});\n  const int hi = std::max({color.Red(), color.Green(), color.Blue()});\n  return lo >= 232 && hi - lo <= 3;\n}\n\nbool HasSandiumConfidentCharcoalBackdrop(const LayoutObject& text) {\n  if (!text.IsText() || text.IsSVG())\n    return false;\n  constexpr unsigned kMaxPaletteAncestorHops = 6;\n  unsigned hops = 0;\n  for (const LayoutObject* owner = text.Parent();\n       owner && hops < kMaxPaletteAncestorHops; owner = owner->Parent(), ++hops) {\n    // Only read pre-existing layout style. Never update style or layout here.\n    if ((!owner->IsBox() && !owner->IsLayoutInline()) || owner->IsSVG() ||\n        owner->IsOutOfFlowPositioned() || owner->IsFloating()) {\n      return false;\n    }\n    const auto& style = owner->StyleRef();\n    if (style.HasBackgroundImage() || style.HasNonInitialOpacity() ||\n        style.HasBlendMode() || style.HasFilter() || style.HasBackdropFilter() ||\n        style.HasMask() || style.HasClipPath() || style.HasBorderRadius() ||\n        style.HasTransform() || style.SandiumManualColorOverride() ||\n        !style.IsOverflowVisibleAlongBothAxes()) {\n      return false;\n    }\n    const Color background =\n        style.VisitedDependentColorFast(GetCSSPropertyBackgroundColor());\n    if (background.IsFullyTransparent())\n      continue;\n    if (!owner->IsBox() || !IsSandiumSrgbColor(background))\n      return false;\n    const int lo =\n        std::min({background.Red(), background.Green(), background.Blue()});\n    const int hi =\n        std::max({background.Red(), background.Green(), background.Blue()});\n    return hi <= 44 && hi - lo <= 10;\n  }\n  return false;\n}\n\nbool ShouldUseSandiumOffWhite(const Document& document,\n                              const ComputedStyle& style,\n                              const PaintInfo& paint_info,\n                              const LayoutObject* layout_object) {\n  // Do not recolor auto-dark inversion, links, highlights, text effects,\n  // browser-owned documents, accessibility colors or Color Fixer sessions.\n  const auto* settings = document.GetSettings();\n  if (!layout_object || !settings || !settings->GetForceDarkModeEnabled() ||\n      style.ForceDark() || style.SandiumManualColorOverride() ||\n      style.InsideLink() != EInsideLink::kNotInsideLink ||\n      style.TextShadow() || style.TextStrokeWidth() > 0 ||\n      paint_info.phase != PaintPhase::kForeground ||\n      !document.IsInOutermostMainFrame() || document.IsInitialEmptyDocument() ||\n      !document.IsHTMLDocument() || document.IsImageDocument() ||\n      document.IsMediaDocument() || document.IsPluginDocument() ||\n      document.BeforePrintingOrPrinting() || document.InForcedColorsMode() ||\n      !IsSandiumGenericPaletteDocument(document) ||\n      SandiumElementColors::GetIfExists(const_cast<Document&>(document))) {\n    return false;\n  }\n  return HasSandiumConfidentCharcoalBackdrop(*layout_object);\n}\n#endif  // BUILDFLAG(IS_ANDROID)\n"
TEXT_PALETTE = "#if BUILDFLAG(IS_ANDROID)\n    if ((IsSandiumPrimaryNeutralText(text_style.current_color) ||\n         IsSandiumPrimaryNeutralText(text_style.fill_color)) &&\n        ShouldUseSandiumOffWhite(document, style, paint_info, layout_object)) {\n      const auto off_white = Color::FromRGB(0xde, 0xde, 0xde);\n      if (IsSandiumPrimaryNeutralText(text_style.current_color))\n        text_style.current_color = off_white;\n      if (IsSandiumPrimaryNeutralText(text_style.fill_color))\n        text_style.fill_color = off_white;\n    }\n#endif  // BUILDFLAG(IS_ANDROID)\n\n"
SURFACE = "    // The document's base remains #121212. In the generic palette, only a\n    // structural fill distinct from the body paint becomes a raised surface.\n    // Keep the #1752 paint behavior on Google-family hosts.\n    const auto host = document_.Url().Host();\n    const auto* body = document_.body();\n    const auto* body_style = body ? body->GetComputedStyle() : nullptr;\n    const bool is_generic_surface =\n        !host.starts_with(\"google.\") &&\n        !host.contains(\".google.\") && node_ != body && body_style &&\n        !body_style->HasBackgroundImage() &&\n        !body_style->SandiumManualColorOverride() &&\n        body_style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())\n            .IsOpaque() &&\n        color != body_style->VisitedDependentColorFast(\n                     GetCSSPropertyBackgroundColor());\n    const int level = is_generic_surface ? 0x1b : 0x12;\n    fill_layer_info.color = Color::FromRGB(level, level, level);"

def once(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError("Unexpected Dark Pages patch anchor: " + repr(anchor))
    return source.replace(anchor, replacement, 1)

def transform_box(source):
    source = once(source, "  if (!node || node->IsInShadowTree() || !IsA<HTMLElement>(node) ||",
                  "  if (!node || node->IsInShadowTree() || !IsA<HTMLElement>(node) ||\n"
                  "      style.SandiumManualColorOverride() ||")
    source = once(source, "    fill_layer_info.color = Color::FromRGB(18, 18, 18);", SURFACE)
    return source

def transform_text(source):
    anchor = '#include "base/auto_reset.h"'
    source = once(source, anchor, '#include <algorithm>\n\n' + anchor)
    anchor = '#include "cc/paint/paint_flags.h"'
    source = once(source, anchor, '#include "build/build_config.h"\n' + anchor)
    anchor = '#include "third_party/blink/renderer/core/layout/inline/fragment_item.h"'
    source = once(source, anchor,
                  '#include "third_party/blink/renderer/core/dom/document.h"\n'
                  '#include "third_party/blink/renderer/core/dom/sandium_element_colors.h"\n'
                  '#include "third_party/blink/renderer/core/frame/settings.h"\n' + anchor)
    anchor = "constexpr float kDecorationClipMaxDilation = 13;\n"
    source = once(source, anchor, anchor + "\n" + HELPER)
    source = once(source, "                                              const PaintInfo& paint_info) {\n  TextPaintStyle text_style;", "                                              const PaintInfo& paint_info,\n                                              const LayoutObject* layout_object) {\n  TextPaintStyle text_style;")
    anchor = "    // Adjust text color when printing with a white background.\n"
    return once(source, anchor, TEXT_PALETTE + anchor)

def transform_header(source):
    return once(source, "                                          const PaintInfo&);",
                "                                          const PaintInfo&,\n                                          const LayoutObject* = nullptr);")

def transform_fragment(source):
    return once(source, "      TextPainter::TextPaintingStyle(document, style, paint_info);",
                "      TextPainter::TextPaintingStyle(document, style, paint_info,\n                                     selection ? nullptr : layout_object);")

def stage(root):
    staged = {}
    for rel, transform in ((BOX, transform_box), (TEXT, transform_text),
                           (HEADER, transform_header), (FRAGMENT, transform_fragment)):
        p = Path(root) / rel
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"Expected regular reviewed paint file: {rel}")
        raw = p.read_bytes()
        if sha256(raw).hexdigest() != PRE[rel]:
            raise ValueError(f"Unexpected #1752 paint preimage: {rel}")
        data = transform(raw.decode("utf-8")).encode("utf-8")
        if sha256(data).hexdigest() != POST[rel]:
            raise ValueError(f"Unexpected frozen palette postimage: {rel}")
        staged[p] = data
    for p, data in staged.items():
        p.write_bytes(data)
    print("SANDIUM_BOUNDED_NON_GOOGLE_DARK_PALETTE_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
