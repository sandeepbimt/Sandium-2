"""Stage the scoped native-Home toolbar fix immediately after stage_1627_live_ui."""
from hashlib import sha256
from pathlib import Path

TOOLBAR = (
    "chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/top/"
    "ToolbarPhone.java"
)
TOOLBAR_BEFORE = "2aeae292dd5d37e2b0fc15ff381a43cebf51c86aad69baac30df753dc61bb3e8"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Expected one native Home Hub toolbar anchor: " + old)
    return text.replace(old, new, 1)


def toolbar(text):
    text = once(text, """    private boolean isRawSFlatTabSwitcherHandoff() {""", """    /**
     * The live native Home row remains the visual owner until the Hub covers it, and on the
     * way back as it is uncovered. Stock NTP, private tabs and web pages keep their handoff.
     */
    private boolean shouldDrawRawSNativeHomeHubRow() {
        if (!isRawSFlatTabSwitcherHandoff() || isRawSPhoneToolbarOnTop()
                || !canUseRawSPageActions()) {
            return false;
        }
        var tab = getToolbarDataProvider().getTab();
        return tab != null && isRawSUnifiedNativeHome(tab);
    }

    private boolean isRawSFlatTabSwitcherHandoff() {""")
    text = once(text, """        int visibility = !usePageRow ? GONE
                : urlHasFocus() || isInTabSwitcherMode() ? INVISIBLE : VISIBLE;""", """        int visibility = !usePageRow ? GONE
                : urlHasFocus() || (isInTabSwitcherMode() && !shouldDrawRawSNativeHomeHubRow())
                        ? INVISIBLE : VISIBLE;""")
    text = once(text, """                && isRawSUnifiedNativeHome(tab) && !isInTabSwitcherMode();
        boolean isWebShield = canShowRawSAddressShield();""", """                && isRawSUnifiedNativeHome(tab)
                && (!isInTabSwitcherMode() || shouldDrawRawSNativeHomeHubRow());
        boolean isWebShield = canShowRawSAddressShield();""")
    text = once(text, """        // The Hub owns this frame. Do not paint a partial browsing row after
        // its Home/provider buttons have switched out but before it is hidden.
        if (mRawSTabSwitcherPaintHandoff && !mTextureCaptureMode) return;""", """        // Only the bottom native Home row stays complete through the handoff. All other
        // rows keep the existing Hub guard, and the Hub still exclusively owns the overview.
        if (mRawSTabSwitcherPaintHandoff && !mTextureCaptureMode
                && !shouldDrawRawSNativeHomeHubRow()) {
            return;
        }""")
    text = once(text, """        if (inTabSwitcherMode) {
            endUrlFocusAnimation();
            updateViewsForTabSwitcherMode();
        }

        // Since mTabSwitcherState has changed""", """        if (inTabSwitcherMode) {
            endUrlFocusAnimation();
        }
        // On native Home, unhide the real toolbar when EXITING begins, not after the
        // Hub has already exposed its backing. This is still the normal Hub visibility API.
        if (inTabSwitcherMode || shouldDrawRawSNativeHomeHubRow()) {
            updateViewsForTabSwitcherMode();
        }

        // Since mTabSwitcherState has changed""")
    text = once(text, """    public boolean onInterceptTouchEvent(MotionEvent ev) {
        // If the NTP""", """    public boolean onInterceptTouchEvent(MotionEvent ev) {
        // During handoff the retained Home controls are visual only, never tap targets.
        if (shouldDrawRawSNativeHomeHubRow()) return true;
        // If the NTP""")
    return once(text, """    public boolean onTouchEvent(MotionEvent ev) {
        // Forward touch events to the NTP""", """    public boolean onTouchEvent(MotionEvent ev) {
        if (shouldDrawRawSNativeHomeHubRow()) return true;
        // Forward touch events to the NTP""")


def stage(root):
    p = Path(root) / TOOLBAR
    if p.is_symlink() or not p.is_file():
        raise ValueError("Missing native Home Hub toolbar owner")
    before = p.read_bytes()
    if sha256(before).hexdigest() != TOOLBAR_BEFORE:
        raise ValueError("Unexpected ToolbarPhone input for native Home Hub handoff")
    p.write_bytes(toolbar(before.decode("utf-8")).encode("utf-8"))
