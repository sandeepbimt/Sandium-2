"""Opt the Sandium Lens sheet into geometry-driven scrim alpha."""
import sys
from pathlib import Path

SHEET = "chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java"
BOTTOM = "components/browser_ui/bottomsheet/android/"
PKG = "src/org/chromium/components/browser_ui/bottomsheet/"
CONTENT = BOTTOM + "java/" + PKG + "BottomSheetContent.java"
CONTROLLER = BOTTOM + "internal/java/" + PKG + "BottomSheetControllerImpl.java"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Missing or ambiguous Lens scrim preimage: " + old[:120])
    return text.replace(old, new, 1)

def stage(root):
    root = Path(root)
    out = {p: (root / p).read_text() for p in (SHEET, CONTENT, CONTROLLER)}
    public = "    boolean swipeToDismissEnabled();\n"
    out[CONTENT] = replace_once(
        out[CONTENT], public, public + """
    /** Whether the modal scrim alpha matches the sheet's visible travel without a second fade. */
    default boolean followsSheetGeometryForScrim() {
        return false;
    }
""")
    lens = "    @Override public boolean useDistanceAwareSettleAnimation() { return true; }\n"
    out[SHEET] = replace_once(
        out[SHEET], lens, lens
        + "    @Override public boolean followsSheetGeometryForScrim() { return true; }\n")
    controller = out[CONTROLLER]
    controller = replace_once(
        controller,
        "                    private boolean mScrimShown;\n",
        "                    private boolean mScrimShown;\n"
        "                    private boolean mScrimFollowsSheet;\n")
    controller = replace_once(
        controller,
        "                        scrimManager.showScrim(scrimProperties);",
        """                        BottomSheetContent content = mBottomSheet.getCurrentSheetContent();
                        mScrimFollowsSheet =
                                content != null && content.followsSheetGeometryForScrim();
                        // In Lens, the immediately following offset callback supplies the alpha
                        // before draw. Do not start an independent scrim animation to cancel.
                        scrimManager.showScrim(scrimProperties, /* animate= */ !mScrimFollowsSheet);""")
    controller = replace_once(
        controller,
        """                    @Override
                    public void onSheetClosed(@StateChangeReason int reason) {""",
        """                    @Override
                    public void onSheetOffsetChanged(float heightFraction, float offsetPx) {
                        if (!mScrimShown || !mScrimFollowsSheet || !Float.isFinite(heightFraction)) {
                            return;
                        }
                        ScrimManager scrimManager = mScrimManagerSupplier.get();
                        assumeNonNull(scrimManager);
                        scrimManager.setAlpha(Math.max(0f, Math.min(1f, heightFraction)),
                                scrimProperties);
                    }

                    @Override
                    public void onSheetClosed(@StateChangeReason int reason) {""")
    controller = replace_once(
        controller,
        """                            scrimManager.hideScrim(scrimProperties, /* animate= */ true);
                            mScrimShown = false;""",
        """                            scrimManager.hideScrim(
                                    scrimProperties, /* animate= */ !mScrimFollowsSheet);
                            mScrimShown = false;
                            mScrimFollowsSheet = false;""")
    out[CONTROLLER] = controller
    for p, text in out.items():
        (root / p).write_text(text)

if __name__ == "__main__":
    stage(sys.argv[1])
