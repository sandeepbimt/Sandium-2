"""Scale dark top-bar admission geometry to Blink's root layout zoom."""
from hashlib import sha256
from pathlib import Path
import sys

TARGET = "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"
BEFORE = "f8e59f043c0c6836d42d38f5a46654bdaf7a1c28543a939bb47c22e40084940a"
AFTER = "7d60520be20f8ace610b2551310eab225b86a98f96573401ab1a93ec332c8445"
OLD_GEOMETRY = '''inline bool SandiumTopbarGeometry(const gfx::Rect& image,
                                  const gfx::Rect& surface,
                                  int view_width) {
  return view_width >= 240 && image.x() >= 0 && image.y() >= 0 &&
         image.bottom() <= 272 && image.right() <= view_width + 2 &&
         image.width() >= 44 && image.height() >= 12 &&
         image.width() >= 2 * image.height() && image.height() <= 64 &&
         surface.x() >= -2 && surface.x() <= 24 &&
         surface.width() >= view_width * 4 / 5 &&
         surface.y() >= 0 && surface.height() <= 160 &&
         surface.Contains(image);
}'''
NEW_GEOMETRY = '''inline bool SandiumTopbarGeometry(const gfx::Rect& image,
                                  const gfx::Rect& surface,
                                  int view_width,
                                  float layout_zoom) {
  // AbsoluteBoundingBoxRect is expressed in zoomed layout pixels. Test
  // CSS-sized thresholds in that same coordinate space. Keep the three
  // rectangles in one space so containment cannot change by rounding.
  if (!(layout_zoom >= .125f && layout_zoom <= 8.f))
    return false;
  return view_width >= 240 * layout_zoom && image.x() >= 0 &&
         image.y() >= 0 && image.bottom() <= 272 * layout_zoom &&
         image.right() <= view_width + 2 * layout_zoom &&
         image.width() >= 44 * layout_zoom &&
         image.height() >= 12 * layout_zoom &&
         image.width() >= 2 * image.height() &&
         image.height() <= 64 * layout_zoom &&
         surface.x() >= -2 * layout_zoom &&
         surface.x() <= 24 * layout_zoom &&
         surface.width() >= view_width * 4 / 5 &&
         surface.y() >= 0 && surface.height() <= 160 * layout_zoom &&
         surface.Contains(image);
}'''

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected exact single Sandium logo zoom anchor")
    return s.replace(old, new, 1)

def transform(s):
    inc = '#include "third_party/blink/renderer/core/frame/settings.h"\n'
    s = once(s, inc, '#include "third_party/blink/renderer/core/frame/local_frame.h"\n' + inc)
    s = once(s, OLD_GEOMETRY, NEW_GEOMETRY)
    s = once(s, '''  const LayoutView* view = image.GetDocument().GetLayoutView();
  if (!image_layout || !view)
''', '''  const LayoutView* view = image.GetDocument().GetLayoutView();
  const LocalFrame* frame = image.GetDocument().GetFrame();
  if (!image_layout || !view || !frame)
''')
    return once(s, "      view->ViewRect().Width().ToInt());",
                "      view->ViewRect().Width().ToInt(), frame->LayoutZoomFactor());")

def stage(root):
    p = Path(root) / TARGET
    if p.is_symlink() or not p.is_file():
        raise ValueError("Expected regular Sandium logo header")
    source = p.read_bytes()
    if sha256(source).hexdigest() != BEFORE:
        raise ValueError("Unexpected reviewed Sandium logo zoom input")
    output = transform(source.decode("utf-8")).encode("utf-8")
    if sha256(output).hexdigest() != AFTER:
        raise ValueError("Unexpected reviewed Sandium logo zoom result")
    p.write_bytes(output)
    print("SANDIUM_TOPBAR_LOGO_LAYOUT_ZOOM_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
