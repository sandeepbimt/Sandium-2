"""Final Lens/Menu backdrop: one black window dim, no compositor blur."""
import re
from pathlib import Path
import sys

MENU = Path("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu/AppMenu.java")
LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
DIM = "0.60f"

def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Backdrop source anchor drift: " + old[:95])
    return s.replace(old, new, 1)

def cut(s, pattern):
    s, n = re.subn(pattern, "", s, count=1, flags=re.M | re.S)
    if n != 1:
        raise ValueError("Backdrop geometry source anchor drift: " + pattern[:95])
    return s

def transform(menu, lens):
    # Preserve menu show/resize callbacks, identity guards, and focus policy.
    before = """        if (android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.S
                || mSandiumMenu == null || mSandiumReadOnlyPrivateMenu || !popup.isShowing()) {"""
    after = """        if (mSandiumMenu == null || mSandiumReadOnlyPrivateMenu || !popup.isShowing()) {"""
    menu = replace(menu, before, after)
    a = "        if (manager == null || !manager.isCrossWindowBlurEnabled()) return;"
    b = "            params.setBlurBehindRadius(oldRadius);"
    start, end = menu.index(a), menu.index(b, menu.index(a)) + len(b)
    menu = menu[:start] + """        if (manager == null) return;
        final int oldFlags = params.flags;
        final float oldDim = params.dimAmount;
        if ((oldFlags & WindowManager.LayoutParams.FLAG_DIM_BEHIND) != 0
                && oldDim == """ + DIM + """) return;
        params.flags = oldFlags | WindowManager.LayoutParams.FLAG_DIM_BEHIND;
        params.dimAmount = """ + DIM + """;
        try {
            manager.updateViewLayout(root, params);
        } catch (IllegalArgumentException | WindowManager.BadTokenException e) {
            // A closing/detached popup must not leak changed window attributes.
            params.flags = oldFlags;
            params.dimAmount = oldDim;""" + menu[end:]

    # Keep Lens' single sheet surface and native window dismissal. The
    # transparent internal scrim still handles outside taps, not tint.
    lens = replace(lens, "            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND);\n", "")
    lens = replace(lens, "| android.view.WindowManager.LayoutParams.FLAG_BLUR_BEHIND);",
                   "| android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND);")
    lens = replace(lens, """            // The native sheet reports its visible height each animation frame.
            attrs.setBlurBehindRadius(0);""",
                   "            attrs.dimAmount = " + DIM + ";")
    lens = replace(lens, "            if (manager == null || !manager.isCrossWindowBlurEnabled()) return false;",
                   "            if (manager == null) return false;")
    lens = replace(lens, """        private final int mFullBlurRadiusPx;
        private int mLastBlurRadiusPx;
""", "")
    lens = replace(lens, """            mFullBlurRadiusPx =
                    Math.round(22f * activity.getResources().getDisplayMetrics().density);
""", "")
    lens = cut(lens, r"^            @Override public void onSheetOffsetChanged\(float heightFraction, float offsetPx\) \{\n.*?^            \}\n\n")
    lens = cut(lens, r"^        static int visibleBlurRadius\(int fullRadiusPx, float visibleFraction\) \{\n.*?^        \}\n\n")
    lens = cut(lens, r"^        private void updateBackdropBlur\(float visibleFraction\) \{\n.*?^        \}\n\n")
    # The older Lens stage included a final update on content removal;
    # the shared native Menu exit stage may already have removed it.
    lens = lens.replace("                    updateBackdropBlur(0f);\n", "")
    lens = lens.replace("LensBlurWindow", "LensDimWindow")
    lens = lens.replace("// Do not ramp the radius in Java or clear it before removal.",
                        "// Let WindowManager clear the dim with the window.")
    lens = lens.replace("    // The window that draws the Lens surface owns its blur, so there is no moving blur crop.",
                        "    // Dim behind the Lens window without changing or capturing the page.")
    for s in (menu,lens):
        for illegal in ("FLAG_BLUR_BEHIND", "getBlurBehindRadius", "setBlurBehindRadius",
                        "isCrossWindowBlurEnabled", "updateBackdropBlur"):
            if illegal in s:
                raise ValueError("Unexpected active blur API: " + illegal)
    return menu, lens

def stage(root):
    paths = [root / MENU, root / LENS]
    if any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError("Backdrop stages must use existing reviewed Android sources")
    staged = transform(*(p.read_text(encoding="utf-8") for p in paths))
    for p, text in zip(paths, staged, strict=True):
        p.write_text(text, encoding="utf-8")
    print("SANDIUM_LENS_MENU_DIM_ONLY_STAGED", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
