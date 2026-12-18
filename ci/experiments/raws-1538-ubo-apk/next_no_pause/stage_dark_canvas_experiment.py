"""Apply only the evaluated primary-canvas Dark Pages experiment."""
from hashlib import sha256
from pathlib import Path
import sys

PATH = Path("third_party/blink/renderer/core/paint/view_painter.cc")
BEFORE = "ef647e9b6cf23c8fa002fa9b97312f5037e0b07f1741b9cb874717eee5ba7d41"
ANCHOR = """  if (combined_background_color != frame_view.BaseBackgroundColor())
    context.GetPaintController().SetFirstPainted();"""
GUARD = """#if BUILDFLAG(IS_ANDROID)
  // Normalize only a flat document canvas; no dependence on late DOM
  // classification. Leave foreground, layers and accent surfaces alone.
  const auto* settings = document.GetSettings();
  if (settings && settings->GetForceDarkModeEnabled() &&
      document.IsInOutermostMainFrame() && !document.IsInitialEmptyDocument() &&
      (document.IsHTMLDocument() || document.IsXHTMLDocument()) &&
      !document.IsMediaDocument() && !document.IsImageDocument() &&
      !document.IsPluginDocument() && !document.Printing() &&
      !document.InForcedColorsMode() &&
      (document.Url().ProtocolIs("https") || document.Url().ProtocolIs("http")) &&
      !context.IsAutoDarkModePaused() &&
      !style.SandiumManualColorOverride() &&
      !painted_separate_backdrop &&
      !painted_separate_effect && !should_draw_background_in_separate_buffer &&
      !background_layers.AnyLayerHasImage() &&
      root_element_background_color.IsOpaque() &&
      (root_element_background_color.GetColorSpace() ==
           Color::ColorSpace::kSRGBLegacy ||
       root_element_background_color.GetColorSpace() == Color::ColorSpace::kSRGB)) {
    const int red = root_element_background_color.Red();
    const int green = root_element_background_color.Green();
    const int blue = root_element_background_color.Blue();
    const int min_channel = std::min({red, green, blue});
    const int max_channel = std::max({red, green, blue});
    const auto host = document.Url().Host();
    const bool google =
        host.starts_with("google.") || host.contains(".google.");
    const bool authored_dark = !style.ForceDark() &&
        min_channel >= 18 && max_channel <= 48 &&
        max_channel - min_channel <= 10;
    const bool cool_authored_paper = !style.ForceDark() && !google &&
        red <= 28 && green <= 38 && blue <= 64 &&
        blue >= green + 10 && blue >= red + 14;
    const bool converted_paper = style.ForceDark() && !google &&
        min_channel >= 224 && max_channel - min_channel <= 32;
    const bool authored_document_reading_paper =
        !style.ForceDark() && !google && style.DarkColorScheme() &&
        SandiumSubtleCoolPaperRgb(red, green, blue) &&
        SandiumHasDocumentReadingMain(document);
    if (authored_dark || cool_authored_paper || converted_paper ||
        authored_document_reading_paper) {
      const int level = google ? 18 : 16;
      combined_background_color = Color::FromRGB(level, level, level);
      auto_dark_mode = AutoDarkMode::Disabled();
    }
  }
#endif

"""

