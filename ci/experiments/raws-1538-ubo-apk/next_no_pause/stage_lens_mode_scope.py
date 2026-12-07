"""Keep compact Lens palette corrections within their intended page mode."""
from pathlib import Path
from difflib import unified_diff
import sys

HERE=Path(__file__).resolve().parent
BLINK="third_party/blink/renderer/core/dom/sandium_element_colors.cc"
PALETTE = """bool LensPaletteMatchesPage(uint32_t rgb, bool dark_page) {
  // These are the compact Lens editor presets. Existing stored values use
  // the same palette, so no migration, reset, or site-specific exception.
  if (rgb == 0xf4f0e8u) return dark_page;
  if (rgb == 0x41464eu) return !dark_page;
  // Keep the behavior of older explicit custom colors.
  return true;
}
"""
CANVAS = """template <typename Style>
std::optional<bool> LensSolidCanvasDark(const Style& style) {
  // The generated style accessors are protected. Blink's existing helper
  // reads the unvisited property from a computed style or its builder.
  const auto background = ColorPropertyFunctions::GetUnvisitedColor(
      GetCSSPropertyBackgroundColor(), style);
  if (!background.has_value() || !background.value().IsAbsoluteColor())
    return std::nullopt;
  const Color color = background.value().GetColor();
  if (color.Alpha() < 0.85f) return std::nullopt;
  auto linear = [](int channel) {
    const double srgb = channel / 255.0;
    return srgb <= 0.04045 ? srgb / 12.92
                           : std::pow((srgb + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * linear(color.Red()) + 0.7152 * linear(color.Green()) +
             0.0722 * linear(color.Blue()) < 0.25;
}

bool LensPageLooksDark(const Element& element,
                       const ComputedStyleBuilder& builder,
                       bool force_dark) {
  if (force_dark) return true;
  const Document& document = element.GetDocument();
  // Match the picker's precedence: authored opaque body/root beats system
  // color scheme. Read style already available; never request layout here.
  const Element* canvases[] = {document.body(), document.documentElement()};
  for (const Element* canvas : canvases) {
    if (!canvas) continue;
    if (canvas == &element) {
      if (auto dark = LensSolidCanvasDark(builder)) return *dark;
    } else if (const auto* style = canvas->GetComputedStyle();
               style && !style->SandiumManualColorOverride()) {
      if (auto dark = LensSolidCanvasDark(*style)) return *dark;
    }
  }
  return builder.UsedColorScheme() == mojom::blink::ColorScheme::kDark;
}
"""

def one(s,a,b):
    if s.count(a)!=1: raise ValueError(f"Expected one Blink anchor: {a[:100]}")
    return s.replace(a,b,1)

def transform(s):
    s=one(s,"#include <utility>","#include <cmath>\n#include <utility>")
    anchor = '#include "base/functional/callback.h"'
    s=one(s, anchor, anchor + '\n'
        '#include "third_party/blink/renderer/core/animation/color_property_functions.h"\n'
        '#include "third_party/blink/renderer/core/css/properties/longhands.h"')
    s=one(s,'#include "third_party/blink/renderer/core/html_names.h"',
            '#include "third_party/blink/renderer/core/html/html_element.h"\n'
            '#include "third_party/blink/renderer/core/html_names.h"')
    s=one(s,"namespace {\n","namespace {\n"+PALETTE+"\n"+CANVAS+"\n")
    s=one(s,"""    if (entry->element == &element) {
      has_surface_override |= ApplyEntry(*entry, builder, force_dark);
      if (entry->MayApply(2, force_dark)) artwork = entry->image_foreground;
    }""","""    if (entry->element == &element) {
      // Scope matching is computed before adding any of Sandium's own paint.
      const bool dark_page = LensPageLooksDark(element, builder, force_dark);
      has_surface_override |= ApplyEntry(*entry, builder, force_dark);
      if (entry->image_foreground && entry->MayApply(2, force_dark) &&
          LensPaletteMatchesPage(*entry->image_foreground, dark_page)) {
        artwork = entry->image_foreground;
      }
    }""")
    # Pass the detected page mode to the two surface properties. Preview
    # remains an explicit live action, while saved paints are mode-scoped.
    s=one(s,"""                                      bool force_dark) {
  auto color""","""                                      bool force_dark,
                                      std::optional<bool> dark_page) {
  auto color""")
    s=one(s,"""  const bool foreground = entry.foreground && entry.MayApply(0, force_dark);
  const bool background = entry.background && entry.MayApply(1, force_dark);""","""  const bool foreground = entry.foreground && entry.MayApply(0, force_dark) &&
      (!dark_page || LensPaletteMatchesPage(*entry.foreground, *dark_page));
  const bool background = entry.background && entry.MayApply(1, force_dark) &&
      (!dark_page || LensPaletteMatchesPage(*entry.background, *dark_page));""")
    s=one(s,"      has_surface_override |= ApplyEntry(*entry, builder, force_dark);",
            "      has_surface_override |= ApplyEntry(*entry, builder, force_dark, dark_page);")
    s=one(s,"    has_surface_override |= ApplyEntry(*entry, builder, force_dark);",
            "    has_surface_override |= ApplyEntry(*entry, builder, force_dark, std::nullopt);")
    return s

def header(s):
    return one(s,"  static bool ApplyEntry(const Entry&, ComputedStyleBuilder&, bool force_dark);",
                 """  static bool ApplyEntry(const Entry&, ComputedStyleBuilder&, bool force_dark,
                         std::optional<bool> dark_page);""")

if __name__ == "__main__":
    h=BLINK[:-2]+"h"
    if len(sys.argv)==1:
        diff=[]
        for path, fn in ((BLINK,transform),(h,header)):
            src=(HERE/"upstream"/Path(path).name).read_text()
            diff.extend(unified_diff(src.splitlines(True),fn(src).splitlines(True),"a/"+path,"b/"+path))
        (HERE/"lens-mode-scope-reference.patch").write_text("".join(diff))
    else:
        root=Path(sys.argv[1])
        files={root/p:fn((root/p).read_text()) for p,fn in ((BLINK,transform),(h,header))}
        for file, data in files.items(): file.write_text(data)
