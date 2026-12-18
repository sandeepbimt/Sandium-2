// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef THIRD_PARTY_BLINK_RENDERER_CORE_PAINT_SANDIUM_BRAND_CONTRAST_H_
#define THIRD_PARTY_BLINK_RENDERER_CORE_PAINT_SANDIUM_BRAND_CONTRAST_H_

#include <algorithm>

#include "third_party/blink/renderer/core/css/properties/longhands.h"
#include "third_party/blink/renderer/core/dom/document.h"
#include "third_party/blink/renderer/core/dom/element.h"
#include "third_party/blink/renderer/core/dom/element_traversal.h"
#include "third_party/blink/renderer/core/frame/settings.h"
#include "third_party/blink/renderer/core/html_names.h"
#include "third_party/blink/renderer/core/layout/adjust_for_absolute_zoom.h"
#include "third_party/blink/renderer/core/style/computed_style.h"
#include "third_party/blink/renderer/platform/graphics/image.h"
#include "third_party/blink/renderer/platform/transforms/translate_transform_operation.h"
#include "third_party/blink/renderer/platform/wtf/casting.h"
#include "third_party/blink/renderer/platform/weborigin/security_origin.h"

namespace blink::sandium_brand {

// Borrowed during synchronous SVG root painting only. The root's
// classifier can pause ordinary inversion; do not confuse that with
// an outer/manual pause. Nested roots replace and restore this scope.
inline thread_local const Element* svg_size_pause_scope = nullptr;

inline bool EligibleDocument(const Document& document) {
  const auto* settings = document.GetSettings();
  if (!settings || !settings->GetForceDarkModeEnabled() ||
      !document.IsInOutermostMainFrame() || document.IsInitialEmptyDocument() ||
      !document.IsHTMLDocument() || document.IsImageDocument() ||
      document.IsMediaDocument() || document.IsPluginDocument() ||
      document.BeforePrintingOrPrinting() || document.InForcedColorsMode()) {
    return false;
  }
  const auto& url = document.Url();
  if (!(url.ProtocolIs("https") || url.ProtocolIs("http")))
    return false;
  const auto host = url.Host();
  // Local manual correction is handled by the existing draw guard and
  // HasSafeBackdrop. Unrelated or cancelled preview state is not a veto.
  return !host.starts_with("google.") && !host.contains(".google.");
}

inline bool EligibleCssSize(LayoutUnit width,
                            LayoutUnit height,
                            const ComputedStyle& style) {
  return width > LayoutUnit(0) && height > LayoutUnit(0) &&
         width <= LayoutUnit(1600) && height <= LayoutUnit(320) &&
         AdjustForAbsoluteZoom::AdjustLayoutUnit(width, style) <= LayoutUnit(440) &&
         AdjustForAbsoluteZoom::AdjustLayoutUnit(height, style) <= LayoutUnit(88);
}

inline bool IsHomeLink(const Element& owner) {
  if (!owner.HasTagName(html_names::kATag))
    return false;
  const auto& href = owner.FastGetAttribute(html_names::kHrefAttr);
  if (href.IsNull() || href.empty())
    return false;
  const Document& doc = owner.GetDocument();
  const auto target = doc.CompleteURL(href);
  if (!target.IsValid() ||
      (!target.ProtocolIs("https") && !target.ProtocolIs("http")) ||
      !target.User().empty() ||
      !target.Pass().empty()) {
    return false;
  }
  const auto path = target.GetPath();
  if (path != "/" && path != "/index.html" && path != "/index.htm" &&
      path != "/home" && path != "/home/" && path != "/wiki/Main_Page" &&
      owner.FastGetAttribute(html_names::kRelAttr) != AtomicString("home")) {
    return false;
  }
  return SecurityOrigin::Create(target)->IsSameOriginWith(
      SecurityOrigin::Create(doc.Url()).get());
}

inline bool IsHeader(const Element& e) {
  return e.HasTagName(html_names::kHeaderTag) ||
         e.FastGetAttribute(html_names::kRoleAttr) == AtomicString("banner");
}

// A language/section homepage can host a genuine separate wordmark.
// Do not reclassify search links, arbitrary paths or cross-origin anchors.
inline bool IsSectionHomeMastheadLink(const Element& link) {
  const auto target = link.GetDocument().CompleteURL(
      link.FastGetAttribute(html_names::kHrefAttr));
  if (!target.IsValid() ||
      (!target.ProtocolIs("https") && !target.ProtocolIs("http")) ||
      !target.User().empty() || !target.Pass().empty() ||
      !target.QueryWithLeadingQuestionMark().empty() ||
      target.HasFragmentIdentifier()) {
    return false;
  }
  auto section = target.GetPath();
  auto path = link.GetDocument().Url().GetPath();
  if (!section.starts_with(static_cast<UChar>('/')) ||
      !path.starts_with(static_cast<UChar>('/')))
    return false;
  section = section.substr(1);
  path = path.substr(1);
  if (section.ends_with(static_cast<UChar>('/')))
    section = section.substr(0, section.length() - 1);
  const auto slash = path.find(static_cast<UChar>('/'));
  const bool section_landing =
      path == section ||
      (slash == section.length() && path.length() == slash + 1 &&
       path.substr(0, slash) == section);
  const bool section_descendant =
      slash == section.length() && path.substr(0, slash) == section &&
      path.length() > slash + 1;
  if (section.length() < 2 || section.length() > 20 ||
      (!section_landing && !section_descendant)) {
    return false;
  }
  const auto is_safe_segment = [](auto chars) {
    for (const auto c : chars) {
      if (!(c >= 'a' && c <= 'z') && c != '-')
        return false;
    }
    return true;
  };
  if (!(section.Is8Bit() ? is_safe_segment(section.Span8())
                          : is_safe_segment(section.Span16()))) {
    return false;
  }
  return SecurityOrigin::Create(target)->IsSameOriginWith(
      SecurityOrigin::Create(link.GetDocument().Url()).get());
}

inline bool IsLogoMarker(const AtomicString& value) {
  return value.length() <= 256 &&
         (value == AtomicString("logo") || value == AtomicString("wordmark") ||
          value.ContainsIgnoringAsciiCase("logo-") ||
          value.ContainsIgnoringAsciiCase("-logo") ||
          value.ContainsIgnoringAsciiCase("logo_") ||
          value.ContainsIgnoringAsciiCase("_logo") ||
          value.ContainsIgnoringAsciiCase("wordmark"));
}

inline bool IsLogoClass(const Element& element) {
  if (element.HasClass() &&
      element.ClassNames().Contains(AtomicString("logo"))) {
    return true;
  }
  return IsLogoMarker(element.FastGetAttribute(html_names::kClassAttr)) ||
         IsLogoMarker(element.FastGetAttribute(html_names::kIdAttr));
}

inline bool IsMastheadMarker(const AtomicString& value) {
  return value.length() <= 256 &&
         (value == AtomicString("header") ||
          value.ContainsIgnoringAsciiCase("masthead") ||
          value.ContainsIgnoringAsciiCase("header-") ||
          value.ContainsIgnoringAsciiCase("-header") ||
          value.ContainsIgnoringAsciiCase("header_") ||
          value.ContainsIgnoringAsciiCase("_header"));
}

inline bool IsResponsiveMastheadId(const Element& e) {
  const auto& id = e.FastGetAttribute(html_names::kIdAttr);
  return id == AtomicString("mobileHeader") ||
         id == AtomicString("desktopHeader") ||
         id == AtomicString("siteHeader") ||
         id == AtomicString("globalHeader");
}

inline bool IsMastheadContainer(const Element& e) {
  if (IsHeader(e))
    return true;
  return (e.HasTagName(html_names::kDivTag) ||
          e.HasTagName(html_names::kNavTag)) &&
         ((e.HasClass() && e.ClassNames().Contains(AtomicString("header"))) ||
          IsResponsiveMastheadId(e) ||
          IsMastheadMarker(e.FastGetAttribute(html_names::kClassAttr)) ||
          IsMastheadMarker(e.FastGetAttribute(html_names::kIdAttr)));
}

inline bool IsReadingOrFooterBoundary(const Element& e) {
  const auto& role = e.FastGetAttribute(html_names::kRoleAttr);
  return e.HasTagName(html_names::kArticleTag) ||
         e.HasTagName(html_names::kMainTag) ||
         e.HasTagName(html_names::kAsideTag) ||
         e.HasTagName(html_names::kFooterTag) ||
         role == AtomicString("main") || role == AtomicString("contentinfo") ||
         role == AtomicString("complementary");
}

inline bool NamesDarkArtwork(const AtomicString& value) {
  return value.length() <= 512 &&
         (value.ContainsIgnoringAsciiCase("dark-mode") ||
          value.ContainsIgnoringAsciiCase("darkmode") ||
          value.ContainsIgnoringAsciiCase("dark-logo") ||
          value.ContainsIgnoringAsciiCase("logo-dark") ||
          value.ContainsIgnoringAsciiCase("on-dark") ||
          value.ContainsIgnoringAsciiCase("dark-theme") ||
          value.ContainsIgnoringAsciiCase("theme-dark"));
}

// The site already supplies an explicit dark-mode alternative. Leave its
// selection and artwork unmodified, even when the fallback file itself is
// named neutrally. This is independent of which source the loader selected.
inline bool HasAuthoredDarkPicture(const Element& subject) {
  const Element* picture = subject.parentElement();
  if (!picture || !picture->HasTagName(html_names::kPictureTag))
    return false;
  unsigned inspected = 0;
  for (const auto& child : ElementTraversal::ChildrenOf(*picture)) {
    if (&child == &subject)
      return false;
    // Unusual/large picture source trees fail closed with a fixed bound.
    if (++inspected > 8)
      return true;
    if (!child.HasTagName(html_names::kSourceTag))
      continue;
    const auto& media = child.FastGetAttribute(html_names::kMediaAttr);
    const auto& srcset = child.FastGetAttribute(html_names::kSrcsetAttr);
    if (media.length() > 256 || srcset.length() > 512 ||
        (media.ContainsIgnoringAsciiCase("prefers-color-scheme") &&
         media.ContainsIgnoringAsciiCase("dark")) ||
        NamesDarkArtwork(srcset) ||
        NamesDarkArtwork(child.FastGetAttribute(html_names::kClassAttr))) {
      return true;
    }
  }
  return true;
}

// A positioned masthead may move its own solid paper and logo together.
// This is not permission to accept transformed artwork, transparent wrappers,
// independently transformed layers, general matrices, or animated geometry.
inline bool HasSafeMastheadTranslation(const Element& owner,
                                       const ComputedStyle& style) {
  if (!IsMastheadContainer(owner) || style.Top().IsAuto() ||
      style.HasOffset() || style.HasCurrentTransformRelatedAnimation() ||
      style.Translate() || style.Rotate() || style.Scale() ||
      style.HasPerspective() || style.Preserves3D()) {
    return false;
  }
  const auto position = style.GetPosition();
  if (position != EPosition::kAbsolute && position != EPosition::kFixed &&
      position != EPosition::kSticky) {
    return false;
  }

  const auto& operations = style.Transform().Operations();
  if (operations.size() != 1)
    return false;
  const TransformOperation& operation = *operations[0];
  switch (operation.GetType()) {
    case TransformOperation::kTranslate:
    case TransformOperation::kTranslateX:
    case TransformOperation::kTranslateY:
      break;
    default:
      return false;
  }
  const auto& translation = To<TranslateTransformOperation>(operation);
  return translation.X().IsFixed() && translation.Y().IsFixed() &&
         translation.Z() == 0;
}

inline bool HasSafeBackdrop(const Element& subject,
                            const ComputedStyle& subject_style,
                            bool owned_background_image) {
  unsigned depth = 0;
  for (const Element* e = &subject; e && depth < 9;
       e = e->parentElement(), ++depth) {
    const ComputedStyle* s = depth == 0 ? &subject_style : e->GetComputedStyle();
    if (!s || s->HasNonInitialOpacity() || s->HasBlendMode() ||
        s->HasFilter() || s->HasBackdropFilter() || s->HasMask() ||
        s->HasClipPath() || s->SandiumManualColorOverride() ||
        (s->HasBackgroundImage() && !(depth == 0 && owned_background_image))) {
      return false;
    }
    const Color bg = s->VisitedDependentColorFast(GetCSSPropertyBackgroundColor());
    if (bg.IsFullyTransparent()) {
      if (s->HasTransform())
        return false;
      continue;
    }
    if (s->HasTransform() &&
        (depth == 0 || !HasSafeMastheadTranslation(*e, *s))) {
      return false;
    }
    if (!bg.IsOpaque() ||
        (bg.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
         bg.GetColorSpace() != Color::ColorSpace::kSRGB)) {
      return false;
    }
    const int lo = std::min({bg.Red(), bg.Green(), bg.Blue()});
    const int hi = std::max({bg.Red(), bg.Green(), bg.Blue()});
    // Opaque paper can be slightly warm before Blink darkens it.
    // Keep medium, saturated, layered and manually corrected surfaces excluded.
    return (hi <= 44 && hi - lo <= 10) ||
           (s->ForceDark() && lo >= 224 && hi - lo <= 32);
  }
  return false;
}

inline bool IsCoolReadingPaperColor(const Color& color) {
  if (!color.IsOpaque() ||
      (color.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
       color.GetColorSpace() != Color::ColorSpace::kSRGB)) {
    return false;
  }
  const int r = color.Red(), g = color.Green(), b = color.Blue();
  return r <= 28 && g <= 38 && b <= 64 && b >= g + 10 && b >= r + 14;
}

inline bool IsConfirmedCoolPaperWrapper(const Document& document,
                                         const Element& subject) {
  const Element* article = document.SandiumReadingPaperRoot();
  if (!article || article->IsInShadowTree())
    return false;
  const Element* first = nullptr;
  Color inner;
  const Element* owner = article->parentElement();
  for (unsigned i = 0; owner && i < 6; owner = owner->parentElement(), ++i) {
    if (owner->HasTagName(html_names::kBodyTag))
      break;
    const auto* style = owner->GetComputedStyle();
    if (!style || owner->IsInShadowTree() ||
        owner->FastHasAttribute(html_names::kContenteditableAttr) ||
        style->SandiumManualColorOverride() || style->HasBackgroundImage() ||
        style->HasNonInitialOpacity() || style->HasTransform() ||
        style->HasBlendMode() || style->HasFilter() ||
        style->HasBackdropFilter() || style->HasMask() || style->HasClipPath() ||
        style->HasBorderRadius() || style->HasCurrentBackgroundColorAnimation()) {
      return false;
    }
    const auto color =
        style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor());
    if (color.IsFullyTransparent())
      continue;
    if (!IsCoolReadingPaperColor(color) ||
        !(owner->HasTagName(html_names::kDivTag) ||
          owner->HasTagName(html_names::kMainTag))) {
      return false;
    }
    if (!first) {
      first = owner;
      inner = color;
      continue;
    }
    const auto delta = [](int a, int b) { return a >= b ? a - b : b - a; };
    return (&subject == first || &subject == owner) &&
           delta(color.Red(), inner.Red()) <= 24 &&
           delta(color.Green(), inner.Green()) <= 24 &&
           delta(color.Blue(), inner.Blue()) <= 24;
  }
  return false;
}

