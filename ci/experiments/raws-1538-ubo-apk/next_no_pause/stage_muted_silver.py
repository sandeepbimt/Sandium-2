"""Stage Muted Silver text, base surfaces and semantic reading paper together."""
from hashlib import sha256
from pathlib import Path
import sys

PREFIX = Path("third_party/blink/renderer/core/paint")
EDITS = {
    PREFIX / "text_painter.cc": (
        "547980a226711c20f54b5f8868a9514dd85ee787d90347afb6fc038392e54863",
        [
            ("const auto off_white = Color::FromRGB(0xde, 0xde, 0xde);",
             "const auto off_white = Color::FromRGB(0xc2, 0xc2, 0xc2);"),
            ("graphics_context_.SetFillColor(Color::FromRGB(0xde, 0xde, 0xde));",
             "graphics_context_.SetFillColor(Color::FromRGB(0xc2, 0xc2, 0xc2));"),
            ("    if (IsSandiumPrimaryNeutralText(Color::FromSkColor4f(result))) {",
             "    const Color rendered_text = Color::FromSkColor4f(result);\n"
             "    const auto neutral_in_range = [](const Color& c, int min_value, int max_value) {\n"
             "      if (!IsSandiumSrgbColor(c))\n"
             "        return false;\n"
             "      const int lo = std::min({c.Red(), c.Green(), c.Blue()});\n"
             "      const int hi = std::max({c.Red(), c.Green(), c.Blue()});\n"
             "      return lo >= min_value && hi <= max_value && hi - lo <= 3;\n"
             "    };\n"
             "    // The outer block already required a confident dark backdrop,\n"
             "    // ordinary foreground fill, and no link, manual rule or effect.\n"
             "    if (IsSandiumPrimaryNeutralText(rendered_text) ||\n"
             "        (neutral_in_range(text_style.fill_color, 0, 48) &&\n"
             "         neutral_in_range(rendered_text, 208, 255))) {"),
        ],
    ),
    PREFIX / "box_painter_base.cc": (
        "408bab464d4242258c93cc2072464f11d34e2927bf38589de45e8f5a4f9ff31d",
        [
            ('    const bool is_generic_surface =\n'
             '        !host.starts_with("google.") &&\n'
             '        !host.contains(".google.") && node_ != body && body_style &&',
             '    const bool google_family =\n'
             '        host.starts_with("google.") || host.contains(".google.");\n'
             '    const bool is_generic_surface =\n'
             '        !google_family && node_ != body && body_style &&'),
            ('const int level = is_generic_surface ? 0x1b : 0x12;',
             'const int level = google_family ? 0x12 : (is_generic_surface ? 0x18 : 0x10);'),
        ],
    ),
}

def transform(source, edits):
    for old, new in edits:
        if source.count(old) != 1 or new in source:
            raise ValueError("Unexpected Muted Silver anchor: " + repr(old))
        source = source.replace(old, new, 1)
    return source