PROOF = '// A muted slate gap between the existing neutral and strongly cool\n// authored paper ranges. Never inspect DOM outside this very narrow band.\nconstexpr bool SandiumSubtleCoolPaperRgb(int red, int green, int blue) {\n  return red >= 18 && red <= 36 && blue <= 48 &&\n         blue - red >= 11 && blue - red <= 16 &&\n         green - red >= 2 && green - red <= 6 &&\n         blue - green >= 6 && blue - green <= 10;\n}\n\nbool SandiumCanvasPlainNode(const Element& element) {\n  const auto& role = element.FastGetAttribute(html_names::kRoleAttr);\n  return (role.IsNull() || role.empty()) && !element.IsInShadowTree() &&\n         !element.FastHasAttribute(html_names::kContenteditableAttr);\n}\n\nbool SandiumCanvasTransparentShell(const Element& element) {\n  if (!SandiumCanvasPlainNode(element) ||\n      !(element.HasTagName(html_names::kDivTag) ||\n        element.HasTagName(html_names::kSectionTag))) {\n    return false;\n  }\n  const auto* style = element.GetComputedStyle();\n  if (!style || style->SandiumManualColorOverride() || style->HasBackgroundImage() ||\n      style->HasNonInitialOpacity() || style->HasTransform() ||\n      style->HasBlendMode() || style->HasFilter() || style->HasBackdropFilter() ||\n      style->HasMask() || style->HasClipPath() || style->HasBorderRadius() ||\n      !style->IsOverflowVisibleAlongBothAxes()) {\n    return false;\n  }\n  return style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())\n      .IsFullyTransparent();\n}\n\nconst Element* SandiumCanvasFindMain(const Element& scope,\n                                    unsigned depth,\n                                    unsigned& budget) {\n  if (depth == 0)\n    return nullptr;\n  for (const Element* child = ElementTraversal::FirstChild(scope);\n       child && budget; child = ElementTraversal::NextSibling(*child)) {\n    --budget;\n    if (child->HasTagName(html_names::kMainTag) && SandiumCanvasPlainNode(*child))\n      return child;\n    // Avoid walking extensive sidebars and table of contents. Shells may\n    // scroll; this path only locates the semantic main, not its background.\n    if (SandiumCanvasPlainNode(*child) &&\n        (child->HasTagName(html_names::kDivTag) ||\n         child->HasTagName(html_names::kSectionTag))) {\n      if (const Element* main = SandiumCanvasFindMain(*child, depth - 1, budget))\n        return main;\n    }\n  }\n  return nullptr;\n}\n\nbool SandiumCanvasReadHeadingProse(const Element& scope,\n                                  unsigned depth,\n                                  unsigned& budget,\n                                  bool& heading,\n                                  unsigned& paragraphs,\n                                  bool allow_article) {\n  if (depth == 0)\n    return false;\n  for (const Element* child = ElementTraversal::FirstChild(scope);\n       child && budget; child = ElementTraversal::NextSibling(*child)) {\n    --budget;\n    if (!SandiumCanvasPlainNode(*child))\n      continue;\n    if (child->HasTagName(html_names::kH1Tag) && child->hasChildren()) {\n      heading = true;\n    } else if (child->HasTagName(html_names::kPTag) && child->hasChildren()) {\n      ++paragraphs;\n    } else if (SandiumCanvasTransparentShell(*child)) {\n      if (SandiumCanvasReadHeadingProse(*child, depth - 1, budget, heading,\n                                      paragraphs, allow_article)) {\n        return true;\n      }\n    } else if (allow_article && child->HasTagName(html_names::kArticleTag)) {\n      // Never combine several news-card ARTICLE subtrees to manufacture\n      // one reading region. An ARTICLE has to prove its own heading/prose.\n      bool local_heading = false;\n      unsigned local_paragraphs = 0;\n      if (SandiumCanvasReadHeadingProse(*child, depth - 1, budget, local_heading,\n                                      local_paragraphs, false)) {\n        return true;\n      }\n    }\n    if (heading && paragraphs >= 2)\n      return true;\n  }\n  return false;\n}\n\nbool SandiumHasDocumentReadingMain(const Document& document) {\n  const auto* body = document.body();\n  if (!body || !body->HasTagName(html_names::kBodyTag))\n    return false;\n  unsigned find_budget = 48;\n  const Element* main = SandiumCanvasFindMain(*body, 6, find_budget);\n  if (!main)\n    return false;\n  unsigned prove_budget = 48;\n  bool heading = false;\n  unsigned paragraphs = 0;\n  return SandiumCanvasReadHeadingProse(*main, 8, prove_budget, heading, paragraphs,\n                                      /*allow_article=*/true);\n}\n'

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected exact Blink canvas anchor: " + repr(old))
    return text.replace(old, new, 1)


def transform(text):
    if sha256(text.encode()).hexdigest() != BEFORE:
        raise ValueError("Wrong pinned Blink view_painter.cc preimage")
    first_include = '#include "third_party/blink/renderer/core/paint/view_painter.h"'
    text = once(text, first_include, first_include + "\n\n#include <algorithm>")
    header = '#include "base/containers/adapters.h"'
    text = once(text, header, header + '\n#include "build/build_config.h"')
    for include in (
        '#include "third_party/blink/renderer/core/css/properties/longhands.h"',
        '#include "third_party/blink/renderer/core/dom/element_traversal.h"',
        '#include "third_party/blink/renderer/core/html/html_element.h"',
        '#include "third_party/blink/renderer/core/html_names.h"',
    ):
        if include not in text:
            text = once(text, header, header + "\n" + include)
    ns = "namespace blink {\n"
    text = once(text, ns, ns + "\n#if BUILDFLAG(IS_ANDROID)\nnamespace {\n" +
                PROOF + "}  // namespace\n#endif\n")
    return once(text, ANCHOR, GUARD + ANCHOR)


def stage(root):
    target = Path(root) / PATH
    if target.is_symlink() or not target.is_file():
        raise ValueError("Unexpected Blink canvas source path")
    target.write_text(transform(target.read_text()))
    print("SANDIUM_ANDROID_DARK_CANVAS_EXPERIMENT_STAGED", flush=True)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
