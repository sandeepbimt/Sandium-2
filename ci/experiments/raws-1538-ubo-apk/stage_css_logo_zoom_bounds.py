"""Make the painted-logo size policy use the same CSS pixels as the picker."""
from hashlib import sha256
from pathlib import Path

from stage_background_logo_artwork import PAINTER, once

BEFORE = "3157a6219e22521e1df4d7df5a1380452af59a9f7be3f664deeadd7468f03064"
AFTER = "37771279508cc472387c63146c08af3ea1261c3f6177d4ca7a421a54ff37eeca"
OLD = """  // CSS artwork carries the same non-inherited paint bit as HTML img.
  // An explicitly corrected leaf link may spend one bounded image layer.
  unsigned sandium_logo_tint = 0;
  if (style_.SandiumImageForeground() &&
      &bg_layer == &style_.BackgroundLayers() &&
      fill_layer_info.should_paint_image && !fill_layer_info.is_printing &&
      !bg_paint_context.CellUsingContainerBackground() &&
      rect.Width() <= LayoutUnit(640) && rect.Height() <= LayoutUnit(128)) {"""
NEW = """  // The picker caps artwork owners using getBoundingClientRect() in CSS
  // pixels. This paint rect includes effective layout zoom, including device
  // scale; comparing it directly would silently reject high-density screens.
  unsigned sandium_logo_tint = 0;
  if (style_.SandiumImageForeground() &&
      &bg_layer == &style_.BackgroundLayers() &&
      fill_layer_info.should_paint_image && !fill_layer_info.is_printing &&
      !bg_paint_context.CellUsingContainerBackground() &&
      AdjustForAbsoluteZoom::AdjustLayoutUnit(rect.Width(), style_) <=
          LayoutUnit(640) &&
      AdjustForAbsoluteZoom::AdjustLayoutUnit(rect.Height(), style_) <=
          LayoutUnit(128)) {"""


def transform(source: str) -> str:
    include = '#include "third_party/blink/renderer/core/dom/element.h"\n'
    source = once(source, include, include +
                  '#include "third_party/blink/renderer/core/layout/adjust_for_absolute_zoom.h"\n')
    source = once(source, OLD, NEW)
    # The painter still rasterizes at device resolution. Confine the temporary
    # alpha-preserving layer to the actual drawn image, not the whole canvas.
    source = once(source, """    if (tint) {
      context.BeginLayer(cc::ColorFilter::MakeBlend(""",
        """    GraphicsContextStateSaver artwork_clip(context, false);
    if (tint) {
      artwork_clip.Save();
      context.Clip(ToPixelSnappedRect(geometry.SnappedDestRect()));
      context.BeginLayer(cc::ColorFilter::MakeBlend(""")
    return source


def stage(src: Path) -> None:
    path = Path(src) / PAINTER
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid CSS logo paint source")
    original = path.read_bytes()
    if sha256(original).hexdigest() != BEFORE:
        raise ValueError("Unexpected #1671 CSS logo paint preimage")
    updated = transform(original.decode("utf-8")).encode("utf-8")
    if sha256(updated).hexdigest() != AFTER:
        raise ValueError("Unexpected CSS logo zoom paint postimage")
    path.write_bytes(updated)
