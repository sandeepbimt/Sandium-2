"""Preserve the established SAT gates, adding corroboration for fluid article owners."""
from pathlib import Path
import sys

D = Path("third_party/blink/renderer/core/dom/document.cc")

OLD_SCHEMA = """String SandiumArticleSchemaHeadline(const Element& head) {
  constexpr unsigned kMaxSchemaCodeUnits = 4096;"""
NEW_SCHEMA = """String SandiumArticleSchemaHeadline(const Element& head,
                                    bool exact_social_pair = false) {
  const unsigned max_schema_code_units = exact_social_pair ? 8192u : 4096u;"""
OLD_TITLE = """  const String schema_title = SandiumArticleSchemaHeadline(head);
  return !schema_title.empty() &&
      (SandiumReadingTitleMatches(candidate, schema_title) ||
       SandiumFormattedHeadlineMatches(candidate, schema_title, publisher, true));"""
NEW_TITLE = """  // Publishers can use different on-page and social titles. Only admit the
  // alternate exact title when bounded, unambiguous article schema separately
  // confirms the OG headline. A real article owner is already required here.
  const bool exact_social_pair =
      exact_twitter && !og_title.empty() && og_title != exact;
  const String schema_title = SandiumArticleSchemaHeadline(head);
  if (!schema_title.empty())
    return (exact_social_pair && schema_title == og_title) ||
           SandiumReadingTitleMatches(candidate, schema_title) ||
           SandiumFormattedHeadlineMatches(candidate, schema_title, publisher, true);
  return exact_social_pair && SandiumArticleSchemaHeadline(head, true) == og_title;"""
GUARD = """bool SandiumHasExplicitSizingConstraint(const Element& element) {"""
FLUID = """bool SandiumAllowsFluidArticleOverflow(const Element& element,
                                     const ComputedStyle& style) {
  if (!element.HasTagName(html_names::kArticleTag) ||
      !style.IsHorizontalWritingMode() ||
      style.Display() != EDisplay::kBlock || style.HasOutOfFlowPosition() ||
      style.OverflowX() != EOverflow::kHidden ||
      style.OverflowY() != EOverflow::kAuto || !style.LogicalHeight().IsAuto() ||
      !style.LogicalMaxHeight().IsNone() || style.HasLineClamp() ||
      style.ContainsAnySize() || style.ContainsPaint())
    return false;
  const auto* parent = element.parentElement();
  const auto* parent_style = parent ? parent->GetComputedStyle() : nullptr;
  return parent_style && parent_style->Display() == EDisplay::kBlock &&
         !parent_style->ContainsAnySize() && !parent_style->ContainsPaint();
}

bool SandiumHasExplicitSizingConstraint(const Element& element,
                                        bool check_fluid_article = false) {"""

def once(src, old, new):
    if src.count(old) != 1 or new in src:
        raise ValueError(f"Unexpected input: {old[:80]}")
    return src.replace(old, new, 1)

def transform(src):
    src = once(src, OLD_SCHEMA, NEW_SCHEMA)
    src = once(src, "text->data().length() > kMaxSchemaCodeUnits", "text->data().length() > max_schema_code_units")
    src = once(src, "if (raw.length() > 8192)", "if (raw.length() > (exact_social_pair ? 12288u : 8192u))")
    src = once(src, OLD_TITLE, NEW_TITLE)
    src = once(src, GUARD, FLUID)
    src = once(src, """        style->OverflowY() == EOverflow::kClip)
      return true;""", """        style->OverflowY() == EOverflow::kClip)
      return !(check_fluid_article && SandiumAllowsFluidArticleOverflow(element, *style));""")
    src = once(src, "bool SandiumEditorialSafePath(Element& element, const Element& body) {",
               "bool SandiumEditorialSafePath(Element& element, const Element& body,\n"
               "                              const Element* editorial_article) {")
    src = once(src, "SandiumEditorialSafePath(element, *document_body))",
               "SandiumEditorialSafePath(element, *document_body, path.article))")
    return once(src, """        cls.GetString().contains("Carousel") ||
        SandiumHasExplicitSizingConstraint(*e))""", """        cls.GetString().contains("Carousel") ||
        SandiumHasExplicitSizingConstraint(*e, e == editorial_article))""")

if __name__ == "__main__":
    d = Path(sys.argv[1]) / D
    if d.is_symlink() or not d.is_file():
        raise ValueError("Missing staged document.cc")
    d.write_text(transform(d.read_text()))
    print("SANDIUM_SAT_CORROBORATED_ARTICLE_STAGED", flush=True)