HELPER = """#if BUILDFLAG(IS_ANDROID)
constexpr bool SandiumIsPaperRgb(int r, int g, int b) {
  const int lo = std::min({r, g, b});
  const int hi = std::max({r, g, b});
  return lo >= 224 && hi - lo <= 32;
}

// Low-luminance, cool authored paper. Brighter or saturated controls
// never qualify; the caller still requires full-width semantic ownership
// and a flat, similarly colored document canvas.
constexpr bool SandiumIsCoolDarkPaperRgb(int r, int g, int b) {
  return r <= 28 && g <= 38 && b <= 64 && b >= g + 10 && b >= r + 14;
}

// Prove actual broad reading paper without waiting for typography selection or
// a paragraph count. Use only existing paint inputs and small DOM walks.
bool SandiumFlatPaperStyle(const ComputedStyle& style) {
  return !style.SandiumManualColorOverride() && !style.HasBackgroundImage() &&
         !style.HasBorderRadius() && !style.BorderShape() &&
         !style.HasCurrentBackgroundColorAnimation() && !style.HasTransform() &&
         !style.HasNonInitialOpacity() && !style.HasBlendMode() &&
         !style.HasFilter() && !style.HasBackdropFilter() &&
         !style.HasMask() && !style.HasClipPath() &&
         style.IsOverflowVisibleAlongBothAxes();
}

bool SandiumAnonymousPaperWrapper(const Element& element) {
  const auto& role = element.FastGetAttribute(html_names::kRoleAttr);
  return (element.HasTagName(html_names::kDivTag) ||
          element.HasTagName(html_names::kSectionTag)) &&
         (role.IsNull() || role.empty() || role == "article") &&
         !element.IsInShadowTree() &&
         !element.FastHasAttribute(html_names::kContenteditableAttr);
}

bool SandiumMainPaper(const Element& element) {
  const auto& role = element.FastGetAttribute(html_names::kRoleAttr);
  return (element.HasTagName(html_names::kMainTag) &&
          (role.IsNull() || role.empty() || role == "main")) ||
         ((element.HasTagName(html_names::kDivTag) ||
           element.HasTagName(html_names::kSectionTag)) && role == "main");
}

bool SandiumSimilarCoolPaper(const Color& a, const Color& b) {
  return sandium_brand::IsCoolReadingPaperColor(a) &&
         sandium_brand::IsCoolReadingPaperColor(b) &&
         std::abs(a.Red() - b.Red()) <= 24 &&
         std::abs(a.Green() - b.Green()) <= 24 &&
         std::abs(a.Blue() - b.Blue()) <= 24;
}

bool SandiumFirstProseOnPaper(const Element& subject) {
  // A first standalone paragraph is enough. Extra streamed paragraphs,
  // bylines and later sibling sections cannot change this decision.
  const Element* child = ElementTraversal::FirstChild(subject);
  for (unsigned i = 0; child && i < 8;
       ++i, child = ElementTraversal::NextSibling(*child)) {
    if (child->HasTagName(html_names::kPTag))
      return true;
    if (!SandiumAnonymousPaperWrapper(*child))
      continue;
    const Element* nested = ElementTraversal::FirstChild(*child);
    for (unsigned j = 0; nested && j < 4;
         ++j, nested = ElementTraversal::NextSibling(*nested)) {
      if (nested->HasTagName(html_names::kPTag))
        return true;
    }
  }
  return false;
}

bool SandiumStableCoolReadingPaper(const Document& document,
                                   const Element& subject,
                                   const Color& color) {
  const auto* body = document.body();
  if (!body)
    return false;

  // An authored dark MAIN directly inside a matching flat DIV (or the
  // inverse from the parent DIV's draw) is reading paper if the wrapper
  // reaches BODY through transparent, unadorned wrappers. MAIN itself is
  // evidence before its descendants arrive. Do not wait for an ARTICLE.
  const Element* parent = subject.parentElement();
  const Element* wrapper = nullptr;
  if (SandiumMainPaper(subject) && parent &&
      parent->HasTagName(html_names::kDivTag) &&
      SandiumAnonymousPaperWrapper(*parent) &&
      ElementTraversal::FirstChild(*parent) == &subject) {
    const auto* parent_style = parent->GetComputedStyle();
    if (parent_style && SandiumFlatPaperStyle(*parent_style) &&
        SandiumSimilarCoolPaper(color, parent_style->VisitedDependentColorFast(
                                           GetCSSPropertyBackgroundColor()))) {
      wrapper = parent;
    }
  } else if (subject.HasTagName(html_names::kDivTag) &&
             SandiumAnonymousPaperWrapper(subject)) {
    const Element* child = ElementTraversal::FirstChild(subject);
    if (child && SandiumMainPaper(*child) &&
        !child->FastHasAttribute(html_names::kContenteditableAttr)) {
      const auto* child_style = child->GetComputedStyle();
      if (child_style && SandiumFlatPaperStyle(*child_style) &&
          SandiumSimilarCoolPaper(color, child_style->VisitedDependentColorFast(
                                             GetCSSPropertyBackgroundColor()))) {
        wrapper = &subject;
      }
    }
  }
  if (wrapper) {
    const Element* ancestor = wrapper->parentElement();
    for (unsigned i = 0; ancestor && i < 6;
         ++i, ancestor = ancestor->parentElement()) {
      if (ancestor == body)
        return true;
      const auto* style = ancestor->GetComputedStyle();
      if (!SandiumAnonymousPaperWrapper(*ancestor) || !style ||
          !SandiumFlatPaperStyle(*style) ||
          !style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())
               .IsFullyTransparent()) {
        break;
      }
    }
  }

  if (!SandiumAnonymousPaperWrapper(subject))
    return false;
  // A flat DIV or SECTION owned by an ARTICLE can be paper behind prose.
  // Refuse to cross nav, figure, form, role-bearing, independently
  // painted or otherwise decorated ownership boundaries.
  for (unsigned i = 0; parent && parent != body && i < 8;
       ++i, parent = parent->parentElement()) {
    const auto* parent_style = parent->GetComputedStyle();
    if (!parent_style || parent->IsInShadowTree() ||
        parent->FastHasAttribute(html_names::kContenteditableAttr) ||
        !SandiumFlatPaperStyle(*parent_style)) {
      return false;
    }
    const Color background = parent_style->VisitedDependentColorFast(
        GetCSSPropertyBackgroundColor());
    if (!background.IsFullyTransparent() &&
        !SandiumSimilarCoolPaper(color, background)) {
      return false;
    }
    const auto& role = parent->FastGetAttribute(html_names::kRoleAttr);
    if (parent->HasTagName(html_names::kArticleTag)) {
      return (role.IsNull() || role.empty() || role == "article") &&
             SandiumFirstProseOnPaper(subject);
    }
    if (!SandiumAnonymousPaperWrapper(*parent))
      return false;
  }
  return false;
}

// Only admit the solid canvas behind a structurally proven editorial
// index. The rule never alters descendant inks, media or controls, and it
// does not depend on the Auto Typography single-article root.
bool SandiumIndexPlain(const Element& element) {
  const auto& role = element.FastGetAttribute(html_names::kRoleAttr);
  return (role.IsNull() || role.empty()) && !element.IsInShadowTree() &&
         !element.FastHasAttribute(html_names::kContenteditableAttr);
}

bool SandiumEditorialFlatStyle(const ComputedStyle& style) {
  return style.GetPosition() == EPosition::kStatic && SandiumFlatPaperStyle(style);
}

bool SandiumIndexNoDisplacement(const Length& offset) {
  // A relative SECTION can establish the containing block of a skip link
  // without shifting the paper. Accept auto or literal zero CSS pixels;
  // percentages and calculated offsets do not prove position here.
  return offset.IsAuto() || (offset.IsFixed() && offset.Pixels() == 0.0f);
}

bool SandiumIndexTransparent(const Element& element, bool section = false) {
  const auto* style = element.GetComputedStyle();
  if (!style || !SandiumIndexPlain(element) || !SandiumFlatPaperStyle(*style) ||
      !style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())
           .IsFullyTransparent()) {
    return false;
  }
  return style->GetPosition() == EPosition::kStatic ||
         (section && style->GetPosition() == EPosition::kRelative &&
          SandiumIndexNoDisplacement(style->Top()) &&
          SandiumIndexNoDisplacement(style->Right()) &&
          SandiumIndexNoDisplacement(style->Bottom()) &&
          SandiumIndexNoDisplacement(style->Left()));
}

bool SandiumIndexJumpControl(const Element& element) {
  // A same-document skip link and a zero-content jump destination may sit
  // alongside the collection. No arbitrary positioned panel is accepted.
  const auto* style = element.GetComputedStyle();
  if (!style || style->GetPosition() != EPosition::kAbsolute ||
      !SandiumIndexPlain(element))
    return false;
  if (element.HasTagName(html_names::kATag)) {
    const auto& href = element.FastGetAttribute(html_names::kHrefAttr);
    return href.length() > 1 && href.length() <= 128 &&
           href.GetString().starts_with(static_cast<UChar>('#'));
  }
  return element.HasTagName(html_names::kDivTag) && !element.hasChildren() &&
         element.FastHasAttribute(html_names::kIdAttr);
}

String SandiumIndexCardPath(const Element& card, const SecurityOrigin& origin) {
  if (!card.HasTagName(html_names::kDivTag) || !SandiumIndexTransparent(card))
    return String();
  const Element* stamp = ElementTraversal::FirstChild(card);
  const Element* title = stamp ? ElementTraversal::NextSibling(*stamp) : nullptr;
  if (!stamp || !stamp->HasTagName(html_names::kSpanTag) ||
      !SandiumIndexTransparent(*stamp) ||
      !title || !title->HasTagName(html_names::kDivTag) ||
      !SandiumIndexTransparent(*title) || ElementTraversal::NextSibling(*title))
    return String();
  const Element* clock = ElementTraversal::FirstChild(*stamp);
  const Element* heading = ElementTraversal::FirstChild(*title);
  if (!clock || !clock->HasTagName(html_names::kTimeTag) ||
      !clock->hasChildren() || ElementTraversal::FirstChild(*clock) ||
      !SandiumIndexTransparent(*clock) ||
      !heading || !heading->HasTagName(html_names::kH3Tag) ||
      !SandiumIndexTransparent(*heading) || ElementTraversal::NextSibling(*heading))
    return String();
  const Element* link = ElementTraversal::FirstChild(*heading);
  if (!link || !link->HasTagName(html_names::kATag) || !link->hasChildren() ||
      ElementTraversal::FirstChild(*link) || ElementTraversal::NextSibling(*link) ||
      !SandiumIndexTransparent(*link) ||
      link->FastHasAttribute(html_names::kDownloadAttr)) {
    return String();
  }
  const auto& target = link->FastGetAttribute(html_names::kTargetAttr);
  const auto& href = link->FastGetAttribute(html_names::kHrefAttr);
  if ((!target.IsNull() && !target.empty() && target != "_self") ||
      href.IsNull() || href.empty() || href.length() > 512) {
    return String();
  }
  const Document& doc = link->GetDocument();
  const auto url = doc.CompleteURL(href);
  if (!url.IsValid() || !url.ProtocolIsInHttpFamily() ||
      !url.User().empty() || !url.Pass().empty() || url.HasFragmentIdentifier())
    return String();
  const auto path = url.GetPath();
  if (path.empty() || path == "/" || path == doc.Url().GetPath() ||
      !origin.IsSameOriginWith(SecurityOrigin::Create(url).get()))
    return String();
  // Copy the path from the short-lived KURL to establish two distinct
  // document destinations. Query-only variants never count separately.
  return StringView(path).ToString();
}

bool SandiumIsCoolEditorialIndexPaper(const Element& subject,
                                     const Color& color) {
  if (!subject.HasTagName(html_names::kDivTag) || !SandiumIndexPlain(subject))
    return false;
  const Element* section = ElementTraversal::FirstChild(subject);
  if (!section || !section->HasTagName(html_names::kSectionTag) ||
      ElementTraversal::NextSibling(*section) || !SandiumIndexTransparent(*section, true)) {
    return false;
  }

  // Fail early before inspecting card rows unless a second independently
  // painted, matching cool owner exists through flat ordinary wrappers.
  bool shares_paper = false;
  const Element* owner = subject.parentElement();
  for (unsigned depth = 0; owner && depth < 4;
       ++depth, owner = owner->parentElement()) {
    if (!SandiumAnonymousPaperWrapper(*owner) || !SandiumIndexPlain(*owner))
      return false;
    const auto* style = owner->GetComputedStyle();
    if (!style || !SandiumEditorialFlatStyle(*style))
      return false;
    const Color bg =
        style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor());
    if (!bg.IsFullyTransparent()) {
      shares_paper = SandiumSimilarCoolPaper(color, bg);
      break;
    }
  }
  if (!shares_paper)
    return false;

  const Element* contents = nullptr;
  unsigned sections_seen = 0;
  for (const Element* element = ElementTraversal::FirstChild(*section);
       element; element = ElementTraversal::NextSibling(*element)) {
    if (++sections_seen > 4)
      return false;
    if (SandiumIndexJumpControl(*element))
      continue;
    if (contents || !element->HasTagName(html_names::kDivTag) ||
        !SandiumIndexTransparent(*element))
      return false;
    contents = element;
  }
  if (!contents)
    return false;
  const Element* heading = ElementTraversal::FirstChild(*contents);
  const Element* rows = heading ? ElementTraversal::NextSibling(*heading) : nullptr;
  if (!heading || !heading->HasTagName(html_names::kH2Tag) ||
      !heading->hasChildren() || !SandiumIndexTransparent(*heading) ||
      !rows || !rows->HasTagName(html_names::kDivTag) ||
      ElementTraversal::NextSibling(*rows) || !SandiumIndexTransparent(*rows)) {
    return false;
  }

  const auto origin = SecurityOrigin::Create(subject.GetDocument().Url());
  String first;
  unsigned rows_seen = 0;
  for (const Element* row = ElementTraversal::FirstChild(*rows);
       row && rows_seen++ < 6; row = ElementTraversal::NextSibling(*row)) {
    String path = SandiumIndexCardPath(*row, *origin);
    if (path.empty())
      continue;
    if (first.empty()) {
      first = path;
    } else if (first != path) {
      return true;
    }
  }
  return false;
}

bool IsSandiumReadingPaper(const Document& document,
                          const ComputedStyle& style,
                          const Node* node,
                          const Color& color,
                          const FillLayer& layer,
                          const PhysicalRect& rect) {
  if (!node || !IsA<HTMLElement>(node) ||
      !color.IsOpaque() ||
      (color.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
       color.GetColorSpace() != Color::ColorSpace::kSRGB)) {
    return false;
  }
  const bool authored_dark =
      SandiumIsCoolDarkPaperRgb(color.Red(), color.Green(), color.Blue());
  if ((!authored_dark &&
       (!style.ForceDark() ||
        !SandiumIsPaperRgb(color.Red(), color.Green(), color.Blue()))) ||
      !sandium_brand::EligibleDocument(document)) {
    return false;
  }
  const auto& element = To<HTMLElement>(*node);
  const auto& role = element.FastGetAttribute(html_names::kRoleAttr);
  const bool semantic_main =
      element.HasTagName(html_names::kMainTag) && (role.IsNull() || role == "main");
  const bool explicit_main = role == "main" &&
      (element.HasTagName(html_names::kDivTag) ||
       element.HasTagName(html_names::kSectionTag));
  const bool semantic_article =
      element.HasTagName(html_names::kArticleTag) &&
      (role.IsNull() || role == "article");
  if (element.IsInShadowTree() ||
      element.FastHasAttribute(html_names::kContenteditableAttr) ||
      style.SandiumManualColorOverride() ||
      layer.GetType() != EFillLayerType::kBackground || layer.Next() ||
      layer.GetImage() || style.HasBackgroundImage() ||
      layer.Clip() != EFillBox::kBorder ||
      style.HasBorderRadius() || style.BorderShape() ||
      style.HasCurrentBackgroundColorAnimation() || style.HasTransform() ||
      style.HasNonInitialOpacity() || style.HasBlendMode() ||
      style.HasFilter() || style.HasBackdropFilter() ||
      style.HasMask() || style.HasClipPath()) {
    return false;
  }
  const auto* body = document.body();
  const auto* view = document.View();
  if (!body || !view || view->GetLayoutSize().width() <= 0)
    return false;
  const LayoutUnit width(view->GetLayoutSize().width());
  if (rect.Width() > width + LayoutUnit(2))
    return false;
  // This earlier lane is paint-only and never hinges on height reaching a
  // threshold as streaming content grows. Narrow cards still fail closed.
  if (authored_dark && rect.Width() >= width - width / 8 &&
      SandiumFlatPaperStyle(style) &&
      SandiumStableCoolReadingPaper(document, element, color)) {
    return true;
  }
  // Use established editorial structure, independent of Auto Typography.
  if (authored_dark &&
      rect.Width() >= width - width / 10 &&
      rect.Height() >= LayoutUnit(320) &&
      SandiumEditorialFlatStyle(style) &&
      SandiumIsCoolEditorialIndexPaper(element, color)) {
    return true;
  }
  if (rect.Height() < LayoutUnit(320) || rect.Width() < width - width / 10)
    return false;
  // Preserve the previously supported semantic wrapper route. It is not
  // needed by either of the structurally proven early cases above.
  if (authored_dark &&
      sandium_brand::IsConfirmedCoolPaperWrapper(document, element))
    return true;
  if (!semantic_main && !explicit_main && !semantic_article)
    return false;
  // The main surface can sit inside a transparent layout wrapper. A second
  // colored, layered or manually overridden panel is not document paper.
  // A full-width editorial article is paper only inside a unique semantic
  // main owner; do not treat summary cards or nested articles as the canvas.
  const Element* parent = element.parentElement();
  bool main_owner = false;
  for (unsigned i = 0; i < 6 && parent && parent != body;
       ++i, parent = parent->parentElement()) {
    const auto* s = parent->GetComputedStyle();
    const bool semantic_main_owner =
        parent->HasTagName(html_names::kMainTag) ||
        ((parent->HasTagName(html_names::kDivTag) ||
          parent->HasTagName(html_names::kSectionTag)) &&
         parent->FastGetAttribute(html_names::kRoleAttr) == "main");
    const bool cross_main = semantic_article && semantic_main_owner && !main_owner;
    main_owner |= cross_main;
    if (!s || (sandium_brand::IsReadingOrFooterBoundary(*parent) && !cross_main) ||
        s->SandiumManualColorOverride() || s->HasBackgroundImage() ||
        s->HasNonInitialOpacity() || s->HasTransform() || s->HasBlendMode() ||
        s->HasFilter() || s->HasBackdropFilter() || s->HasMask() ||
        s->HasClipPath() ||
        !s->VisitedDependentColorFast(GetCSSPropertyBackgroundColor())
             .IsFullyTransparent()) {
      return false;
    }
  }
  const auto* body_style =
      parent == body && (!semantic_article || main_owner)
          ? body->GetComputedStyle()
          : nullptr;
  if (!body_style || body_style->HasBackgroundImage() ||
      body_style->SandiumManualColorOverride() || body_style->HasNonInitialOpacity() ||
      body_style->HasBlendMode() || body_style->HasFilter() ||
      body_style->HasBackdropFilter() || body_style->HasTransform() ||
      body_style->HasMask() || body_style->HasClipPath())
    return false;
  Color base = body_style->VisitedDependentColorFast(
      GetCSSPropertyBackgroundColor());
  if (base.IsFullyTransparent()) {
    // CSS can propagate a solid root background instead of the transparent
    // body. Require an unmodified, flat root rather than guessing at paper.
    const auto* root = document.documentElement();
    const auto* root_style = root ? root->GetComputedStyle() : nullptr;
    if (!root_style || root_style->HasBackgroundImage() ||
        root_style->SandiumManualColorOverride() ||
        root_style->HasCurrentBackgroundColorAnimation() ||
        root_style->HasNonInitialOpacity() || root_style->HasBlendMode() ||
        root_style->HasFilter() || root_style->HasBackdropFilter() ||
        root_style->HasTransform() || root_style->HasMask() ||
        root_style->HasClipPath()) {
      return false;
    }
    base = root_style->VisitedDependentColorFast(GetCSSPropertyBackgroundColor());
  }
  if (!base.IsOpaque() ||
      (base.GetColorSpace() != Color::ColorSpace::kSRGBLegacy &&
       base.GetColorSpace() != Color::ColorSpace::kSRGB) ||
      !(authored_dark
            ? SandiumIsCoolDarkPaperRgb(base.Red(), base.Green(), base.Blue())
            : SandiumIsPaperRgb(base.Red(), base.Green(), base.Blue()))) {
    return false;
  }
  return std::max({std::abs(color.Red() - base.Red()),
                   std::abs(color.Green() - base.Green()),
                   std::abs(color.Blue() - base.Blue())}) <=
         (authored_dark ? 24 : 8);
}
#endif

"""
BRANCH = """  if (fill_layer_info.should_paint_color &&
      !fill_layer_info.background_forced_to_white &&
      !paint_info.context.IsAutoDarkModePaused() &&
      IsSandiumReadingPaper(document_, style_, node_, color, bg_layer, rect)) {
    fill_layer_info.color = Color::FromRGB(16, 16, 16);
    fill_layer_info.sandium_panel_mapped = true;
  }
"""
HELPER_ANCHOR = "constexpr bool IsSandiumDarkPanelColor("
BRANCH_ANCHOR = "    fill_layer_info.sandium_panel_mapped = true;\n  }\n#endif"

