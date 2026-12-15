"""Local candidate: keep small book/article prose from shrinking at the 90% fallback."""
from hashlib import sha256
from pathlib import Path
import sys

RES = Path("third_party/blink/renderer/core/css/resolver")
DOM = Path("third_party/blink/renderer/core/dom")
D, H = DOM / "document.cc", DOM / "document.h"
FB, FH = RES / "font_builder.cc", RES / "font_builder.h"
RS, RH = RES / "style_resolver_state.cc", RES / "style_resolver_state.h"
SR = RES / "style_resolver.cc"

POLICY = """constexpr float SandiumFallbackProseScale(float specified_size,
                                        float multiplier,
                                        bool protect_prose) {
  // Never enlarge the author's font. Keep existing sizes below 15 CSS px and
  // stop 90% scaling from pushing a larger font below that reading size.
  if (!protect_prose || multiplier != 0.90f || !(specified_size > 0.0f))
    return multiplier;
  if (specified_size <= 15.0f)
    return 1.0f;
  const float minimum = 15.0f / specified_size;
  return minimum > multiplier ? minimum : multiplier;
}
"""

PINS = {
  FB:"ae85754a748fc199980e638a0ad4f38ad389a4d2576fef56dfcddc2a6696eee3",
  FH:"a7591ab1a338485defab13dde453994339581b9f97c5b37d434fca74eb7d24e5",
  RS:"9802ed7ecfc5ae15b092102a66c1ae55c896fac8cbfe7375c317063f23bd7404",
  RH:"03693a9a9392244f0c39243135350248dbfa07131616d953ff34302c29b1c8ca",
}

def once(s, a, b):
    if s.count(a) != 1 or b in s:
        raise ValueError(f"Expected exact preimage: {a[:100]}")
    return s.replace(a,b,1)

def before(s,a,b):
    return once(s,a,b+a)