inline bool EligibleImageAsset(Image& image, Image* cached_source = nullptr) {
  if (image.width() <= 0 || image.height() <= 0 ||
      image.width() > 1800 || image.height() > 360 || image.MaybeAnimated()) {
    return false;
  }
  // External SVGs can be painted through an SVGImageForContainer, which
  // reports neither image type. Prove its loaded resource instead, while
  // retaining the wrapper's sized geometry, animation and opacity guards.
  if (!image.IsSVGImage() && !image.IsBitmapImage() &&
      (!cached_source || !cached_source->IsSVGImage() ||
       cached_source->MaybeAnimated())) {
    return false;
  }
  return !image.IsOpaque();
}

inline bool ArtworkLabelNamesLogo(const AtomicString& name) {
  return name.length() >= 3 && name.length() <= 96 &&
         (name == "logo" || name == "wordmark" ||
          name.ContainsIgnoringAsciiCase(" logo") ||
          name.ContainsIgnoringAsciiCase(" wordmark") ||
          name.ContainsIgnoringAsciiCase("logo "));
}

inline bool IsImageMasthead(const Element& e) {
  if (e.IsInShadowTree())
    return false;
  const auto& src = e.FastGetAttribute(html_names::kSrcAttr);
  if (NamesDarkArtwork(src) ||
      NamesDarkArtwork(e.FastGetAttribute(html_names::kClassAttr))) {
    return false;
  }
  bool logo =
      e.FastGetAttribute(html_names::kItempropAttr) == AtomicString("logo") ||
      ArtworkLabelNamesLogo(e.FastGetAttribute(html_names::kAriaLabelAttr)) ||
      (e.HasTagName(html_names::kImgTag) &&
       ArtworkLabelNamesLogo(e.FastGetAttribute(html_names::kAltAttr))) ||
      (src.length() <= 512 &&
       (src.ContainsIgnoringAsciiCase("logo") ||
        src.ContainsIgnoringAsciiCase("wordmark")));
  const bool direct_artwork_evidence = logo || IsLogoClass(e);
  const Element* link = nullptr;
  bool masthead = false;
  bool semantic_banner = false;
  unsigned depth = 0;
  for (const Element* p = &e; p && depth < 8; p = p->parentElement(), ++depth) {
    if (IsReadingOrFooterBoundary(*p))
      return false;
    if (p->HasTagName(html_names::kBodyTag))
      break;
    if (p->HasTagName(html_names::kATag)) {
      if (link)
        return false;
      link = p;
    }
    // Utility-class mobile headers can have no semantic banner. Require
    // independent sticky-top placement and a named, verified home link in
    // addition to the existing logo evidence and safe backdrop checks.
    if (!masthead && logo && link && p != link &&
        p->HasTagName(html_names::kDivTag)) {
      const auto& name = link->FastGetAttribute(html_names::kAriaLabelAttr);
      if (name.length() >= 6 && name.length() <= 80 &&
          name.ContainsIgnoringAsciiCase(" home")) {
        const auto* s = p->GetComputedStyle();
        masthead = s && s->GetPosition() == EPosition::kSticky &&
                   !s->Top().IsAuto();
      }
    }
    semantic_banner |= IsHeader(*p);
    // A "header-logo" wrapper is artwork evidence, not independent
    // placement evidence. Article/hero photos must not qualify from that
    // one token on its own.
    if (!masthead) {
      const bool logo_marker = IsLogoClass(*p);
      logo |= logo_marker;
      masthead = IsHeader(*p) ||
                 (!logo_marker && IsMastheadContainer(*p));
    }
  }
  return link && logo && masthead && !HasAuthoredDarkPicture(e) &&
         (IsHomeLink(*link) ||
          (semantic_banner && direct_artwork_evidence &&
           IsSectionHomeMastheadLink(*link)));
}

inline bool IsCssMasthead(const Element& e) {
  if (e.IsInShadowTree() || e.GetShadowRoot())
    return false;
  if (IsLogoClass(e) && !e.hasChildren() && IsImageMasthead(e))
    return true;
  const Element* header = e.parentElement();
  if (!e.HasTagName(html_names::kDivTag) || !header || !IsHeader(*header))
    return false;
  unsigned visited = 0;
  for (const auto& child : ElementTraversal::DescendantsOf(e)) {
    if (++visited > 24)
      return false;
    if (child.FastGetAttribute(html_names::kItempropAttr) != AtomicString("publisher"))
      continue;
    bool logo = false;
    bool home = false;
    for (const auto& entry : ElementTraversal::DescendantsOf(child)) {
      if (++visited > 24)
        return false;
      logo |= entry.FastGetAttribute(html_names::kItempropAttr) == AtomicString("logo");
      home |= IsHomeLink(entry) && !entry.hasChildren();
      if (logo && home)
        return true;
    }
  }
  return false;
}

}  // namespace blink::sandium_brand

#endif  // THIRD_PARTY_BLINK_RENDERER_CORE_PAINT_SANDIUM_BRAND_CONTRAST_H_
