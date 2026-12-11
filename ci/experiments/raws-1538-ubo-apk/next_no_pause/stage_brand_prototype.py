"""Bound native logo correction to semantic mastheads and image pixels."""
from pathlib import Path
import sys
from stage_fixed_logo_color_filter import exact_stage, once

BASE = "third_party/blink/renderer/core/paint/"
BOX = BASE + "box_painter_base.cc"
IMAGE = BASE + "image_painter.cc"
HEADER = BASE + "sandium_brand_contrast.h"
PRE = {
    BOX: "4947aa560255b7ccad5acc5a151de8718ea7d66b6310c029d1f6847ffe8ffe55",
    IMAGE: "8af22886571da865a70298f51ba4f00702080caedd07749013bd0320fdf1833b",
}
POST = {'third_party/blink/renderer/core/paint/box_painter_base.cc': '408bab464d4242258c93cc2072464f11d34e2927bf38589de45e8f5a4f9ff31d', 'third_party/blink/renderer/core/paint/image_painter.cc': 'aa8796cbae3b4be762d723ebc09e0f67b05ae9dd4a0c0456f5cb7b76d668f035'}
HEADER_SHA = '2b849757097a7f5ffd0f04261e7f861a5aded33800ce206184e6a3cc3bd81f4d'

def include(s):
    anchor = '#include "third_party/blink/renderer/core/paint/paint_auto_dark_mode.h"\n'
    return once(s, anchor, anchor +
                '#if BUILDFLAG(IS_ANDROID)\n'
                '#include "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"\n'
                '#endif\n')

def image(s):
    anchor = '#include "cc/paint/color_filter.h"\n'
    s = include(once(s, anchor, '#include "build/build_config.h"\n' + anchor))
    graphics = '#include "third_party/blink/renderer/platform/graphics/graphics_context.h"\n'
    s = once(s, graphics, graphics +
             '#include "third_party/blink/renderer/platform/graphics/graphics_context_state_saver.h"\n')
    anchor = "  context.DrawImage(\n      *image, decode_mode, image_auto_dark_mode,"
    s = once(s, anchor, '''#if BUILDFLAG(IS_ANDROID)
  sk_sp<cc::ColorFilter> automatic_filter;
  GraphicsContextStateSaver automatic_clip(context, false);
  const auto& style = layout_image_.Style();
  if (!image_foreground && !context.IsAutoDarkModePaused() && image_element &&
      image_content &&
      image_content->IsLoaded() &&
      sandium_brand::EligibleCssSize(dest_rect.Width(), dest_rect.Height(), style) &&
      sandium_brand::EligibleDocument(layout_image_.GetDocument()) &&
      sandium_brand::IsImageMasthead(*image_element) &&
      sandium_brand::HasSafeBackdrop(*image_element, style, false) &&
      sandium_brand::EligibleImageAsset(*image, image_content->GetImage())) {
    automatic_filter = cc::ColorFilter::MakeSandiumLogoContrast();
    if (automatic_filter) {
      image_auto_dark_mode = ImageAutoDarkMode::Disabled();
      automatic_clip.Save();
      context.Clip(pixel_snapped_dest_rect);
      context.BeginLayer(automatic_filter);
    }
  }
#endif
''' + anchor)
    return once(s, "  if (image_foreground) context.EndLayer();",
                '''  if (image_foreground) context.EndLayer();
#if BUILDFLAG(IS_ANDROID)
  if (automatic_filter)
    context.EndLayer();
#endif''')

