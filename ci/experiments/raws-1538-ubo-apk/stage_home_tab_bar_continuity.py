"""Keep the native Home omnibox drawable through the Hub handoff."""
from hashlib import sha256
from pathlib import Path

from stage_native_home_hub_toolbar import TOOLBAR, once

CONTAINER = TOOLBAR.replace("ToolbarPhone.java", "ToolbarControlContainer.java")
PREIMAGES = {TOOLBAR: "822e844a72c40ca049e2740712dace4d4b185d8aadecc801c8fb4a58fe8b829f",
             CONTAINER: "85a135c44a0c5d017ff59d6ac8cab8256f7c1761f40ef33d178a20f9c1be3363"}


def toolbar(s):
    s = once(s, '''    private boolean isRawSFlatTabSwitcherHandoff() {''',
             '''    /** An empty compositor toolbar must use the exact live Sandium surface color. */
    @ColorInt int getRawSNativeHomeHubFallbackColor() {
        return shouldDrawRawSNativeHomeHubRow() ? getRawSFlatBarColor() : Color.TRANSPARENT;
    }

    /**
     * Exact flat-band color for the scoped native Home scene. The scene and the Android
     * toolbar change states independently, so this query must not use our animation phase.
     */
    @ColorInt int getRawSNativeHomeHubSceneColor() {
        return mRawSLegacyCapsuleTrial && !mIsToolbarUiRefactorEnabled
                        && !ChromeFeatureList.sToolbarPhoneAnimationRefactor.isEnabled()
                ? getRawSFlatBarColor()
                : Color.TRANSPARENT;
    }

    private void prepareRawSNativeHomeHubOmnibox() {
        if (mTextureCaptureMode || !shouldDrawRawSNativeHomeHubRow()) return;
        // The ordinary NTP fakebox can drop this coordinator to alpha zero. Native
        // Sandium Home has a real bottom omnibox, including during Hub transitions.
        var location = mLocationBar.getPhoneCoordinator();
        location.getViewForDrawing().setVisibility(View.VISIBLE);
        location.setAlpha(1f);
    }

    private boolean isRawSFlatTabSwitcherHandoff() {''')
    s = once(s, '''    private void updateViewsForTabSwitcherMode() {
        setVisibility(mTabSwitcherState == TAB_SWITCHER ? View.INVISIBLE : View.VISIBLE);''',
             '''    private void updateViewsForTabSwitcherMode() {
        prepareRawSNativeHomeHubOmnibox();
        setVisibility(mTabSwitcherState == TAB_SWITCHER ? View.INVISIBLE : View.VISIBLE);''')
    s = once(s, '''    private void updateNtpTransitionAnimation() {
        // Skip if in or entering tab switcher mode.''',
             '''    private void updateNtpTransitionAnimation() {
        if (shouldDrawRawSNativeHomeHubRow()) {
            prepareRawSNativeHomeHubOmnibox();
            return;
        }
        // Skip if in or entering tab switcher mode.''')
    s = once(s, '''    private boolean isLocationBarCurrentlyShown() {
        return !isLocationBarShownInNtp() || mUrlExpansionFraction > 0;
    }''',
             '''    private boolean isLocationBarCurrentlyShown() {
        return shouldDrawRawSNativeHomeHubRow()
                || !isLocationBarShownInNtp() || mUrlExpansionFraction > 0;
    }''')
    s = once(s, '''            } else if (flatHandoffHasBar) {
                rawSBackingColor = getRawSFlatBarColor();''',
             '''            } else if (flatHandoffHasBar || shouldDrawRawSNativeHomeHubRow()) {
                // Paint the same band even while the compositor catches up to the
                // real omnibox. Never flash a stock color or fill the Hub itself.
                rawSBackingColor = getRawSFlatBarColor();''')
    return s


def container(s):
    return once(s, '''    public int getToolbarBackgroundColor() {
        if (mToolbar == null) return 0;
        return mToolbar.getPrimaryColor();
    }''', '''    public int getToolbarBackgroundColor() {
        if (mToolbar == null) return 0;
        if (mToolbar instanceof ToolbarPhone phone) {
            int backing = phone.getRawSNativeHomeHubFallbackColor();
            if (backing != Color.TRANSPARENT) return backing;
        }
        return mToolbar.getPrimaryColor();
    }

    /** Scoped Hub scene query. Does not alter ordinary browser control capture colors. */
    @androidx.annotation.ColorInt
    public int getRawSNativeHomeHubSceneColor() {
        return mToolbar instanceof ToolbarPhone phone
                ? phone.getRawSNativeHomeHubSceneColor()
                : Color.TRANSPARENT;
    }''')


def stage(src):
    root = Path(src)
    ready = []
    for name, fn in ((TOOLBAR, toolbar), (CONTAINER, container)):
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected Home toolbar owner: " + name)
        data = path.read_bytes()
        if sha256(data).hexdigest() != PREIMAGES[name]:
            raise ValueError("Unexpected #1658 Home toolbar source: " + name)
        ready.append((path, fn(data.decode("utf-8"))))
    for path, result in ready:
        path.write_text(result)
