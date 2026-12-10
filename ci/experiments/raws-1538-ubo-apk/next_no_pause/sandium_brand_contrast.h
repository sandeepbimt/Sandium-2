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
#include "third_party/blink/renderer/core/dom/sandium_element_colors.h"
#include "third_party/blink/renderer/core/frame/settings.h"
#include "third_party/blink/renderer/core/html_names.h"
#include "third_party/blink/renderer/core/layout/adjust_for_absolute_zoom.h"
#include "third_party/blink/renderer/core/style/computed_style.h"
#include "third_party/blink/renderer/platform/graphics/image.h"
#include "third_party/blink/renderer/platform/weborigin/security_origin.h"

namespace blink::sandium_brand {

inline bool EligibleDocument(const Document& document) {
  const auto* settings = document.GetSettings();
  const auto& url = document.Url();
  const auto host = url.Host();
  return settings && settings->GetForceDarkModeEnabled() &&
         document.IsInOutermostMainFrame() && !document.IsInitialEmptyDocument() &&
         document.IsHTMLDocument() && !document.IsImageDocument() &&
         !document.IsMediaDocument() && !document.IsPluginDocument() &&
         !document.BeforePrintingOrPrinting() && !document.InForcedColorsMode() &&
         (url.ProtocolIs("https") || url.ProtocolIs("http")) &&
         !host.starts_with("google.") && !host.contains(".google.") &&
         !SandiumElementColors::GetIfExists(const_cast<Document&>(document));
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
      target.GetPath() != "/" || !target.User().empty() ||
      !target.Pass().empty()) {
    return false;
  }
  return SecurityOrigin::Create(target)->IsSameOriginWith(
      SecurityOrigin::Create(doc.Url()).get());
}

inline bool IsHeader(const Element& e) {
  return e.HasTagName(html_names::kHeaderTag) ||
         e.FastGetAttribute(html_names::kRoleAttr) == AtomicString("banner");
}

inline bool IsLogoClass(const Element& element) {
  if (!element.HasClass())
    return false;
  const auto& classes = element.ClassNames();
  return classes.Contains(AtomicString("logo")) ||
         classes.Contains(AtomicString("site-logo")) ||
         classes.Contains(AtomicString("site-wordmark")) ||
         classes.Contains(AtomicString("brand-logo"));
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
        s->HasClipPath() || s->HasTransform() || s->SandiumManualColorOverride() ||
        (s->HasBackgroundImage() && !(depth == 0 && owned_background_image))) {
      return false;
    }
    const Color bg = s->VisitedDependentColorFast(GetCSSPropertyBackgroundColor());
    if (bg.IsFullyTransparent())
      continue;
    if (!bg.IsOpaque() ||
        (bg.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
         bg.GetColorSpace() != Color::ColorSpace::kSRGB)) {
      return false;
    }
    const int lo = std::min({bg.Red(), bg.Green(), bg.Blue()});
    const int hi = std::max({bg.Red(), bg.Green(), bg.Blue()});
    return hi - lo <= 10 && (hi <= 44 || (lo >= 235 && s->ForceDark()));
  }
  return false;
}

inline bool EligibleImageAsset(Image& image) {
  if (image.width() <= 0 || image.height() <= 0 ||
      image.width() > 1800 || image.height() > 360 ||
      image.MaybeAnimated() || (!image.IsSVGImage() && !image.IsBitmapImage())) {
    return false;
  }
  return !image.IsOpaque();
}

inline bool IsImageMasthead(const Element& e) {
  if (e.IsInShadowTree())
    return false;
  bool home = false;
  bool logo = e.FastGetAttribute(html_names::kItempropAttr) == AtomicString("logo") ||
              e.FastGetAttribute(html_names::kSrcAttr).ContainsIgnoringAsciiCase("logo");
  unsigned depth = 0;
  for (const Element* p = &e; p && depth < 8; p = p->parentElement(), ++depth) {
    if (IsHeader(*p))
      return home && logo;
    if (p->HasTagName(html_names::kATag)) {
      if (!IsHomeLink(*p))
        return false;
      home = true;
    }
    logo |= IsLogoClass(*p);
  }
  return false;
}

inline bool IsCssMasthead(const Element& e) {
  if (e.IsInShadowTree() || e.GetShadowRoot())
    return false;
  if (IsLogoClass(e) && IsHomeLink(e) && !e.hasChildren()) {
    unsigned depth = 0;
    for (const Element* p = e.parentElement(); p && depth < 7;
         p = p->parentElement(), ++depth) {
      if (IsHeader(*p))
        return true;
    }
  }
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
