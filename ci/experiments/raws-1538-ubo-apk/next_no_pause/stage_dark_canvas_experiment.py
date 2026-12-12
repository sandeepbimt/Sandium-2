"""Apply only the evaluated primary-canvas Dark Pages experiment."""
from hashlib import sha256
from pathlib import Path
import sys

PATH = Path("third_party/blink/renderer/core/paint/view_painter.cc")
BEFORE = "ef647e9b6cf23c8fa002fa9b97312f5037e0b07f1741b9cb874717eee5ba7d41"
ANCHOR = """  if (combined_background_color != frame_view.BaseBackgroundColor())
    context.GetPaintController().SetFirstPainted();"""
GUARD = """#if BUILDFLAG(IS_ANDROID)
  // Normalize only a flat document canvas; no dependence on late DOM
  // classification. Leave foreground, layers and accent surfaces alone.
  const auto* settings = document.GetSettings();
  if (settings && settings->GetForceDarkModeEnabled() &&
      document.IsInOutermostMainFrame() && !document.IsInitialEmptyDocument() &&
      (document.IsHTMLDocument() || document.IsXHTMLDocument()) &&
      !document.IsMediaDocument() && !document.IsImageDocument() &&
      !document.IsPluginDocument() && !document.Printing() &&
      !document.InForcedColorsMode() &&
      (document.Url().ProtocolIs("https") || document.Url().ProtocolIs("http")) &&
      !context.IsAutoDarkModePaused() &&
      !style.SandiumManualColorOverride() &&
      !painted_separate_backdrop &&
      !painted_separate_effect && !should_draw_background_in_separate_buffer &&
      !background_layers.AnyLayerHasImage() &&
      root_element_background_color.IsOpaque() &&
      (root_element_background_color.GetColorSpace() ==
           Color::ColorSpace::kSRGBLegacy ||
       root_element_background_color.GetColorSpace() == Color::ColorSpace::kSRGB)) {
    const int red = root_element_background_color.Red();
    const int green = root_element_background_color.Green();
    const int blue = root_element_background_color.Blue();
    const int min_channel = std::min({red, green, blue});
    const int max_channel = std::max({red, green, blue});
    const auto host = document.Url().Host();
    const bool google =
        host.starts_with("google.") || host.contains(".google.");
    const bool authored_dark = !style.ForceDark() &&
        min_channel >= 18 && max_channel <= 48 &&
        max_channel - min_channel <= 10;
    const bool cool_authored_paper = !style.ForceDark() && !google &&
        red <= 28 && green <= 38 && blue <= 64 &&
        blue >= green + 10 && blue >= red + 14;
    const bool converted_paper = style.ForceDark() && !google &&
        min_channel >= 224 && max_channel - min_channel <= 32;
    if (authored_dark || cool_authored_paper || converted_paper) {
      const int level = google ? 18 : 16;
      combined_background_color = Color::FromRGB(level, level, level);
      auto_dark_mode = AutoDarkMode::Disabled();
    }
  }
#endif

"""

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected exact Blink canvas anchor: " + repr(old))
    return text.replace(old, new, 1)


def transform(text):
    if sha256(text.encode()).hexdigest() != BEFORE:
        raise ValueError("Wrong pinned Blink view_painter.cc preimage")
    first_include = '#include "third_party/blink/renderer/core/paint/view_painter.h"'
    text = once(text, first_include, first_include + "\n\n#include <algorithm>")
    header = '#include "base/containers/adapters.h"'
    text = once(text, header, header + '\n#include "build/build_config.h"')
    return once(text, ANCHOR, GUARD + ANCHOR)


def stage(root):
    target = Path(root) / PATH
    if target.is_symlink() or not target.is_file():
        raise ValueError("Unexpected Blink canvas source path")
    target.write_text(transform(target.read_text()))
    print("SANDIUM_ANDROID_DARK_CANVAS_EXPERIMENT_STAGED", flush=True)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