def transform(src):
    out=dict(src)
    for p,h in PINS.items():
        if sha256(out[p].encode()).hexdigest()!=h:
            raise ValueError(f"Wrong pinned Chromium source: {p.name}")
    out[D] = before(out[D], "unsigned Document::SandiumTypographyPixels(Element& element) {",
"""bool Document::SandiumProtectFallbackProse(Element& element) const {
  if (!GetSettings() || !GetSettings()->SandiumAutoTypography() ||
      !GetSettings()->GetTextSizeAdjustEnabled() || !GetFrame() ||
      !GetFrame()->IsMainFrame() || InForcedColorsMode() || Printing())
    return false;
  Element* prose = &element;
  for (unsigned depth = 0; !prose->HasTagName(html_names::kPTag); ++depth) {
    if (depth == 4 ||
        !(prose->HasTagName(html_names::kATag) ||
          prose->HasTagName(html_names::kSpanTag) ||
          prose->HasTagName(html_names::kEmTag) ||
          prose->HasTagName(html_names::kStrongTag) ||
          prose->HasTagName(html_names::kBTag) ||
          prose->HasTagName(html_names::kITag)))
      return false;
    if (prose->FastHasAttribute(html_names::kRoleAttr) ||
        prose->FastHasAttribute(html_names::kContenteditableAttr))
      return false;
    prose = prose->parentElement();
    if (!prose)
      return false;
  }
  auto* document_body = body();
  if (!document_body || element.IsInShadowTree())
    return false;
  const auto path = SandiumReadPath(element, *document_body);
  if (path.blocked || path.in_auxiliary_prose)
    return false;
  if (!path.in_header)
    return path.article || path.body || path.named_body;

  // An editorial intro can sit in the article header. Accept only a direct
  // paragraph of plain text after a heading in that header. Leave bylines,
  // mastheads, labels and other header paragraphs on the existing fallback.
  if (!path.article || !path.article->HasTagName(html_names::kArticleTag))
    return false;
  const auto* header = prose->parentElement();
  if (!header || !header->HasTagName(html_names::kHeaderTag))
    return false;
  const auto* text = DynamicTo<Text>(prose->firstChild());
  if (!text || text->nextSibling() || text->data().length() < 120)
    return false;
  const auto* title = ElementTraversal::PreviousSibling(*prose);
  // An article can place a timestamp and a byline between title and lead.
  // Cross at most two plain wrappers, never another paragraph or control.
  for (unsigned i = 0; title && i < 3;
       ++i, title = ElementTraversal::PreviousSibling(*title)) {
    if (title->HasTagName(html_names::kH1Tag))
      return true;
    if (title->FastHasAttribute(html_names::kRoleAttr) ||
        title->FastHasAttribute(html_names::kContenteditableAttr) ||
        !(title->HasTagName(html_names::kDivTag) ||
          title->HasTagName(html_names::kSpanTag))) {
      return false;
    }
  }
  return false;
}

""")
    out[H] = once(out[H], "  unsigned SandiumTypographyPixels(Element&);",
      "  unsigned SandiumTypographyPixels(Element&);\n  bool SandiumProtectFallbackProse(Element&) const;")
    out[RH] = once(out[RH], "  void UpdateFont();",
      "  void UpdateFont();\n  bool SandiumProtectFallbackProse() const;")
    out[RS] = before(out[RS], "void StyleResolverState::UpdateFont() {",
"""bool StyleResolverState::SandiumProtectFallbackProse() const {
  return !IsForPseudoElement() &&
         GetDocument().SandiumProtectFallbackProse(GetElement());
}

""")
    out[RS] = once(out[RS], "  GetFontBuilder().CreateFont(StyleBuilder(), ParentStyle());",
"""  if (!StyleBuilder().GetTextSizeAdjust().IsAuto() &&
      StyleBuilder().GetTextSizeAdjust().Multiplier() == 0.90f &&
      SandiumProtectFallbackProse()) {
    GetFontBuilder().ProtectSandiumFallbackProse();
  }
  GetFontBuilder().CreateFont(StyleBuilder(), ParentStyle());""")
    # Style and cache behavior must remain equivalent even with identical CSS
    # matched declarations in a sidebar and in the story.
    out[SR] = once(out[SR], "  // Used by the StyleAdjuster.\n  inherited_hash ^= HashInt(state.LayoutParentStyle()->Display());",
"""  // Used by the StyleAdjuster.
  inherited_hash ^= HashInt(state.LayoutParentStyle()->Display());
  if (state.SandiumProtectFallbackProse())
    inherited_hash ^= 0x711a8f2du;""")
    out[FH] = once(out[FH],"  void DidChangeTextSizeAdjust();",
      "  void DidChangeTextSizeAdjust();\n  void ProtectSandiumFallbackProse();")
    out[FH] = once(out[FH],"  Document* document_{nullptr};",
      "  Document* document_{nullptr};\n  bool sandium_protect_fallback_prose_ = false;")
    out[FB] = before(out[FB], "float FontBuilder::GetComputedSizeFromSpecifiedSize(",
      "namespace {\n"+POLICY+"}  // namespace\n\n"+"""void FontBuilder::ProtectSandiumFallbackProse() {
  sandium_protect_fallback_prose_ = true;
  DidChangeTextSizeAdjust();
}

""")
    out[FB] = once(out[FB],"      zoom_factor *= builder.GetTextSizeAdjust().Multiplier();",
"""      zoom_factor *= SandiumFallbackProseScale(
          specified_size, builder.GetTextSizeAdjust().Multiplier(),
          sandium_protect_fallback_prose_);""")
    return out

def stage(root):
    paths=(D,H,FB,FH,RS,RH,SR)
    if any((root/p).is_symlink() or not (root/p).is_file() for p in paths):
        raise ValueError("Missing pinned source")
    out=transform({p:(root/p).read_bytes().decode() for p in paths})
    for p,s in out.items():
        (root/p).write_bytes(s.encode())
    print("SANDIUM_AUTO_TYPOGRAPHY_SMALL_PROSE_FALLBACK_STAGED")

if __name__ == "__main__": stage(Path(sys.argv[1]))
