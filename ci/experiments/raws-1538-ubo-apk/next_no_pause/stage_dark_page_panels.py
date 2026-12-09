"""Normalize only flat, full-viewport-width dark page surfaces at Blink paint."""
import hashlib
from pathlib import Path
import sys

DIR = Path("third_party/blink/renderer/core/paint")
SOURCE = DIR / "box_painter_base.cc"
HEADER = DIR / "box_painter_base.h"
PINS = {
    SOURCE: "37771279508cc472387c63146c08af3ea1261c3f6177d4ca7a421a54ff37eeca",
    HEADER: "1f68d709eb3222de6a9cd520acc64e5e5b089de18c3c29eaee7b219bae8e7980",
}
POST_PINS = {
    SOURCE: "9e37362f99f99a71807d3c12bcb57205efeee54d1bf10e2149c72796136b5088",
    HEADER: "c26b91254b9f2ad3fca3f8ccc270298deab73c2d070aa7a7d4c8fa51ca53949a",
}
HELPER = """#if BUILDFLAG(IS_ANDROID)
constexpr bool IsSandiumDarkPanelColor(int red, int green, int blue) {
  const int lo = std::min({red, green, blue});
  const int hi = std::max({red, green, blue});
  return lo >= 18 && hi <= 44 && hi - lo <= 10 && hi > 18;
}

// Google Search and similar pages paint the background of the results on
// ordinary document-width wrappers above the viewport canvas. Limit the
// additional pass to flat, low-chroma authored fills on structural boxes.
// Do not scan descendants or change authored styles, controls, or media.
bool ShouldPaintSandiumDarkPanel(const Document& document,
                                 const ComputedStyle& style,
                                 const Node* node,
                                 const Color& color,
                                 const FillLayer& layer,
                                 const PhysicalRect& rect) {
  if (!color.IsOpaque() || rect.Height() < LayoutUnit(64) ||
      (color.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
       color.GetColorSpace() != Color::ColorSpace::kSRGB) ||
      !IsSandiumDarkPanelColor(color.Red(), color.Green(), color.Blue())) {
    return false;
  }
  const auto* settings = document.GetSettings();
  if (!settings || !settings->GetForceDarkModeEnabled() ||
      !document.IsInOutermostMainFrame() || document.IsInitialEmptyDocument() ||
      !document.IsHTMLDocument() || document.IsImageDocument() ||
      document.IsMediaDocument() || document.IsPluginDocument() ||
      document.Printing() || document.InForcedColorsMode() ||
      !(document.Url().ProtocolIs("https") || document.Url().ProtocolIs("http"))) {
    return false;
  }
  if (!node || node->IsInShadowTree() || !IsA<HTMLElement>(node) ||
      layer.GetType() != EFillLayerType::kBackground || layer.Next() ||
      layer.GetImage() || layer.Clip() != EFillBox::kBorder ||
      style.HasBorderRadius() || style.BorderShape() ||
      style.HasCurrentBackgroundColorAnimation() || style.HasTransform() ||
      style.HasNonInitialOpacity() || style.HasBlendMode() ||
      style.HasFilter() || style.HasBackdropFilter() ||
      style.HasMask() || style.HasClipPath()) {
    return false;
  }
  const auto& box = To<HTMLElement>(*node);
  if (!(box.HasTagName(html_names::kBodyTag) ||
        box.HasTagName(html_names::kDivTag) ||
        box.HasTagName(html_names::kMainTag) ||
        box.HasTagName(html_names::kSectionTag)) ||
      box.FastHasAttribute(html_names::kRoleAttr) ||
      box.FastHasAttribute(html_names::kContenteditableAttr)) {
    return false;
  }
  const auto* view = document.View();
  if (!view || view->GetLayoutSize().width() <= 0)
    return false;
  const LayoutUnit width(view->GetLayoutSize().width());
  return rect.Width() >= width - LayoutUnit(2) &&
         rect.Width() <= width + LayoutUnit(2);
}
#endif

"""

def one(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected exact Blink paint anchor: " + repr(before))
    return text.replace(before, after, 1)

def patch_source(text):
    text = one(text, "#include <optional>", "#include <algorithm>\n#include <optional>")
    text = one(text, '#include "base/containers/adapters.h"',
               '#include "base/containers/adapters.h"\n#include "build/build_config.h"')
    text = one(text, '#include "third_party/blink/renderer/core/frame/local_frame.h"',
               '#include "third_party/blink/renderer/core/frame/local_frame.h"\n'
               '#include "third_party/blink/renderer/core/frame/local_frame_view.h"')
    text = one(text, '#include "third_party/blink/renderer/core/frame/settings.h"',
               '#include "third_party/blink/renderer/core/frame/settings.h"\n'
               '#include "third_party/blink/renderer/core/html/html_element.h"\n'
               '#include "third_party/blink/renderer/core/html_names.h"')
    text = one(text, "namespace {\n\n// TODO(crbug.com/682173)",
               "namespace {\n\n" + HELPER + "// TODO(crbug.com/682173)")
    old = """  const FillLayerInfo fill_layer_info =
      GetFillLayerInfo(color, bg_layer, bleed_avoidance,
                       paint_info.IsPaintingBackgroundInContentsSpace(),
                       paint_info.GetPaintFlags());"""
    text = one(text, old, old.replace("const FillLayerInfo", "FillLayerInfo") + """
#if BUILDFLAG(IS_ANDROID)
  if (fill_layer_info.should_paint_color &&
      !fill_layer_info.background_forced_to_white &&
      ShouldPaintSandiumDarkPanel(document_, style_, node_, color, bg_layer,
                                  rect)) {
    fill_layer_info.color = Color::FromRGB(18, 18, 18);
    fill_layer_info.sandium_panel_mapped = true;
  }
#endif""")
    for dest in ("color_border", "background_rect"):
        text = one(text, f"""          {dest}, info.color,
          PaintAutoDarkMode(style, DarkModeFilter::ElementRole::kBackground));""",
                   f"""          {dest}, info.color,
          info.sandium_panel_mapped
              ? AutoDarkMode::Disabled()
              : PaintAutoDarkMode(style, DarkModeFilter::ElementRole::kBackground));""")
    return text

def patch_header(text):
    return one(text, "    StyleImage* image;\n    Color color;",
               "    StyleImage* image;\n    Color color;\n    bool sandium_panel_mapped = false;")

def stage(root):
    staged = {}
    for rel, digest in PINS.items():
        f = root / rel
        if f.is_symlink() or not f.is_file():
            raise ValueError(f"Expected regular pinned Blink paint source: {rel}")
        data = f.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != digest:
            raise ValueError(f"Wrong pinned Blink paint source: {rel}: expected {digest}, got {actual}")
        patched = (patch_source if rel == SOURCE else patch_header)(
            data.decode("utf-8")).encode("utf-8")
        if hashlib.sha256(patched).hexdigest() != POST_PINS[rel]:
            raise ValueError(f"Unexpected pinned Blink paint postimage: {rel}")
        staged[f] = patched
    for f, data in staged.items():
        f.write_bytes(data)
    print("SANDIUM_DARK_PAGE_PANELS_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
