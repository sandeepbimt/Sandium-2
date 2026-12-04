"""Recolor only the Edit and Extensions glyphs in compact and expanded Sandium menus."""
from hashlib import sha256
from pathlib import Path

MENU = ("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/"
        "browser/ui/appmenu/SandiumPagedMenu.java")
PREIMAGE = "da1faee9a673d40a4db49da0ab4d7dae3acfce8b6080885125b69876e5a2ab76"


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected Sandium menu header source: " + old)
    return s.replace(old, new, 1)


def recolor(s):
    s = once(s, "    private final int mHeaderActionColor;\n",
             "    private final int mHeaderActionColor;\n"
             "    private final int mHeaderIconColor;\n")
    s = once(s, "        mHeaderActionColor = palette.getColor(R.color.sandium_menu_header_action);\n",
             "        mHeaderActionColor = palette.getColor(R.color.sandium_menu_header_action);\n"
             "        mHeaderIconColor = nightMode ? 0xFFC5C8CC : 0xFF616873;\n")
    a = s.index("    private View headerIconButton(")
    b = s.index("    private void disableTree(", a)
    header = s[a:b]
    tint = "glyph.setImageTintList(android.content.res.ColorStateList.valueOf(mHeaderActionColor));"
    header = once(header, tint, tint.replace("mHeaderActionColor", "mHeaderIconColor"))
    paint = "mPaint.setColor(mHeaderActionColor);"
    if header.count(paint) != 2:
        raise ValueError("Expected exactly the pencil and puzzle fallback drawables")
    return s[:a] + header.replace(paint, "mPaint.setColor(mHeaderIconColor);") + s[b:]


def stage(src):
    p = Path(src) / MENU
    if p.is_symlink() or not p.is_file():
        raise ValueError("Missing #1662 Sandium menu owner")
    old = p.read_bytes()
    if sha256(old).hexdigest() != PREIMAGE:
        raise ValueError("Wrong #1662 Sandium menu post-motion preimage")
    p.write_bytes(recolor(old.decode()).encode())
