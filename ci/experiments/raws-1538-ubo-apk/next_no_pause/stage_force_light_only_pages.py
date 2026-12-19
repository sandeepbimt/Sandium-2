"""Respect the Sandium user policy over page-level light-only opt-outs.

Run against the #1858 staged Chromium tree. Keep original author declarations,
subtree opt-outs and the preexisting Dark Pages and accessibility controls.
"""
from pathlib import Path
import sys

STYLE = Path("third_party/blink/renderer/core/css")
RESOLVER = STYLE / "resolver/style_resolver.cc"
LONGHANDS = STYLE / "properties/longhands/longhands_custom.cc"

# Blink's initial style gets the page meta flags. The root/body CSS value
# takes a separate cascade path. Change only the inputs to the existing
# scheme decision, not the CSS values exposed to pages.
CHECK = """document.IsInOutermostMainFrame() && document.IsHTMLDocument() &&
      document.Url().ProtocolIsInHttpFamily() &&
      !document.InForcedColorsMode() && !document.BeforePrintingOrPrinting()"""
FLAG_TEST = """flags == (static_cast<ColorSchemeFlags>(ColorSchemeFlag::kLight) |
                static_cast<ColorSchemeFlags>(ColorSchemeFlag::kOnly))"""
ASSIGN = """flags = static_cast<ColorSchemeFlags>(ColorSchemeFlag::kLight);"""

INITIAL = """  builder.SetUsedColorScheme(engine.GetPageColorSchemes(),
                             engine.GetPreferredColorScheme(),
                             engine.GetForceDarkModeEnabled());"""
INITIAL_NEW = f"""  ColorSchemeFlags flags = engine.GetPageColorSchemes();
  const Document& document = GetDocument();
  // Sandium's active Dark Pages setting outranks a page-level light-only hint.
  if (engine.GetForceDarkModeEnabled() && {FLAG_TEST} &&
      {CHECK}) {{
    {ASSIGN}
  }}
  builder.SetUsedColorScheme(flags, engine.GetPreferredColorScheme(),
                             engine.GetForceDarkModeEnabled());"""

VALUE = """  state.StyleBuilder().SetColorScheme(std::move(color_schemes));
  state.StyleBuilder().SetUsedColorScheme(
      flags, document.GetStyleEngine().GetPreferredColorScheme(),
      document.GetStyleEngine().GetForceDarkModeEnabled());"""
VALUE_NEW = f"""  state.StyleBuilder().SetColorScheme(std::move(color_schemes));
  const auto& engine = document.GetStyleEngine();
  const Element* element = state.GetStyledElement();
  // Only page-level CSS can override the user's active Dark Pages policy.
  // Leave controls, component subtrees and embedded documents alone.
  if (engine.GetForceDarkModeEnabled() && {FLAG_TEST} &&
      {CHECK} &&
      (element == document.documentElement() ||
       (element &&
        element->HasTagName(html_names::kBodyTag) &&
        element->parentElement() == document.documentElement())) &&
      !state.IsForPseudoElement()) {{
    {ASSIGN}
  }}
  state.StyleBuilder().SetUsedColorScheme(
      flags, engine.GetPreferredColorScheme(), engine.GetForceDarkModeEnabled());"""

def transform(source, old, new):
    if source.count(old) != 1 or new in source:
        raise ValueError("Sandium force-light-only stage: exact anchor mismatch")
    return source.replace(old, new, 1)

def stage(src):
    changes = {}
    for rel, old, new in ((RESOLVER, INITIAL, INITIAL_NEW),
                          (LONGHANDS, VALUE, VALUE_NEW)):
        path = src / rel
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing regular source: {rel}")
        out = transform(path.read_text(), old, new)
        if rel == LONGHANDS:
            anchor = '#include "third_party/blink/renderer/core/inspector/console_message.h"'
            out = transform(out, anchor,
                            '#include "third_party/blink/renderer/core/html_names.h"\n' + anchor)
        changes[path] = out
    for path, out in changes.items():
        path.write_text(out)
    print("SANDIUM_FORCE_DARK_LIGHT_ONLY_PAGES_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
