"""Keep the existing rounded Lens drawable as the sole standard-mode surface."""
from pathlib import Path
import sys

LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
LAYOUT = Path("chrome/android/java/res/layout/raws_global_shield_sheet.xml")
BASE = Path("components/browser_ui/bottomsheet/android")
PKG = Path("src/org/chromium/components/browser_ui/bottomsheet")
CONTENT = BASE / "java" / PKG / "BottomSheetContent.java"
COORD = BASE / "internal/java" / PKG / "BottomSheetCoordinator.java"
VIEW = COORD.with_name("BottomSheetView.java")


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError("Unexpected Lens corner stage anchor: " + anchor[:90])
    return text.replace(anchor, replacement, 1)


def transform(files):
    if files[LAYOUT].count('android:background="@drawable/raws_frozen_shields_rim"') != 1:
        raise ValueError("Lens must already draw its own rounded rim")
    sig = "    boolean swipeToDismissEnabled();\n"
    content = once(files[CONTENT], sig, sig + """
    /** Whether the content supplies the complete panel surface in standard mode. */
    default boolean drawsOwnStandardSheetSurface() {
        return false;
    }
""")
    sig = "    @Override public boolean swipeToDismissEnabled() { return true; }\n"
    lens = once(files[LENS], sig, sig
                + "    @Override public boolean drawsOwnStandardSheetSurface() { return true; }\n")
    coord = once(files[COORD], """    private void configureSheetAppearanceForContent(@Nullable BottomSheetContent content) {
        updateSheetLayoutMode(resolveSheetLayoutMode());""", """    private void configureSheetAppearanceForContent(@Nullable BottomSheetContent content) {
        mView.setContentDrawsOwnStandardSheetSurface(
                content != null && content.drawsOwnStandardSheetSurface());
        updateSheetLayoutMode(resolveSheetLayoutMode());""")
    view = once(files[VIEW], "    private View mSheetBackground;\n",
                "    private View mSheetBackground;\n"
                "    private boolean mContentDrawsOwnStandardSheetSurface;\n")
    marker = "    /**\n     * Sets the accessibility pane title for the sheet view."
    view = once(view, marker, """    void setContentDrawsOwnStandardSheetSurface(boolean ownsSurface) {
        if (mContentDrawsOwnStandardSheetSurface == ownsSurface) return;
        mContentDrawsOwnStandardSheetSurface = ownsSurface;
        updateNativeSheetSurfaceAlpha();
    }

    private void updateNativeSheetSurfaceAlpha() {
        // Keep native layout and hit testing. In Lens only, the stock fill and
        // shadows are underneath a differently rounded drawable and can show
        // through its intentionally transparent corners.
        float alpha = mContentDrawsOwnStandardSheetSurface
                        && mLayoutMode == SheetLayoutMode.STANDARD ? 0f : 1f;
        if (mSheetBackground != null) mSheetBackground.setAlpha(alpha);
        if (mShadowLayer != null) mShadowLayer.setAlpha(alpha);
        if (mFallbackShadowLayer != null) mFallbackShadowLayer.setAlpha(alpha);
    }

""" + marker)
    marker = "        mLayoutMode = mode;\n"
    view = once(view, marker, marker + "        if (mContentDrawsOwnStandardSheetSurface) {\n"
                         "            updateNativeSheetSurfaceAlpha();\n        }\n")
    return {LENS: lens, CONTENT: content, COORD: coord, VIEW: view}


def stage(root):
    root = Path(root)
    rels = (LENS, CONTENT, COORD, VIEW, LAYOUT)
    if any((root / p).is_symlink() or not (root / p).is_file() for p in rels):
        raise ValueError("Missing reviewed Lens surface inputs")
    out = transform({p: (root / p).read_text() for p in rels})
    for rel, text in out.items():
        (root / rel).write_text(text)
    print("SANDIUM_LENS_STANDARD_SURFACE_ONLY", flush=True)


if __name__ == "__main__":
    stage(sys.argv[1])