def box(s):
    s = include(s)
    resource_anchor = '#include "third_party/blink/renderer/core/layout/layout_progress.h"\n'
    s = once(s, resource_anchor, resource_anchor +
             '#include "third_party/blink/renderer/core/loader/resource/image_resource_content.h"\n')
    cache_anchor = """    ImageNodeAnimationInfo image_animation =
        CSSImageAnimations::CreateImageNodeAnimationInfo(
            node, info.image ? info.image->CachedImage() : nullptr,
            style.ImageAnimation());"""
    s = once(s, cache_anchor, """    auto* image_content = info.image ? info.image->CachedImage() : nullptr;
    ImageNodeAnimationInfo image_animation =
        CSSImageAnimations::CreateImageNodeAnimationInfo(
            node, image_content, style.ImageAnimation());""")
    anchor = "                              unsigned sandium_logo_tint = 0) {"
    s = once(s, anchor, "                              unsigned sandium_logo_tint = 0,\n"
                        "                              bool sandium_auto_logo = false) {")
    anchor = "    const bool tint = sandium_logo_tint && !image->IsOpaque();"
    s = once(s, anchor, anchor + '''
    sk_sp<cc::ColorFilter> automatic_filter;
#if BUILDFLAG(IS_ANDROID)
    const auto dest = ToPixelSnappedRect(geometry.SnappedDestRect());
    if (sandium_auto_logo && !context.IsAutoDarkModePaused() && !tint &&
        !dest.IsEmpty() && dest.width() <= 1600 &&
        dest.height() <= 320 &&
        sandium_brand::EligibleImageAsset(
            *image, image_content && image_content->IsLoaded()
                        ? image_content->GetImage() : nullptr)) {
      automatic_filter = cc::ColorFilter::MakeSandiumLogoContrast();
    }
#endif''')
    anchor = '''          SkColor4f::FromColor(sandium_logo_tint), SkBlendMode::kSrcIn));
    }
    DrawTiledBackground'''
    s = once(s, anchor, '''          SkColor4f::FromColor(sandium_logo_tint), SkBlendMode::kSrcIn));
    } else if (automatic_filter) {
      artwork_clip.Save();
      context.Clip(ToPixelSnappedRect(geometry.SnappedDestRect()));
      context.BeginLayer(automatic_filter);
    }
    DrawTiledBackground''')
    s = once(s, "                        &image_animation, tint);\n    if (tint) context.EndLayer();",
                "                        &image_animation, tint || automatic_filter);\n"
                "    if (tint || automatic_filter) context.EndLayer();")
    anchor = "  // Fast path for drawing simple color/image backgrounds."
    s = once(s, anchor, '''  bool sandium_auto_logo = false;
#if BUILDFLAG(IS_ANDROID)
  if (!style_.SandiumImageForeground() &&
      &bg_layer == &style_.BackgroundLayers() && !bg_layer.Next() &&
      bg_layer.GetBlendMode() == BlendMode::kNormal &&
      bg_layer.Repeat().x == EFillRepeat::kNoRepeatFill &&
      bg_layer.Repeat().y == EFillRepeat::kNoRepeatFill &&
      fill_layer_info.should_paint_image && !fill_layer_info.is_printing &&
      !bg_paint_context.CellUsingContainerBackground() &&
      sandium_brand::EligibleCssSize(rect.Width(), rect.Height(), style_) &&
      bg_layer.GetImage() && bg_layer.GetImage()->IsImageResource() &&
      bg_layer.GetImage()->IsLoaded() && sandium_brand::EligibleDocument(document_)) {
    const auto* element = DynamicTo<Element>(node_);
    sandium_auto_logo = element && sandium_brand::IsCssMasthead(*element) &&
                         sandium_brand::HasSafeBackdrop(*element, style_, true);
  }
#endif

''' + anchor)
    s = once(s, "  if (!sandium_logo_tint &&\n      CanUseBottomLayerFastPath(",
                "  if (!sandium_logo_tint && !sandium_auto_logo &&\n      CanUseBottomLayerFastPath(")
    return once(s, "                           sandium_logo_tint);",
                "                           sandium_logo_tint, sandium_auto_logo);")

def stage(root):
    from hashlib import sha256
    path = root / HEADER
    payload = Path(__file__).with_name("sandium_brand_contrast.h").read_bytes()
    if path.exists() or path.is_symlink() or sha256(payload).hexdigest() != HEADER_SHA:
        raise ValueError("Unexpected Sandium brand header")
    exact_stage(root, {BOX: box, IMAGE: image}, PRE, POST)
    path.write_bytes(payload)
    print("SANDIUM_AUTO_LOGO_CONTRAST_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
