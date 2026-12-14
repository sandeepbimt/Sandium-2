"""Match Lens' live-backdrop host to the shipped Sandium Menu, without editing Menu."""
from pathlib import Path
import re
import sys

LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
BOTTOM = Path("components/browser_ui/bottomsheet/android")
PKG = Path("src/org/chromium/components/browser_ui/bottomsheet")
CONTENT = BOTTOM / "java" / PKG / "BottomSheetContent.java"
CONTROLLER = BOTTOM / "internal/java" / PKG / "BottomSheetControllerImpl.java"
COORDINATOR = CONTROLLER.with_name("BottomSheetCoordinator.java")
MENU = Path("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/browser/ui/appmenu")
APP_MENU = MENU / "AppMenu.java"
PAGED_MENU = MENU / "SandiumPagedMenu.java"

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Missing or ambiguous Lens parity anchor: " + old[:110])
    return text.replace(old, new, 1)

def sole(pattern, text):
    matches = re.findall(pattern, text)
    if len(matches) != 1:
        raise ValueError("Ambiguous Menu parity source: " + pattern)
    return matches[0]

def transform(src):
    lens = src[LENS]
    app_menu, menu = src[APP_MENU], src[PAGED_MENU]
    # Use the final staged Menu values rather than duplicating an independent design.
    radius = sole(r'int radius = Math\.round\(([0-9.]+f) \* root\.getResources\(\)', app_menu)
    close_ms = sole(r'\bPANEL_EXIT_MS\s*=\s*(\d+);', menu)
    open_ms = sole(r'\bPANEL_ENTER_MS\s*=\s*(\d+);', menu)
    floor_ms = sole(r'return Math\.max\((\d+)L, Math\.round\(distance \* fullMs\)\);', menu)
    easing = sole(r'animator\.setInterpolator\(Interpolators\.([A-Z_]+)\);', menu)
    if (radius, open_ms, close_ms, floor_ms, easing) != ("22f", "240", "190", "64", "EMPHASIZED"):
        raise ValueError("Menu motion or radius changed since review")
    if ('attrs.setBlurBehindRadius(Math.round(\n                    ' + radius) not in lens:
        raise ValueError("Lens does not use Menu's live blur radius")
    lens = once(lens, "    @Override public boolean followsSheetGeometryForScrim() { return true; }",
        """    @Override public boolean followsSheetGeometryForScrim() { return !mUsesMenuBackdrop; }
    @Override public boolean usesSandiumMenuBackdrop() { return mUsesMenuBackdrop; }""")
    lens = once(lens, "    private void close() {",
        """    // True only for the live compositor host. Activity-sheet fallback remains unchanged.
    private boolean mUsesMenuBackdrop;

    private void close() {""")
    lens = once(lens, "            var sheet = new RawsGlobalShieldSheet(context, mController, tab);",
        """            var sheet = new RawsGlobalShieldSheet(context, mController, tab);
            sheet.mUsesMenuBackdrop = true;""")
    # The native scrim remains mounted and handles outside taps; only its paint is removed.
    sig = "    boolean swipeToDismissEnabled();"
    content = once(src[CONTENT], sig, sig + """

    /** Live Menu-style backdrop; keep outside-tap handling without a tinted scrim. */
    default boolean usesSandiumMenuBackdrop() {
        return false;
    }""")
    controller = once(src[CONTROLLER], "                    private boolean mScrimFollowsSheet;",
        """                    private boolean mScrimFollowsSheet;
                    private boolean mScrimUsesMenuBackdrop;""")
    controller = once(controller,
        "                        scrimManager.showScrim(scrimProperties, /* animate= */ !mScrimFollowsSheet);",
        """                        mScrimUsesMenuBackdrop =
                                content != null && content.usesSandiumMenuBackdrop();
                        if (mScrimUsesMenuBackdrop) {
                            scrimProperties.set(ScrimProperties.BACKGROUND_COLOR,
                                    android.graphics.Color.TRANSPARENT);
                        }
                        scrimManager.showScrim(scrimProperties,
                                /* animate= */ !mScrimFollowsSheet && !mScrimUsesMenuBackdrop);""")
    controller = once(controller, "scrimProperties, /* animate= */ !mScrimFollowsSheet);\n                            mScrimShown = false;",
        """scrimProperties,
                                    /* animate= */ !mScrimFollowsSheet && !mScrimUsesMenuBackdrop);
                            mScrimUsesMenuBackdrop = false;
                            mScrimShown = false;""")
    coord = src[COORDINATOR]
    anchor = """        mSettleAnimator.setDuration(duration);
        mSettleAnimator.setInterpolator(Interpolators.""" + easing + """);"""
    coord = once(coord, anchor,
        """        if (content != null && content.usesSandiumMenuBackdrop()) {
            float hidden = getSheetHeightForState(SheetState.HIDDEN);
            float travel = getSheetHeightForState(SheetState.FULL) - hidden;
            duration = sandiumMenuBackdropDuration(duration, start, target, hidden, travel,
                    targetState == SheetState.HIDDEN);
        }
""" + anchor)
    anchor = "    static long distanceAwareSettleDuration(long fullDuration, float start,"
    method = """    static long sandiumMenuBackdropDuration(long stock, float start, float target,
            float hidden, float travel, boolean closing) {
        // Only the open and close use the Menu profile; partial expansion stays native.
        if (!Float.isFinite(start) || !Float.isFinite(target) || !Float.isFinite(hidden)
                || !Float.isFinite(travel) || travel <= 0f
                || (!closing && Math.abs(start - hidden) >= 0.5f)) {
            return stock;
        }
        float distance = Math.min(1f, Math.abs(target - start) / travel);
        if (distance == 0f) return 0L;
        return Math.max(FLOORL, Math.round(distance * (closing ? EXIT : ENTER)));
    }

""".replace("FLOOR", floor_ms).replace("EXIT", close_ms).replace("ENTER", open_ms)
    coord = once(coord, anchor, method + anchor)
    return {LENS: lens, CONTENT: content, CONTROLLER: controller, COORDINATOR: coord}

def stage(root):
    root = Path(root)
    paths = (LENS, CONTENT, CONTROLLER, COORDINATOR, APP_MENU, PAGED_MENU)
    for rel in paths:
        path = root / rel
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing reviewed Lens/Menu source: " + str(rel))
    out = transform({p: (root / p).read_text() for p in paths})
    for rel, source in out.items():
        (root / rel).write_text(source)
    print("SANDIUM_LENS_MENU_BACKDROP_PARITY_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
