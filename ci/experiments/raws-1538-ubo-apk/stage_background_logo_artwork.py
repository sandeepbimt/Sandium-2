"""Exact RawS #1658 CSS wordmark artwork tint, with no additional UI choice."""
from hashlib import sha256
from pathlib import Path

RENDERER = 'chrome/renderer/chrome_render_frame_observer.cc'
COLORS = 'third_party/blink/renderer/core/dom/sandium_element_colors.cc'
PAINTER = 'third_party/blink/renderer/core/paint/box_painter_base.cc'
FILES = (RENDERER, COLORS, PAINTER)

LOGO_POLICY = r'''// A single, non-repeating fetched asset on a semantically marked leaf link.
// Do not route photos, gradients, textures or child content into this path.
bool LooksLikeBackgroundLogoLink(const Element& element) {
  if (!element.HasTagName(html_names::kATag) || element.hasChildren() ||
      element.GetShadowRoot() || !element.HasClass()) return false;
  const auto& classes = element.ClassNames();
  return classes.Contains(AtomicString("logo")) ||
         classes.Contains(AtomicString("site-logo")) ||
         classes.Contains(AtomicString("site-wordmark")) ||
         classes.Contains(AtomicString("brand-logo"));
}

bool IsBackgroundLogoLayer(const FillLayer& layer) {
  const auto* image = layer.GetImage();
  return !layer.Next() && layer.GetType() == EFillLayerType::kBackground &&
         layer.GetBlendMode() == BlendMode::kNormal &&
         layer.Repeat().x == EFillRepeat::kNoRepeatFill &&
         layer.Repeat().y == EFillRepeat::kNoRepeatFill &&
         image && image->IsImageResource();
}

'''

CHOOSE_ARTWORK = r'''  bool artwork = node.HasHTMLTagName(blink::WebString::FromUtf8("img"));
  // This hint controls the initial editor choice only. Blink separately
  // qualifies a CSS logo's real painted layer before applying a native tint.
  if (!artwork && node.HasHTMLTagName(blink::WebString::FromUtf8("a"))) {
    const std::string classes =
        node.GetAttribute(blink::WebString::FromUtf8("class")).Utf8();
    for (auto name : base::SplitStringPiece(classes, base::kWhitespaceASCII,
                                           base::KEEP_WHITESPACE,
                                           base::SPLIT_WANT_NONEMPTY)) {
      if (name == "logo" || name == "site-logo" || name == "site-wordmark" ||
          name == "brand-logo") {
        artwork = true;
        break;
      }
    }
  }'''


def once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"wrong CSS logo preimage at {old[:100]!r}")
    return source.replace(old, new, 1)


