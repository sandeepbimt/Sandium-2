"""Soften near-white ForceDark output only on qualified plain text."""
from pathlib import Path
import sys
from stage_fixed_logo_color_filter import exact_stage, once

BASE = "third_party/blink/renderer/core/paint/"
TEXT = BASE + "text_painter.cc"
HEADER = BASE + "text_paint_style.h"
PRE = {
    TEXT: "85e534968164e047688606fabfb2301bb7f401214ff4ee2c06bd43291e10b358",
    HEADER: "c522027ab8ff780ddaae1dbb0f96040e3388d0e569e27704a52a5cbd0a2c7841",
}
POST = {'third_party/blink/renderer/core/paint/text_painter.cc': '547980a226711c20f54b5f8868a9514dd85ee787d90347afb6fc038392e54863', 'third_party/blink/renderer/core/paint/text_paint_style.h': 'acb967224ea66a87582b2d498957ba63f0be0360f8f9f74dcb874c241d570931'}

def text(s):
    anchor = '#include "third_party/blink/renderer/platform/graphics/draw_looper_builder.h"\n'
    s = once(s, anchor, '#include "third_party/blink/renderer/platform/graphics/dark_mode_filter.h"\n' + anchor)
    anchor = "bool HasSandiumConfidentCharcoalBackdrop(const LayoutObject& text) {"
    s = once(s, anchor, "bool HasSandiumConfidentCharcoalBackdrop(const LayoutObject& text,\n"
                        "                                         bool forced) {")
    anchor = "    return hi <= 44 && hi - lo <= 10;"
    s = once(s, anchor, "    return hi - lo <= 10 &&\n"
                        "           (hi <= 44 || (forced && lo >= 235 && style.ForceDark()));")
    s = once(s, "      style.ForceDark() || style.SandiumManualColorOverride() ||",
                "      style.SandiumManualColorOverride() ||")
    s = once(s, "  return HasSandiumConfidentCharcoalBackdrop(*layout_object);",
                "  return HasSandiumConfidentCharcoalBackdrop(*layout_object, style.ForceDark());")
    s = once(s, "    if ((IsSandiumPrimaryNeutralText(text_style.current_color) ||",
                """    if (style.ForceDark()) {
      text_style.sandium_soften_forced_text =
          IsSandiumSrgbColor(text_style.fill_color) &&
          ShouldUseSandiumOffWhite(document, style, paint_info, layout_object);
    } else if ((IsSandiumPrimaryNeutralText(text_style.current_color) ||""")
    anchor = '''    graphics_context_.DrawText(font_, fragment_paint_info,
                               gfx::PointF(text_origin_), node_id,
                               auto_dark_mode);
  }

  if (!emphasis_mark_.empty()) {'''
    return once(s, anchor, '''    AutoDarkMode draw_dark_mode = auto_dark_mode;
#if BUILDFLAG(IS_ANDROID)
    bool softened = false;
    if (text_style.sandium_soften_forced_text && auto_dark_mode.enabled &&
        auto_dark_mode.role == DarkModeFilter::ElementRole::kForeground &&
        !graphics_context_.IsAutoDarkModePaused() &&
        graphics_context_.TextDrawingMode() == kTextModeFill &&
        emphasis_mark_.empty() && !text_style.shadow &&
        shadow_mode != ShadowMode::kShadowsOnly) {
      const auto result = graphics_context_.GetDarkModeFilter()->InvertColorIfNeeded(
          text_style.fill_color.toSkColor4f(), auto_dark_mode.role,
          SkColor4f::FromColor(auto_dark_mode.contrast_color));
      if (IsSandiumPrimaryNeutralText(Color::FromSkColor4f(result))) {
        graphics_context_.SetFillColor(Color::FromRGB(0xde, 0xde, 0xde));
        draw_dark_mode.enabled = false;
        softened = true;
      }
    }
#endif
    graphics_context_.DrawText(font_, fragment_paint_info,
                               gfx::PointF(text_origin_), node_id,
                               draw_dark_mode);
#if BUILDFLAG(IS_ANDROID)
    if (softened)
      graphics_context_.SetFillColor(text_style.fill_color);
#endif
  }

  if (!emphasis_mark_.empty()) {''')

def header(s):
    anchor = "  EPaintOrder paint_order;\n"
    s = once(s, anchor, anchor + "  bool sandium_soften_forced_text = false;\n")
    return once(s, "           paint_order == other.paint_order;",
                "           paint_order == other.paint_order &&\n"
                "           sandium_soften_forced_text == other.sandium_soften_forced_text;")

if __name__ == "__main__":
    exact_stage(Path(sys.argv[1]), {TEXT: text, HEADER: header}, PRE, POST)
    print("SANDIUM_FORCED_TEXT_SOFTENING_STAGED", flush=True)
