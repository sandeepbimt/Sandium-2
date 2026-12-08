"""Do not compute stock popup coordinates/row heights that Sandium overwrites."""
from hashlib import sha256
from pathlib import Path
import sys

TARGET = Path("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/AppMenu.java")
BEFORE = "970362ed75a83cdab51ec8c948d0e5c18208d453d04614c018dd64f082bc3d55"
AFTER = "1f6c8232704de73231d2161adfb7ad726889a524509b15b4309129ce34bd0246"


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected AppMenu geometry anchor: " + old[:100])
    return source.replace(old, new, 1)


def transform(source):
    start = "        int popupHeight = calculateMenuHeight();\n"
    branch = "        // SANDIUM_PAGED_MENU_V1: preserve native list and dispatch for complex/conditional rows.\n"
    condition = "        if (mSandiumModels != null && context.getResources().getConfiguration().smallestScreenWidthDp < 600) {\n"
    for anchor in (start, branch, condition):
        if source.count(anchor) != 1:
            raise ValueError("Unexpected AppMenu geometry branch")
    begin, end = source.index(start), source.index(branch)
    old = source[begin:end]
    if not old.startswith(start) or old.count("int[] popupPosition =") != 1:
        raise ValueError("Unexpected legacy popup geometry")
    legacy = old.replace("int[] popupPosition =", "popupPosition =", 1)
    legacy = "\n".join("    " + ln if ln else "" for ln in legacy.rstrip("\n").split("\n"))
    source = once(source, old + branch + condition, """        int[] popupPosition;
""" + branch + condition + """            // Keep stock no-space reporting, but don't measure native rows for
            // a height we're about to set from the Sandium presenter instead.
            calculateMenuHeight(/* measureItems= */ false);
""")
    source = once(source, """            popupPosition[0] = x;
            popupPosition[1] = visibleDisplayFrame.bottom - inset - height;""",
        """            popupPosition = new int[] {x, visibleDisplayFrame.bottom - inset - height};""")
    source = once(source, """            contentView = menu;
        }
        popup.setContentView(contentView);""", """            contentView = menu;
        } else {
""" + legacy + """
        }
        popup.setContentView(contentView);""")
    source = once(source, """    private int calculateMenuHeight() {
        assert mAdapter != null;""", """    private int calculateMenuHeight() {
        return calculateMenuHeight(/* measureItems= */ true);
    }

    private int calculateMenuHeight(boolean measureItems) {
        assert mAdapter != null;""")
    return once(source, """        // Find the height for each menu item.
""", """        if (!measureItems) return 0;

        // Find the height for each menu item.
""")


def stage(root):
    path = Path(root) / TARGET
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid AppMenu geometry input")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != BEFORE:
        raise ValueError("Unexpected AppMenu geometry preimage")
    revised = transform(raw.decode("utf-8")).encode("utf-8")
    if sha256(revised).hexdigest() != AFTER:
        raise ValueError("Unexpected AppMenu geometry postimage")
    path.write_bytes(revised)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
