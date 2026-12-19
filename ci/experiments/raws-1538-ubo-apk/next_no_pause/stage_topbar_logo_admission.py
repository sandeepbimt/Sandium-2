"""Add a bounded native path for overlooked header wordmarks (m158)."""
from hashlib import sha256
from pathlib import Path
import sys

TARGET = "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"
BEFORE = "7764cc30b3e64306c4e4196fa3bc56e4c7bf0928969bae1340d00e9a83d7f89e"
AFTER = "f8e59f043c0c6836d42d38f5a46654bdaf7a1c28543a939bb47c22e40084940a"
HELPERS = r'''
// The existing pixel shader already lifts low-contrast neutral ink and
// leaves saturated artwork alone. Add admission, not a new image filter.
inline bool SandiumCamelLogoId(const Element& image) {
  const auto& id = image.FastGetAttribute(html_names::kIdAttr);
  const unsigned n = id.length();
  if (n < 5 || n > 64)
    return false;
  const auto& value = id.GetString();
  return value[n-4] == 'L' && value[n-3] == 'o' &&
         value[n-2] == 'g' && value[n-1] == 'o';
}

inline bool SandiumMarkedWordmarkLink(const Element& link,
                                      const Element& svg) {
  const auto& css = link.FastGetAttribute(html_names::kClassAttr);
  const auto& name = svg.FastGetAttribute(html_names::kAriaLabelAttr);
  return name.length() >= 3 && name.length() <= 96 && css.length() <= 256 &&
         (css == AtomicString("logoLink") ||
          css == AtomicString("wordmarkLink") ||
          css.ContainsIgnoringAsciiCase("logoLink__") ||
          css.ContainsIgnoringAsciiCase("wordmarkLink__"));
}

inline bool SandiumTopbarGeometry(const gfx::Rect& image,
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
}

// Case-sensitive common BCP-47 locale roots (e.g. /en-US/). Keep the
// existing lower-case section policy unchanged for other call sites.
inline bool SandiumIsLocaleHomeLink(const Element& link) {
  const auto target = link.GetDocument().CompleteURL(
      link.FastGetAttribute(html_names::kHrefAttr));
  if (!target.IsValid() ||
      (!target.ProtocolIs("https") && !target.ProtocolIs("http")) ||
      !target.User().empty() || !target.Pass().empty() ||
      !target.QueryWithLeadingQuestionMark().empty() ||
      target.HasFragmentIdentifier()) {
    return false;
  }
  auto root = target.GetPath();
  if (root.length() != 7 || !root.starts_with(static_cast<UChar>('/')) ||
      !root.ends_with(static_cast<UChar>('/'))) {
    return false;
  }
  const auto is_locale = [](auto chars) {
    return chars[1] >= 'a' && chars[1] <= 'z' &&
           chars[2] >= 'a' && chars[2] <= 'z' && chars[3] == '-' &&
           chars[4] >= 'A' && chars[4] <= 'Z' &&
           chars[5] >= 'A' && chars[5] <= 'Z';
  };
  const auto current = link.GetDocument().Url().GetPath();
  return (root.Is8Bit() ? is_locale(root.Span8()) : is_locale(root.Span16())) &&
         current.starts_with(root) &&
         SecurityOrigin::Create(target)->IsSameOriginWith(
             SecurityOrigin::Create(link.GetDocument().Url()).get());
}

// A small, labeled home-link image occupying a flat, viewport-wide top
// bar may be a masthead even in a framework's unlabelled div wrappers.
// Never infer a logo merely because an image is the first image or near
// the top. A localized home additionally requires actual navigation.
inline bool SandiumImageInsideTopbar(const Element& image,
                                     const Element& link) {
  if (!image.HasTagName(html_names::kImgTag) ||
      image.parentElement() != &link ||
      link.FastHasAttribute(html_names::kDownloadAttr)) {
    return false;
  }
  const bool home = IsHomeLink(link);
  if (!home && !IsSectionHomeMastheadLink(link) &&
      !SandiumIsLocaleHomeLink(link))
    return false;
  const LayoutObject* image_layout = image.GetLayoutObject();
  const LayoutView* view = image.GetDocument().GetLayoutView();
  if (!image_layout || !view)
    return false;
  const Element* surface = nullptr;
  bool navigation = false;
  bool reached_body = false;
  unsigned walked = 0;
  for (const Element* p = &link; p; p = p->parentElement()) {
    if (IsReadingOrFooterBoundary(*p) || p->IsInShadowTree() ||
        p->FastHasAttribute(html_names::kContenteditableAttr))
      return false;
    if (p->HasTagName(html_names::kBodyTag)) {
      reached_body = true;
      break;
    }
    // Do not treat any generic descendant of a content-owning widget as a
    // site bar. Only bounded flat structural owners may be walked here.
    if (!(p == &link || p->HasTagName(html_names::kPTag) ||
          p->HasTagName(html_names::kDivTag) ||
          p->HasTagName(html_names::kNavTag) ||
          p->HasTagName(html_names::kSectionTag) || IsHeader(*p)))
      return false;
    const ComputedStyle* s = p->GetComputedStyle();
    if (!s || s->HasTransform() || s->GetPosition() == EPosition::kFixed)
      return false;
    navigation |= p->HasTagName(html_names::kNavTag) || IsHeader(*p);
    if (!surface &&
        !s->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())
             .IsFullyTransparent()) {
      surface = p;
    }
    if (p == &link)
      continue;
    // Position in document coordinates is stable after page scrolling.
    // The bounded parent walk explicitly rejects deeper unknown patterns.
    if (++walked == 12)
      return false;
  }
  if (!reached_body || !surface || (!home && !navigation))
    return false;
  const LayoutObject* surface_layout = surface->GetLayoutObject();
  if (!surface_layout)
    return false;
  const MapCoordinatesFlags coordinates = {
      MapCoordinatesMode::kIgnoreScrollOriginAndOffset,
      MapCoordinatesMode::kIgnoreStickyOffset};
  return SandiumTopbarGeometry(
      image_layout->AbsoluteBoundingBoxRect(coordinates),
      surface_layout->AbsoluteBoundingBoxRect(coordinates),
      view->ViewRect().Width().ToInt());
}

'''

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected exact single Sandium logo anchor")
    return s.replace(old, new, 1)

