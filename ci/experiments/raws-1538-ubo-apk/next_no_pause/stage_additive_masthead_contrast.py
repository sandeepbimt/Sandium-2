"""Add tightly bounded masthead cases; preserve each previous pigment branch."""
from hashlib import sha256
from pathlib import Path
import sys

HEADER = "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"
FILTER = "cc/paint/color_filter.cc"
ROOT = "third_party/blink/renderer/core/paint/svg_root_painter.cc"
PRE = {
    HEADER: "7d60520be20f8ace610b2551310eab225b86a98f96573401ab1a93ec332c8445",
    FILTER: "901035b5f7328930790ca8783cf9724636814f62505ef5480c6e6e6388de8e5e",
    ROOT: "a6a83dd84e58ebfaa2ce29d4431e6ce4d07d227eef4ae95b36bbe23f5445fb5a",
}
POST = {'third_party/blink/renderer/core/paint/sandium_brand_contrast.h': '76a179fedf341b3531c6f8932cb9f193c2dd8ab4e63001c6336822eed997cf79', 'cc/paint/color_filter.cc': 'c2536db748e3f3bbadc76a4f1ecb7baa7ae0c70fbda4acf78b5778d52f3b8e99', 'third_party/blink/renderer/core/paint/svg_root_painter.cc': 'a0be44f2be87646958aaa681209151815601b13373f6a5c4a18092e1a4b0c5e9'}

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Expected one exact reviewed masthead anchor: " + old[:90])
    return s.replace(old, new, 1)

