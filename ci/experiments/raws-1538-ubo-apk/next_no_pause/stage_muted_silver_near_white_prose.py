"""Preserve color accents while normalizing authored cool-white prose."""
from hashlib import sha256
from pathlib import Path
import sys

PATH = Path("third_party/blink/renderer/core/paint/text_painter.cc")
RGB_PREDICATE = """constexpr bool IsSandiumNearWhiteInk(int red, int green, int blue) {
  const int low = std::min({red, green, blue});
  const int high = std::max({red, green, blue});
  // Retain the existing neutral range. Include cool white paper ink, not
  // medium grays, colorful link fills, or pale brand accents.
  return (low >= 232 && high - low <= 3) ||
         (low >= 236 && high - low <= 12);
}
"""
DECLARATION = RGB_PREDICATE + """
bool IsSandiumAuthoredPaperInk(const Color& color) {
  return IsSandiumSrgbColor(color) &&
         IsSandiumNearWhiteInk(color.Red(), color.Green(), color.Blue());
}

"""
START = "    } else if ((IsSandiumPrimaryNeutralText(text_style.current_color) ||"
END = "        text_style.fill_color = off_white;\n    }"
HELPER_ANCHOR = "bool HasSandiumConfidentCharcoalBackdrop(const LayoutObject& text,\n"
MUTED_SHA = "2251df5210e3f12d8cd4758115ba3b90e6934b4d7d5cdb451ac3ef5f8db1ca87"

def replace_once(source, old, new):
    if source.count(old) != 1 or new in source:
        raise ValueError("Unexpected Muted Silver text-painter anchor")
    return source.replace(old, new, 1)

def transform(text):
    if "IsSandiumAuthoredPaperInk(" in text or text.count(START) != 1:
        raise ValueError("Expected unmodified post-Muted-Silver input")
    at = text.index(START)
    until = text.index(END, at) + len(END)
    authored = text[at:until]
    if (authored.count("IsSandiumPrimaryNeutralText(") != 4 or
            "ShouldUseSandiumOffWhite(document, style, paint_info, layout_object)" not in authored or
            "Color::FromRGB(0xc2, 0xc2, 0xc2)" not in authored):
        raise ValueError("Unexpected authored Muted Silver branch")
    text = text[:at] + authored.replace("IsSandiumPrimaryNeutralText(",
                                     "IsSandiumAuthoredPaperInk(") + text[until:]
    return replace_once(text, HELPER_ANCHOR, DECLARATION + HELPER_ANCHOR)

def stage(root):
    target = Path(root) / PATH
    if not target.is_file() or target.is_symlink():
        raise ValueError("Expected reviewed paint source")
    raw = target.read_bytes()
    if sha256(raw).hexdigest() != MUTED_SHA:
        raise ValueError("Unexpected post-Muted-Silver SHA")
    target.write_bytes(transform(raw.decode("utf-8")).encode("utf-8"))
    print("SANDIUM_MUTED_SILVER_NEAR_WHITE_PROSE_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