def transform(s):
    inc = '#include "third_party/blink/renderer/core/layout/adjust_for_absolute_zoom.h"\n'
    s = once(s, inc, inc + '#include "third_party/blink/renderer/core/layout/layout_view.h"\n')
    anchor = 'inline bool IsImageMasthead(const Element& e) {\n'
    s = once(s, anchor, HELPERS + anchor)
    before = '''  return link && logo && masthead && !HasAuthoredDarkPicture(e) &&
         (IsHomeLink(*link) ||
          (semantic_banner && direct_artwork_evidence &&
           IsSectionHomeMastheadLink(*link)));'''
    after = '''  if (!link || HasAuthoredDarkPicture(e))
    return false;
  if (logo && masthead &&
      (IsHomeLink(*link) ||
       (semantic_banner && direct_artwork_evidence &&
        IsSectionHomeMastheadLink(*link)))) {
    return true;
  }
  // The embedded SVG's accessible name and explicitly named root link
  // are independent of the semantic banner. The inline painter's range,
  // flat ink, owned backdrop and effect guards still apply.
  if (semantic_banner && !e.HasTagName(html_names::kImgTag) &&
      SandiumMarkedWordmarkLink(*link, e) && IsHomeLink(*link))
    return true;
  return (direct_artwork_evidence || SandiumCamelLogoId(e)) &&
         SandiumImageInsideTopbar(e, *link);'''
    return once(s, before, after)

def stage(root):
    p = Path(root) / TARGET
    if p.is_symlink() or not p.is_file():
        raise ValueError("Expected regular Sandium header")
    before = p.read_bytes()
    if sha256(before).hexdigest() != BEFORE:
        raise ValueError("Unexpected reviewed Sandium logo input")
    after = transform(before.decode("utf-8")).encode("utf-8")
    if sha256(after).hexdigest() != AFTER:
        raise ValueError("Unexpected reviewed Sandium logo result")
    p.write_bytes(after)
    print("SANDIUM_TOPBAR_LOGO_ADMISSION_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
