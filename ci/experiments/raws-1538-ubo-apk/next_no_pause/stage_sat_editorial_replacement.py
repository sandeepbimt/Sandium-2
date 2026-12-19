"""Carry a corroborated article identity once across a detached renderer subtree."""
from pathlib import Path
import sys

D = Path("third_party/blink/renderer/core/dom/document.cc")
H = D.with_suffix(".h")
ANCHOR = "bool SandiumEditorialSafePath(Element& element, const Element& body,\n"
HELPERS = r"""// A disconnected editor can be replaced during hydration. Do not size a
// parallel copy or previously styled text, and spend at most one handoff.
bool SandiumMayRebindEditorialOwner(bool already_rebound,
                                   bool title_connected,
                                   bool owner_connected,
                                   bool semantic_article,
                                   const String& saved_title,
                                   const String& saved_url,
                                   const String& new_title,
                                   const String& new_url) {
  return !already_rebound && !title_connected && !owner_connected &&
         semantic_article && !saved_title.empty() && !saved_url.empty() &&
         new_title == saved_title && new_url == saved_url;
}

String SandiumEditorialIdentityTitle(Element& element) {
  unsigned budget = 64;
  String text = SandiumReadingText(element, budget).SimplifyWhiteSpace();
  return text.length() >= 16 && text.length() <= 512 ? text : String();
}

"""
OLD = """          } else if (owner && !sandium_editorial_title_ &&
                     sandium_editorial_title_probes_ && head()) {
            --sandium_editorial_title_probes_;
            if (SandiumMatchesEditorialTitle(element, *head(), !path.article)) {
              sandium_editorial_title_ = &element;"""
NEW = """          } else if (owner && sandium_editorial_title_probes_ && head()) {
            const bool semantic_article =
                owner->HasTagName(html_names::kArticleTag);
            const bool title_connected = sandium_editorial_title_ &&
                sandium_editorial_title_->isConnected();
            const bool owner_connected = sandium_editorial_owner_ &&
                sandium_editorial_owner_->isConnected();
            const bool initial = !sandium_editorial_title_ &&
                                 sandium_editorial_identity_title_.empty();
            const bool could_rebind =
                semantic_article && !title_connected && !owner_connected &&
                !sandium_editorial_rebound_ &&
                !sandium_editorial_identity_title_.empty();
            if (initial || could_rebind)
              --sandium_editorial_title_probes_;
            const String identity_title = (initial || could_rebind) &&
                    semantic_article ? SandiumEditorialIdentityTitle(element)
                                     : String();
            const String identity_url = (initial || could_rebind)
                ? Url().GetString() : String();
            const bool rebind = could_rebind &&
                SandiumMayRebindEditorialOwner(
                    sandium_editorial_rebound_, title_connected,
                    owner_connected, semantic_article,
                    sandium_editorial_identity_title_,
                    sandium_editorial_identity_url_, identity_title,
                    identity_url);
            if ((initial || rebind) &&
                SandiumMatchesEditorialTitle(element, *head(), !path.article)) {
              if (initial) {
                if (semantic_article && !identity_title.empty() &&
                    identity_url.length() <= 2048) {
                  sandium_editorial_identity_title_ = identity_title;
                  sandium_editorial_identity_url_ = identity_url;
                }
              } else {
                sandium_editorial_rebound_ = true;
              }
              sandium_editorial_title_ = &element;"""


def once(source, old, new):
    if source.count(old) != 1 or new in source:
        raise ValueError(f"Unexpected input: {old[:90]}")
    return source.replace(old, new, 1)

def transform(cc, hh):
    cc = once(cc, ANCHOR, HELPERS + ANCHOR)
    cc = once(cc, OLD, NEW)
    hh = once(hh, "  unsigned sandium_editorial_title_probes_ = 8;",
              "  String sandium_editorial_identity_title_;\n"
              "  String sandium_editorial_identity_url_;\n"
              "  bool sandium_editorial_rebound_ = false;\n"
              "  unsigned sandium_editorial_title_probes_ = 8;")
    return cc, hh

if __name__ == "__main__":
    d, h = [Path(sys.argv[1]) / p for p in (D, H)]
    if any(x.is_symlink() or not x.is_file() for x in (d,h)):
        raise ValueError("Missing staged editorial document")
    cc, hh = transform(d.read_text(), h.read_text())
    d.write_text(cc)
    h.write_text(hh)
    print("SANDIUM_SAT_EDITORIAL_REPLACEMENT_STAGED", flush=True)