def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Sandium reading paper anchor drift")
    return text.replace(before, after, 1)

def transform_reading_paper(source):
    if "IsSandiumReadingPaper(" in source:
        raise ValueError("Sandium reading paper already staged")
    source = once(source, '#include <algorithm>\n',
                  '#include <algorithm>\n#include <cstdlib>\n')
    traversal = '#include "third_party/blink/renderer/core/dom/element_traversal.h"\n'
    if traversal not in source:
        brand = '#include "third_party/blink/renderer/core/paint/sandium_brand_contrast.h"\n'
        source = once(source, brand, traversal + brand)
    source = once(source, '#if BUILDFLAG(IS_ANDROID)\n' + HELPER_ANCHOR,
                  HELPER + '#if BUILDFLAG(IS_ANDROID)\n' + HELPER_ANCHOR)
    return once(source, BRANCH_ANCHOR,
                BRANCH_ANCHOR.removesuffix('#endif') + BRANCH + '#endif')


def stage(root):
    staged = {}
    for rel, (pin, edits) in EDITS.items():
        target = root / rel
        if target.is_symlink() or not target.is_file():
            raise ValueError("Expected regular reviewed paint source: " + str(rel))
        raw = target.read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("Unexpected #1776 final paint input: " + str(rel))
        source = transform(raw.decode("utf-8"), edits)
        # Both box changes share the same verified original bytes. Prepare all
        # outputs before writing either box or text; no stale second-stage pin.
        if rel == PREFIX / "box_painter_base.cc":
            source = transform_reading_paper(source)
        staged[target] = source.encode("utf-8")
    for target, data in staged.items():
        target.write_bytes(data)
    print("SANDIUM_MUTED_SILVER_PAINT_PATHS_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
