"""Follow up the exact #1662 CSS logo picker and background repaint path."""
from hashlib import sha256
from pathlib import Path

from stage_background_logo_artwork import CHOOSE_ARTWORK, COLORS, PAINTER, RENDERER, once

# The hit target can be the logo's containing header when the art does not
# participate in hit testing. Do not search the page or choose an unrelated
# overlapping site element. Keep a direct hit on IMG exactly as before.
RESOLVE_VISUAL_ARTWORK = r'''  const cssLogoSelector = '.logo,.site-logo,.site-wordmark,.brand-logo';
  const containsPoint = (r, x, y) =>
    x >= r.left && x < r.right && y >= r.top && y < r.bottom;
  const cssLogoAtPoint = (element, x, y) => {
    if (!element.matches(cssLogoSelector) ||
        !['A', 'DIV', 'SPAN'].includes(element.tagName) ||
        element.firstElementChild) return false;
    const r = element.getBoundingClientRect();
    if (!containsPoint(r, x, y) || r.width > 640 || r.height > 128) return false;
    const s = window.getComputedStyle(element);
    return s.visibility === 'visible' && Number(s.opacity) !== 0 &&
           /^url\("[^"]+"\)$/.test(s.backgroundImage) &&
           s.backgroundRepeat === 'no-repeat' &&
           s.backgroundBlendMode === 'normal';
  };
  const resolveArtworkHit = (hit, x, y) => {
    if (!hit || hit.tagName === 'IMG' || cssLogoAtPoint(hit, x, y)) return hit;
    if (!['A', 'DIV', 'SPAN', 'HEADER', 'NAV'].includes(hit.tagName)) return hit;
    const bounds = hit.getBoundingClientRect();
    if (!containsPoint(bounds, x, y) ||
        bounds.width > 640 || bounds.height > 128) return hit;
    let found = null, budget = 24;
    for (const stack = [hit]; stack.length;) {
      let item = stack.pop();
      for (let child = item.firstElementChild; child; child = child.nextElementSibling) {
        if (--budget < 0) return hit;
        if (cssLogoAtPoint(child, x, y)) {
          if (found) return hit;
          found = child;
        } else if (child.firstElementChild &&
                   containsPoint(child.getBoundingClientRect(), x, y)) {
          stack.push(child);
        }
      }
    }
    return found || hit;
  };
'''

ARTWORK_HINT = CHOOSE_ARTWORK.replace(
    'if (!artwork && node.HasHTMLTagName(blink::WebString::FromUtf8("a"))) {',
    '''if (!artwork && (node.HasHTMLTagName(blink::WebString::FromUtf8("a")) ||
                   node.HasHTMLTagName(blink::WebString::FromUtf8("div")) ||
                   node.HasHTMLTagName(blink::WebString::FromUtf8("span")))) {''')

PINS = {
    RENDERER: ("f48175c75c6926977089e3ee44b9d143e3a6f977c3b7a98c7d61c085955c9a2b", "be92a77d0d16b6123bb84975a40952c04a8a9f6712c1511dcbe6e4da61dd31a6"),
    COLORS: ("78dc7cf7f45ea3f2d546d28521d190838cea8646681af07102b0a366fb12421e", "4b357afa0d555afc97e9a51521bb2c618177c707ff6e26e1e73e3f62f80c85de"),
    PAINTER: ("9299114d8de1cbe732fe84e833d68891bc444554dd706e3d9bc262dc69dcccb2", "3157a6219e22521e1df4d7df5a1380452af59a9f7be3f664deeadd7468f03064"),
}


