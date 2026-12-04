"""Route explicitly selected, publisher-marked masthead artwork to its CSS owner."""
from hashlib import sha256
from pathlib import Path

from stage_background_logo_artwork import COLORS, RENDERER, once

# Some mobile mastheads put a small transparent wordmark on the DIV above an
# empty home-link hit area, alongside unrelated menu/app controls. Retarget
# only clicks on that empty link, never the menu, app button or ordinary art.
# The publisher's structured ImageObject identifies a logo without site/class
# names. The native painter independently checks the layout and image layer.
PICK_WRAPPER = r'''  const mastheadArtworkOwner = (hit, x, y) => {
    if (hit.tagName !== 'A' || hit.childElementCount ||
        hit.textContent.trim() || !containsPoint(hit.getBoundingClientRect(), x, y))
      return null;
    if (!hit.hasAttribute('href')) return null;
    let href;
    try { href = new URL(hit.href, document.baseURI); }
    catch { return null; }
    if (href.origin !== document.location.origin || href.pathname !== '/' ||
        href.username || href.password)
      return null;
    for (let owner = hit.parentElement, depth = 0; owner && depth < 5;
         owner = owner.parentElement, ++depth) {
      if (owner.tagName !== 'DIV' || owner.parentElement?.tagName !== 'HEADER')
        continue;
      const r = owner.getBoundingClientRect();
      if (!containsPoint(r, x, y) || r.width > 640 || r.height > 128)
        return null;
      const s = window.getComputedStyle(owner);
      if (s.visibility !== 'visible' || Number(s.opacity) === 0 ||
          !/^url\("[^"]+"\)$/.test(s.backgroundImage) ||
          s.backgroundRepeat !== 'no-repeat' ||
          s.backgroundBlendMode !== 'normal')
        return null;
      // The wordmark's semantic metadata is a sibling of the home-link
      // heading in the publisher subtree, not visual descendant content.
      const publisher = hit.closest('[itemprop="publisher"]');
      return publisher && owner.contains(publisher) &&
             publisher.querySelector('[itemprop="logo"]') ? owner : null;
    }
    return null;
  };
'''

NATIVE_WRAPPER = r'''// A publisher masthead can paint a compact transparent wordmark on the
// header's direct DIV instead of on the empty home-link itself. Keep the
// background layer qualification and image-only SrcIn paint in place.
bool IsPublisherMastheadArtworkOwner(const Element& element) {
  const auto* parent = element.parentElement();
  if (!element.HasTagName(html_names::kDivTag) || !parent ||
      !parent->HasTagName(html_names::kHeaderTag) || element.GetShadowRoot()) {
    return false;
  }
  unsigned visited = 0;
  for (const Element& child : ElementTraversal::DescendantsOf(element)) {
    if (++visited > 24) return false;
    if (child.FastGetAttribute(html_names::kItempropAttr) ==
        AtomicString("publisher")) {
      for (const Element& entry : ElementTraversal::DescendantsOf(child)) {
        if (++visited > 24) return false;
        if (entry.FastGetAttribute(html_names::kItempropAttr) ==
            AtomicString("logo")) {
          return true;
        }
      }
    }
  }
  return false;
}

'''

def transform(path, source):
    if path == RENDERER:
        anchor = "  const resolveArtworkHit = (hit, x, y) => {\n"
        source = once(source, anchor, PICK_WRAPPER + anchor)
        anchor = "    if (!hit || hit.tagName === 'IMG' || cssLogoAtPoint(hit, x, y)) return hit;\n"
        source = once(source, anchor, anchor + """    const masthead = mastheadArtworkOwner(hit, x, y);
    if (masthead) return masthead;
""")
        anchor = '  std::move(picking_).Run(identity_ ? identity_.Clone() : nullptr, visit_only_, artwork,\n'
        return once(source, anchor, '''  // This hint selects the editor choice; only Blink's independent layout
  // and image policy can paint the selected masthead's artwork.
  if (!artwork && node.HasHTMLTagName(blink::WebString::FromUtf8("div")) &&
      !node.QuerySelector(blink::WebString::FromUtf8(
          "[itemprop=publisher] [itemprop=logo]")).IsNull()) {
    artwork = true;
  }
''' + anchor)
    if path == COLORS:
        anchor = "bool LooksLikeBackgroundLogoElement(const Element& element) {\n"
        return once(source, anchor, NATIVE_WRAPPER + anchor +
                    "  if (IsPublisherMastheadArtworkOwner(element)) return true;\n")
    raise ValueError(f"unexpected publisher masthead owner: {path}")


PINS = {'chrome/renderer/chrome_render_frame_observer.cc': ('be92a77d0d16b6123bb84975a40952c04a8a9f6712c1511dcbe6e4da61dd31a6', '6d38534aeacc15b66e8087ef281c76b8ed0063655ec4a9f5f6a15d42ddb45053'), 'third_party/blink/renderer/core/dom/sandium_element_colors.cc': ('08c390b9b3dd06f52c3fa892dc32f508ee3eeea510d46431be26e45a872e243d', '846664fbf7b86569345e1f32e5e9914bb7d0636464f76592646bb7c7681a77dd')}


def stage(src: Path):
    writes = []
    for name, (preimage, postimage) in PINS.items():
        path = Path(src) / name
        if path.is_symlink():
            raise ValueError(f"invalid publisher masthead owner: {name}")
        old = path.read_bytes()
        if sha256(old).hexdigest() != preimage:
            raise ValueError(f"wrong #1667 publisher masthead preimage: {name}")
        new = transform(name, old.decode("utf-8")).encode("utf-8")
        if sha256(new).hexdigest() != postimage:
            raise ValueError(f"wrong publisher masthead postimage: {name}")
        writes.append((path, new))
    for path, new in writes:
        path.write_bytes(new)