def transform(path: str, s: str) -> str:
    if path == RENDERER:
        s = once(s, '#include "base/strings/string_util.h"',
                 '#include "base/strings/string_split.h"\n'
                 '#include "base/strings/string_util.h"')
        return once(s, '  const bool artwork = node.HasHTMLTagName(blink::WebString::FromUtf8("img"));',
                    CHOOSE_ARTWORK)
    if path == COLORS:
        s = once(s, '#include "third_party/blink/renderer/core/style/filter_operation.h"',
                 '#include "third_party/blink/renderer/core/style/fill_layer.h"\n'
                 '#include "third_party/blink/renderer/core/style/filter_operation.h"\n'
                 '#include "third_party/blink/renderer/core/style/style_image.h"')
        anchor = 'void ApplyArtwork(const Element& element, uint32_t rgb,'
        s = once(s, anchor, LOGO_POLICY + anchor)
        return once(s, '  if (element.HasTagName(html_names::kImgTag)) {',
                    '''  if (element.HasTagName(html_names::kImgTag) ||
      (LooksLikeBackgroundLogoLink(element) &&
       IsBackgroundLogoLayer(builder.AccessBackgroundLayers()))) {''')
    if path == PAINTER:
        s = once(s, '#include "base/containers/adapters.h"',
                 '#include "base/containers/adapters.h"\n#include "cc/paint/color_filter.h"')
        s = once(s, '#include "third_party/blink/renderer/core/dom/document.h"',
                 '#include "third_party/blink/renderer/core/dom/document.h"\n'
                 '#include "third_party/blink/renderer/core/dom/element.h"\n'
                 '#include "third_party/blink/renderer/core/html_names.h"')
        s = once(s, '''    const ImageNodeAnimationInfo* image_node_animation_info) {
  DCHECK(!geometry.TileSize().IsEmpty());''',
                 '''    const ImageNodeAnimationInfo* image_node_animation_info,
    bool manual_artwork_tint) {
  DCHECK(!geometry.TileSize().IsEmpty());''')
        s = once(s, '''    auto image_auto_dark_mode = ImageClassifierHelper::GetImageAutoDarkMode(
        *frame, style, dest_rect, *single_tile_src);''',
                 '''    auto image_auto_dark_mode = manual_artwork_tint
        ? ImageAutoDarkMode::Disabled()
        : ImageClassifierHelper::GetImageAutoDarkMode(
              *frame, style, dest_rect, *single_tile_src);''')
        s = once(s, '''  auto image_auto_dark_mode = ImageClassifierHelper::GetImageAutoDarkMode(
      *frame, style, dest_rect, tiling_info.image_rect);''',
                 '''  auto image_auto_dark_mode = manual_artwork_tint
      ? ImageAutoDarkMode::Disabled()
      : ImageClassifierHelper::GetImageAutoDarkMode(
            *frame, style, dest_rect, tiling_info.image_rect);''')
        s = once(s, '''                              const PhysicalRect& scrolled_paint_rect) {
  // Paint the color first underneath all images''',
                 '''                              const PhysicalRect& scrolled_paint_rect,
                              unsigned sandium_logo_tint = 0) {
  // Paint the color first underneath all images''')
        s = once(s, '''    DrawTiledBackground(document.GetFrame(), context, style, *image, geometry,''',
                 '''    // Restrict the explicit color to the artwork's drawn pixels, not the
    // header or border. SrcIn preserves the asset alpha and antialiased edges.
    const bool tint = sandium_logo_tint && !image->IsOpaque();
    if (tint) {
      context.BeginLayer(cc::ColorFilter::MakeBlend(
          SkColor4f::FromColor(sandium_logo_tint), SkBlendMode::kSrcIn));
    }
    DrawTiledBackground(document.GetFrame(), context, style, *image, geometry,''')
        s = once(s, '''                        &image_animation);
  }
}

bool ShouldApplyBlendOperation''',
                 '''                        &image_animation, tint);
    if (tint) context.EndLayer();
  }
}

bool ShouldApplyBlendOperation''')
        s = once(s, '''  // Fast path for drawing simple color/image backgrounds.
  if (CanUseBottomLayerFastPath(fill_layer_info, bg_paint_context,''',
                 '''  // CSS artwork carries the same non-inherited paint bit as HTML img.
  // An explicitly corrected leaf link may spend one bounded image layer.
  unsigned sandium_logo_tint = 0;
  if (style_.SandiumImageForeground() &&
      &bg_layer == &style_.BackgroundLayers() &&
      fill_layer_info.should_paint_image && !fill_layer_info.is_printing &&
      !bg_paint_context.CellUsingContainerBackground() &&
      rect.Width() <= LayoutUnit(640) && rect.Height() <= LayoutUnit(128)) {
    const auto* element = DynamicTo<Element>(node_);
    if (element && element->HasTagName(html_names::kATag))
      sandium_logo_tint = style_.SandiumImageForeground();
  }

  // Fast path for drawing simple color/image backgrounds.
  if (!sandium_logo_tint &&
      CanUseBottomLayerFastPath(fill_layer_info, bg_paint_context,''')
        return once(s, '''  PaintFillLayerBackground(document_, context, fill_layer_info, node_,
                           paint_timing_layout_object, style_, image.get(),
                           composite_op, geometry, scrolled_paint_rect);''',
                    '''  PaintFillLayerBackground(document_, context, fill_layer_info, node_,
                           paint_timing_layout_object, style_, image.get(),
                           composite_op, geometry, scrolled_paint_rect,
                           sandium_logo_tint);''')
    raise ValueError(f'unknown CSS logo owner: {path}')


def stage(src: Path):
    src = Path(src)
    writes = []
    for name in FILES:
        path = src / name
        raw = path.read_bytes()
        expected = PINS[name]
        if sha256(raw).hexdigest() != expected[0]:
            raise ValueError(f'Unexpected CSS logo source: {name}')
        new = transform(name, raw.decode('utf-8')).encode('utf-8')
        if sha256(new).hexdigest() != expected[1]:
            raise ValueError(f'Unexpected CSS logo postimage: {name}')
        writes.append((path, new))
    for path, new in writes:
        path.write_bytes(new)


# Exact source hashes populated from the #1658 ordered source replay.
PINS = {}
PINS.update({
    'chrome/renderer/chrome_render_frame_observer.cc': ('c0006d0d2e5e55f6169a1daf3ae092d4c35261a2ec94fe2aa175ecf6bddab284', 'f48175c75c6926977089e3ee44b9d143e3a6f977c3b7a98c7d61c085955c9a2b'),
    'third_party/blink/renderer/core/dom/sandium_element_colors.cc': ('a08a764f3ee3a74cab8a0fb73a3f7d4a88f119fd4e0c1b08b7f2396c37424b05', '78dc7cf7f45ea3f2d546d28521d190838cea8646681af07102b0a366fb12421e'),
    'third_party/blink/renderer/core/paint/box_painter_base.cc': ('123bef7ab243c060fc9fdc2c64edd559ba6032cda2547533d7b15a67b213afe3', '9299114d8de1cbe732fe84e833d68891bc444554dd706e3d9bc262dc69dcccb2'),
})