RELATED_HOME = r'''// Allow a compact, explicitly marked ordinary image masthead linking to a
// different HTTPS origin of the same registered site. A locale landing
// link must agree with the current document's first path segment.
inline bool SandiumRelatedSiteHomeLink(const Element& link) {
  const auto& document_url = link.GetDocument().Url();
  const auto target = link.GetDocument().CompleteURL(
      link.FastGetAttribute(html_names::kHrefAttr));
  if (!target.IsValid() || !target.ProtocolIs("https") ||
      !document_url.ProtocolIs("https") || !target.User().empty() ||
      !target.Pass().empty() || !target.QueryWithLeadingQuestionMark().empty() ||
      target.HasFragmentIdentifier() ||
      link.FastHasAttribute(html_names::kDownloadAttr))
    return false;
  const auto from = SecurityOrigin::Create(document_url);
  const auto to = SecurityOrigin::Create(target);
  if (from->RegistrableDomain().empty() ||
      !from->IsSameSiteWith(to.get()) || from->IsSameOriginWith(to.get()))
    return false;
  auto root = target.GetPath();
  if (root == "/")
    return true;
  if (!root.starts_with(static_cast<UChar>('/')))
    return false;
  if (root.ends_with(static_cast<UChar>('/')))
    root = root.substr(0, root.length() - 1);
  const auto current = document_url.GetPath();
  if (root.length() != 3 && root.length() != 4)
    return false;
  const auto is_language = [](auto chars) {
    for (size_t i = 1; i < chars.size(); ++i) {
      if (chars[i] < 'a' || chars[i] > 'z')
        return false;
    }
    return true;
  };
  return (root.Is8Bit() ? is_language(root.Span8())
                       : is_language(root.Span16())) &&
         (current == root ||
          (current.starts_with(root) && current.length() > root.length() &&
           current.substr(root.length()).starts_with(static_cast<UChar>('/'))));
}

'''
INLINE = r'''// A navigation bar's explicitly named home-link SVG may supply an authored
// gradient or white lettering. Require independent direct logo markers,
 // an accessible link name, bounded viewport-wide top-bar geometry and
// the same verified safe backdrop as existing image mastheads.
inline bool SandiumInlineNavMasthead(const Element& svg) {
  if (!svg.HasTagName(svg_names::kSVGTag) || !IsLogoClass(svg) ||
      svg.IsInShadowTree() ||
      NamesDarkArtwork(svg.FastGetAttribute(html_names::kClassAttr)))
    return false;
  const Element* link = svg.parentElement();
  if (!link || !IsHomeLink(*link) || !IsLogoClass(*link) ||
      NamesDarkArtwork(link->FastGetAttribute(html_names::kClassAttr)))
    return false;
  const auto& name = link->FastGetAttribute(html_names::kAriaLabelAttr);
  return name.length() >= 3 && name.length() <= 96 &&
         SandiumImageInsideTopbar(svg, *link, true);
}

'''.replace('\n //','\n//')
def header(s):
    s=once(s, '#include "third_party/blink/renderer/core/html_names.h"\n',
              '#include "third_party/blink/renderer/core/html_names.h"\n'
              '#include "third_party/blink/renderer/core/svg/svg_element.h"\n'
              '#include "third_party/blink/renderer/core/svg_names.h"\n')
    # The existing backdrop decides the image is on known dark paper.
    # Do not relax masks, filters, manual overrides, animated opacity or
    # opacity on any ancestor. A publisher-dimmed IMG alone is allowed.
    s=once(s, '    if (!s || s->HasNonInitialOpacity() || s->HasBlendMode() ||',
              '''    if (!s)
      return false;
    const bool dimmed_image = depth == 0 &&
        subject.HasTagName(html_names::kImgTag) &&
        s->Opacity() >= .62f && s->Opacity() < 1.f &&
        !s->HasCurrentOpacityAnimation() &&
        !s->HasWillChangeProperty(CSSPropertyID::kOpacity);
    if ((s->HasNonInitialOpacity() && !dimmed_image) || s->HasBlendMode() ||''')
    s=once(s, '''    return (hi <= 44 && hi - lo <= 10) ||
           (s->ForceDark() && lo >= 224 && hi - lo <= 32);''',
             '''    // Original light/neutral paper rules are unchanged. A compact,
    // otherwise-qualified IMG on genuinely dark opaque colored paper may
    // benefit from the same pixel correction. Do not admit bright brand
    // bars or translucent/gradient backgrounds.
    const int luma = (2126 * bg.Red() + 7152 * bg.Green() +
                      722 * bg.Blue()) / 10000;
    return (hi <= 44 && hi - lo <= 10) ||
           (s->ForceDark() && lo >= 224 && hi - lo <= 32) ||
           (subject.HasTagName(html_names::kImgTag) && hi <= 80 && luma <= 42);''')
    s=once(s, '''  if (image.width() <= 0 || image.height() <= 0 ||
      image.width() > 1800 || image.height() > 360 || image.MaybeAnimated()) {
    return false;
  }''',
             '''  if (image.width() <= 0 || image.height() <= 0 || image.MaybeAnimated())
    return false;
  // A publisher may provide a high-DPI transparent banner despite its tiny
  // CSS layout. Permit only a narrowly bounded, long static bitmap, not
  // arbitrary large content. The caller still checks the masthead and
  // displayed size; no extra image download or raster sampling is needed.
  if (image.width() > 1800 || image.height() > 360) {
    if (!image.IsBitmapImage() || image.width() > 4608 ||
        image.height() > 768 || image.width() < image.height() * 5)
      return false;
  }''')
    s=once(s, 'inline bool SandiumImageInsideTopbar(const Element& image,\n                                     const Element& link) {',
             RELATED_HOME + '''inline bool SandiumImageInsideTopbar(const Element& image,
                                     const Element& link,
                                     bool inline_logo = false) {''')
    s=once(s, '''  if (!image.HasTagName(html_names::kImgTag) ||
      image.parentElement() != &link ||''',
             '''  if ((!image.HasTagName(html_names::kImgTag) &&
       !(inline_logo && image.HasTagName(svg_names::kSVGTag))) ||
      image.parentElement() != &link ||''')
    s=once(s,'  bool navigation = false;\n  bool reached_body', '  bool navigation = false;\n  const Element* nav_surface = nullptr;\n  bool reached_body')
    s=once(s,'''    navigation |= p->HasTagName(html_names::kNavTag) || IsHeader(*p);
    if (!surface &&''','''    navigation |= p->HasTagName(html_names::kNavTag) || IsHeader(*p);
    if (inline_logo && !nav_surface &&
        (p->HasTagName(html_names::kNavTag) || IsHeader(*p)))
      nav_surface = p;
    if (!surface &&''')
    s=once(s, '''  if (!reached_body || !surface || (!home && !navigation))
    return false;''',
             '''  if (inline_logo && !surface)
    surface = nav_surface;
  if (!reached_body || !surface || (!home && !navigation) ||
      (inline_logo && !navigation))
    return false;''')
    s=once(s, 'inline bool IsImageMasthead(const Element& e) {', INLINE+'inline bool IsImageMasthead(const Element& e) {')
    s=once(s,'''  return (direct_artwork_evidence || SandiumCamelLogoId(e)) &&
         SandiumImageInsideTopbar(e, *link);''',
             '''  if (e.HasTagName(html_names::kImgTag) && direct_artwork_evidence &&
      logo && masthead && SandiumRelatedSiteHomeLink(*link))
    return true;
  if (SandiumInlineNavMasthead(e))
    return true;
  return (direct_artwork_evidence || SandiumCamelLogoId(e)) &&
         SandiumImageInsideTopbar(e, *link);''')
    return s

