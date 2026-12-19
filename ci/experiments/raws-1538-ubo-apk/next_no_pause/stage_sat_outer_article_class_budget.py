"""Permit bounded CSS utility classes outside an already identified editorial article."""
from pathlib import Path
import sys

D = Path("third_party/blink/renderer/core/dom/document.cc")

def once(src, old, new):
    if src.count(old) != 1 or new in src:
        raise ValueError(f"Unexpected input: {old[:80]}")
    return src.replace(old, new, 1)

def transform(src):
    src = once(src, "SandiumReadingPath SandiumReadPath(Element& element, const Element& body) {\n"
               "  SandiumReadingPath p;\n  unsigned depth = 24;",
               "SandiumReadingPath SandiumReadPath(Element& element, const Element& body,\n"
               "                                   bool editorial_outer_class_budget = false) {\n"
               "  SandiumReadingPath p;\n  unsigned depth = 24;\n"
               "  unsigned extra_outer_class_units = 4096;")
    src = once(src, '    if (prop == "author" || cls.length() > (named_body ? 384u : 256u) ||',
               """    // Preserve the full deny checks below, including on long outer strings.
    // An already encountered semantic ARTICLE bounds where the editorial
    // extension may spend this budget. The owner and its descendants keep
    // the existing limits; legacy and dark reading modes do not opt in.
    const unsigned base_class_cap = named_body ? 384u : 256u;
    if (cls.length() > base_class_cap) {
      if (!editorial_outer_class_budget || !p.article ||
          !p.article->HasTagName(html_names::kArticleTag) ||
          cls.length() > extra_outer_class_units) {
        p.blocked = true;
        return p;
      }
      extra_outer_class_units -= cls.length();
    }
    if (prop == "author" ||""")
    src = once(src, "      const auto path = SandiumReadPath(element, *document_body);\n"
               "      const bool heading = element.HasTagName(html_names::kH1Tag);",
               "      const auto path = SandiumReadPath(element, *document_body, true);\n"
               "      const bool heading = element.HasTagName(html_names::kH1Tag);")
    return once(src, "const auto title_path = SandiumReadPath(*sandium_editorial_title_, *document_body);",
                "const auto title_path = SandiumReadPath(*sandium_editorial_title_, *document_body, true);")

if __name__ == "__main__":
    d = Path(sys.argv[1]) / D
    if d.is_symlink() or not d.is_file():
        raise ValueError("Missing staged document.cc")
    d.write_text(transform(d.read_text()))
    print("SANDIUM_SAT_OUTER_ARTICLE_CLASS_BUDGET_STAGED", flush=True)
