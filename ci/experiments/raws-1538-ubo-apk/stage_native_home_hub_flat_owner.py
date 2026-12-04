"""Use the real unified native Home flat toolbar palette throughout Hub handoff."""

from hashlib import sha256
from pathlib import Path

from stage_native_home_hub_scene import PATH
from stage_native_home_hub_toolbar import TOOLBAR, once

PREIMAGES = {
    PATH: "52afbff1e9fe5480fe4a384d56c86f9a8a835f0c834ceb0897429929da163300",
    TOOLBAR: "189f19c980c59ef630e48a1bbf9fabf9ddfc019d3d9690762365bff07d1a4865",
}


def toolbar(s):
    # The actual settled regular native Home row enters useRawSFlatRestingBar():
    # isRawSUnifiedNativeHome requires the same !isLocationBarShownInNtp predicate.
    # Both transition callers must use that identical owner, not a wallpaper/soft sample.
    anchor = """    @ColorInt private int getRawSNativeHomeHubBandColor() {
        // Use the native Home paint sources directly. The ordinary soft-color query
        // necessarily returns transparent while Hub owns the layout transition.
        int color = mRawSHomePaddingSource == null
                ? Color.TRANSPARENT : mRawSHomePaddingSource.getAsInt();
        if (Color.alpha(color) == 255) return color;
        if (usesRawSSlimDarkPalette()) return RAWS_SLIM_BACKING;
        var tab = getToolbarDataProvider().getTab();
        if (tab != null && !tab.isOffTheRecord() && isRawSUnifiedNativeHome(tab)) {
            color = tab.getBackgroundColor();
            if (Color.alpha(color) == 255) return color;
        }
        return getRawSFlatBarColor();
    }
"""
    return once(s, anchor, """    @ColorInt private int getRawSNativeHomeHubBandColor() {
        // Match the settled unified Home row's actual opaque paint. Wallpaper
        // sampling and slim paint belong to the soft path, not this flat row.
        return getRawSFlatBarColor();
    }
""")


def hub(s):
    s = once(s, "import org.chromium.base.Callback;\n",
             "import org.chromium.base.Callback;\nimport org.chromium.base.ContextUtils;\n")
    # Both calls already check regular native Home. Keep the exact current-scope guards.
    old = "View controls = mRootView.getRootView().findViewById(R.id.control_container);"
    if s.count(old) != 2:
        raise ValueError("Unexpected native Home Hub control lookup count")
    s = s.replace(old, "View controls = findRawSHomeToolbarContainer();")
    return once(s, "    private void setRawSHomeZoomBottomColor(\n",
                """    private @Nullable View findRawSHomeToolbarContainer() {
        View controls = mRootView.getRootView().findViewById(R.id.control_container);
        if (controls instanceof ToolbarControlContainer) return controls;

        // The Hub holder can temporarily have a different root from the activity's
        // browser controls. Only consult our own activity, never another window.
        var activity = ContextUtils.activityFromContext(mRootView.getContext());
        if (activity == null || activity.isFinishing() || activity.isDestroyed()) return null;
        View activityControls = activity.findViewById(R.id.control_container);
        return activityControls instanceof ToolbarControlContainer ? activityControls : null;
    }

    private void setRawSHomeZoomBottomColor(
""")


def stage(src):
    root = Path(src)
    output = []
    for name, transform in ((PATH, hub), (TOOLBAR, toolbar)):
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError("Missing regular native Home Hub paint owner: " + name)
        source = p.read_bytes()
        if sha256(source).hexdigest() != PREIMAGES[name]:
            raise ValueError("Unexpected regular native Home Hub paint preimage: " + name)
        output.append((p, transform(source.decode("utf-8")).encode("utf-8")))
    for path, content in output:
        path.write_bytes(content)
