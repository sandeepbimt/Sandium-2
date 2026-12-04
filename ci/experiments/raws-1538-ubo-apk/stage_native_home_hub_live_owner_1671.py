"""Keep bottom native Home controls owned by the Android row, not a flat Hub view."""
from hashlib import sha256
from pathlib import Path

from stage_native_home_hub_scene import PATH, ANIMATOR, PROVIDER, once

PINS = {
    PATH: ("702b8f9da35b981229117514b374df6e954da470f042432ad03159367bda8d47", "b9b1b64b0e9a8e44c73de8ddcbbc443f8d130720e52f807d0067ea1d60785f03"),
    ANIMATOR: ("eedd0b245973a8a5addd6f174afd6f2e6df6ae94c4c7d189db8cc2fdac6ce3b8", "4560338c742fad315f09d9925984dd86ae7a1a7fac92fe897ee7c2ad8863dcc5"),
    PROVIDER: ("7a68f7ce1b4957b3a28bf13ec31c6653300ec7dda12b6473e4aab459647379d2", "c1e4e76a2d7b9c0f7c4745b25b7b5f039fbb67357c4d4e72260e3bc35de958a0"),
}


def hub(source):
    source = once(source,
                  "                setRawSHomeZoomBottomColor(animatorProvider, mTabModelSelector.getCurrentTab());",
                  "                useRawSHomeLiveBottomControls(animatorProvider, mTabModelSelector.getCurrentTab());")
    source = once(source,
                  "                setRawSHomeZoomBottomColor(animatorProvider, currentTab);",
                  "                useRawSHomeLiveBottomControls(animatorProvider, currentTab);")
    source = once(source, "    private void setRawSHomeZoomBottomColor(",
                  "    private void useRawSHomeLiveBottomControls(")
    return once(source, """        View controls = findRawSHomeToolbarContainer();
        if (controls instanceof ToolbarControlContainer container) {
            provider.setBottomControlsTransitionColor(container.getRawSNativeHomeHubSceneColor());
        }""", """        // Do not tie visual ownership to color/attachment: the native Home
        // toolbar is retained independently, and the destination may not have
        // attached its control container yet when Hub begins to expand.
        provider.useLiveBottomControlsForTransition();""")


def animator(source):
    source = once(source, """    private @ColorInt int mBottomControlsTransitionColor = android.graphics.Color.TRANSPARENT;
    private boolean mCanTintFakeBottomControls;""", """    private boolean mUseLiveBottomControls;
    private boolean mHasBottomPhoneControls;""")
    source = once(source, """    /** Set an optional palette for the visual-only bottom controls in this animation. */
    @Override
    public void setBottomControlsTransitionColor(@ColorInt int color) {
        mBottomControlsTransitionColor = color;
        if (mCanTintFakeBottomControls && mFakeBottomControlsView != null
                && android.graphics.Color.alpha(color) == 255) {
            mFakeBottomControlsView.setBackgroundColor(color);
        }
    }""", """    @Override
    public void useLiveBottomControlsForTransition() {
        mUseLiveBottomControls = true;
        // The data supplier can resolve in the constructor, before HubLayout
        // declares ownership. Do not draw a surrogate even on that path.
        if (shouldUseLiveBottomControls() && mFakeBottomControlsView != null) {
            mFakeBottomControlsView.setVisibility(View.INVISIBLE);
        }
    }

    private boolean shouldUseLiveBottomControls() {
        return mUseLiveBottomControls && mHasBottomPhoneControls;
    }""")
    source = once(source, """        if (animatingHeight > 0) {
            Context context = mHubContainerView.getContext();""", """        mHasBottomPhoneControls = !mIsIncognito && !animationData.isTopToolbar()
                && mAnimationType != HubLayoutAnimationType.EXPAND_NEW_TAB;
        if (animatingHeight > 0 && !shouldUseLiveBottomControls()) {
            Context context = mHubContainerView.getContext();""")
    return once(source, """            // Keep the zoom and scale timing unchanged. Only a regular Sandium
            // native Home provides an opaque override; the stock color is retained
            // for private, web, top-toolbar and all other animations.
            mCanTintFakeBottomControls = !mIsIncognito && !animationData.isTopToolbar();
            if (mCanTintFakeBottomControls
                    && android.graphics.Color.alpha(mBottomControlsTransitionColor) == 255) {
                onSurfaceColor = mBottomControlsTransitionColor;
            }
""", "")


def provider(source):
    return once(source, """    /** Optional color for a visual-only bottom controls surrogate, if supported. */
    default void setBottomControlsTransitionColor(int color) {}""", """    /**
     * Use the existing Android bottom controls for this transition, rather than
     * painting an empty mock toolbar above them. Non-zoom animators need no change.
     */
    default void useLiveBottomControlsForTransition() {}""")


def stage(src):
    outputs = []
    for name, transform in ((PATH, hub), (ANIMATOR, animator), (PROVIDER, provider)):
        path = Path(src) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid Hub transition paint owner: " + name)
        before, after = PINS[name]
        data = path.read_bytes()
        if sha256(data).hexdigest() != before:
            raise ValueError("Unexpected #1671 Hub transition preimage: " + name)
        result = transform(data.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != after:
            raise ValueError("Unexpected Hub transition postimage: " + name)
        outputs.append((path, result))
    for path, result in outputs:
        path.write_bytes(result)