def transform(path: str, content: str) -> str:
    if path == RENDERER:
        content = once(content, CHOOSE_ARTWORK, ARTWORK_HINT)
        anchor = """  panel.addEventListener('contextmenu', stop, true);
  panel.addEventListener('click', event => {
    stop(event);
    if (!event.isTrusted || closed || chosen) return;
    cover.style.setProperty('display', 'none', 'important');
    const hit = document.elementFromPoint(event.clientX, event.clientY);
"""
        return once(content, anchor, RESOLVE_VISUAL_ARTWORK + anchor.replace(
            'const hit = document.elementFromPoint(event.clientX, event.clientY);',
            '''const hit = resolveArtworkHit(
      document.elementFromPoint(event.clientX, event.clientY), event.clientX, event.clientY);'''))
    if path == COLORS:
        content = once(content, '#include "third_party/blink/renderer/core/html_names.h"',
            '#include "third_party/blink/renderer/core/html_names.h"\n'
            '#include "third_party/blink/renderer/core/layout/layout_object.h"')
        content = once(content,
            '''// A single, non-repeating fetched asset on a semantically marked leaf link.
// Do not route photos, gradients, textures or child content into this path.
bool LooksLikeBackgroundLogoLink(const Element& element) {
  if (!element.HasTagName(html_names::kATag) || element.hasChildren() ||
      element.GetShadowRoot() || !element.HasClass()) return false;''',
            '''// A single, non-repeating fetched asset on a semantically marked leaf.
// Ignore comments and formatting-only DOM nodes; text is never tinted by
// the background-image draw. Do not route child elements into this path.
bool LooksLikeBackgroundLogoElement(const Element& element) {
  if ((!element.HasTagName(html_names::kATag) &&
       !element.HasTagName(html_names::kDivTag) &&
       !element.HasTagName(html_names::kSpanTag)) ||
      ElementTraversal::FirstChild(element) || element.GetShadowRoot() ||
      !element.HasClass()) return false;''')
        content = once(content, 'LooksLikeBackgroundLogoLink(element) &&',
                       'LooksLikeBackgroundLogoElement(element) &&')
        return once(content,
            '''  element.SetNeedsStyleRecalc(kSubtreeStyleChange,
      StyleChangeReasonForTracing::Create(style_change_reason::kInspector));
}''',
            '''  element.SetNeedsStyleRecalc(kSubtreeStyleChange,
      StyleChangeReasonForTracing::Create(style_change_reason::kInspector));
  // The image pixels are in a separate background display item. The
  // ordinary tint's paint-difference flag is not a background-layer change.
  // Repaint it explicitly for preview, commit, and removal, but only on an
  // admitted logo or when clearing its previous native tint.
  if (auto* layout = element.GetLayoutObject();
      layout && !element.HasTagName(html_names::kImgTag) &&
      (layout->StyleRef().SandiumImageForeground() ||
       (LooksLikeBackgroundLogoElement(element) &&
        IsBackgroundLogoLayer(layout->StyleRef().BackgroundLayers())))) {
    layout->SetBackgroundNeedsFullPaintInvalidation();
  }
}''')
    if path == PAINTER:
        # The computed paint bit is only installed by the admitted background
        # logo lane, or the independent direct IMG painter. Do not tint IMG's
        # own backdrop. Keep the mask, opaque image, table and size guards.
        return once(content,
            '    if (element && element->HasTagName(html_names::kATag))',
            '    if (element && !element->HasTagName(html_names::kImgTag))')
    raise ValueError(f"unexpected CSS artwork owner: {path}")


def stage(src: Path):
    writes = []
    for name, (before, after) in PINS.items():
        path = Path(src) / name
        if path.is_symlink():
            raise ValueError(f"invalid CSS artwork source kind: {name}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError(f"unexpected #1662 CSS artwork preimage: {name}")
        result = transform(name, raw.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != after:
            raise ValueError(f"unexpected CSS artwork postimage: {name}")
        if name == COLORS:
            # Check the exact reviewed output above before correcting just
            # the two accessor calls to the pinned M158 LayoutObject API.
            fixed = once(result.decode("utf-8"),
                         "layout->StyleRef().SandiumImageForeground()",
                         "layout->Style().SandiumImageForeground()")
            fixed = once(fixed, "layout->StyleRef().BackgroundLayers()",
                         "layout->Style().BackgroundLayers()")
            result = fixed.encode("utf-8")
        writes.append((path, result))
    for path, result in writes:
        path.write_bytes(result)