def pigment(s):
    return once(s, '  return inColor;\n}\n)SandiumSkSL',
                '''  // Additional low-luminance ink only, after every established
  // neutral, navy, near-black and violet branch. This includes muted
  // slate, mid-gray and deep red brand ink on a proven dark masthead.
  // The equal channel offset preserves hue ordering; alpha is untouched.
  // Bright or high-channel saturated colors pass through.
  if (bright <= 160.0 / 255.0 && y <= 96.0 / 255.0) {
    return half4((rgb * 0.50 + half3(128.0 / 255.0)) * inColor.a,
                 inColor.a);
  }
  return inColor;
}
)SandiumSkSL''')

def svg_root(s):
    # Only the new explicitly marked navigation wordmark lane suppresses
    # stock icon inversion; the existing SVG/shape/pause behavior is intact.
    return once(s, '''    const bool pause_dark_mode =
        ImageClassifierHelper::GetSVGDocumentType(*layout_svg_root_.GetFrame(),
                                                  snapped_size) !=
        DarkModeFilter::ImageType::kIcon;''',
                '''    bool pause_dark_mode =
        ImageClassifierHelper::GetSVGDocumentType(*layout_svg_root_.GetFrame(),
                                                  snapped_size) !=
        DarkModeFilter::ImageType::kIcon;
#if BUILDFLAG(IS_ANDROID)
    const auto& wordmark_style = layout_svg_root_.Style();
    const auto wordmark_size = layout_svg_root_.StitchedSize();
    if (!pause_dark_mode && !layout_svg_root_.IsDocumentElement() &&
        paint_info.phase == PaintPhase::kForeground &&
        !paint_info.context.IsAutoDarkModePaused() &&
        !paint_info.IsRenderingResourceSubtree() &&
        !paint_info.IsRenderingClipPathAsMaskImage() &&
        !(paint_info.GetPaintFlags() & PaintFlag::kPaintingSVGMask) &&
        sandium_brand::EligibleDocument(layout_svg_root_.GetDocument()) &&
        sandium_brand::EligibleCssSize(wordmark_size.width,
                                       wordmark_size.height, wordmark_style) &&
        sandium_brand::SandiumInlineNavMasthead(*svg) &&
        sandium_brand::HasSafeBackdrop(*svg, wordmark_style, false)) {
      // Reject nested roots, embedded media/HTML and large compound SVGs.
      // The existing scope still lets approved dark solid wordmark ink be
      // lifted by its shape painter without re-inverting authored white or
      // gradient fills.
      unsigned visited = 0;
      bool flat_artwork = true;
      for (const auto& child : ElementTraversal::DescendantsOf(*svg)) {
        if (++visited > 96 || !child.IsSVGElement() ||
            child.HasTagName(svg_names::kSVGTag) ||
            child.HasTagName(svg_names::kForeignObjectTag) ||
            child.HasTagName(svg_names::kImageTag)) {
          flat_artwork = false;
          break;
        }
      }
      pause_dark_mode = flat_artwork;
    }
#endif''')

TRANSFORMS={HEADER:header,FILTER:pigment,ROOT:svg_root}

def stage(root, verify=False):
    outputs={}
    for rel,func in TRANSFORMS.items():
        path=Path(root)/rel
        if path.is_symlink() or not path.is_file():
            raise ValueError("Expected reviewed regular source: "+rel)
        original=path.read_bytes()
        if verify:
            if sha256(original).hexdigest()!=POST[rel]:
                raise ValueError("Final masthead source drift: "+rel)
            continue
        if sha256(original).hexdigest()!=PRE[rel]:
            raise ValueError("Unexpected exact base masthead source: "+rel)
        new=func(original.decode()).encode()
        if sha256(new).hexdigest()!=POST[rel]:
            raise ValueError("Unexpected reviewed masthead result: "+rel)
        outputs[path]=new
    for path,new in outputs.items():path.write_bytes(new)
    print("SANDIUM_ADDITIVE_MASTHEAD_VERIFIED" if verify else "SANDIUM_ADDITIVE_MASTHEAD_STAGED",flush=True)

if __name__ == "__main__":
    stage(sys.argv[1], "--verify" in sys.argv[2:])
