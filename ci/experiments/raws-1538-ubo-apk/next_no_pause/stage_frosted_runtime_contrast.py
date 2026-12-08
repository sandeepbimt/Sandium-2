"""Preserve Frosted readability when Android changes cross-window blur support."""
from hashlib import sha256
from pathlib import Path
import sys

TARGET = Path("chrome/android/java/src/org/chromium/chrome/browser/SandiumFrostedTabsDrawer.java")
BEFORE = "4baa58ae8526e38663ce52a17967168173ae6ddc479601425c2e9be6b4747711"
AFTER = "325e38ade0ab0525548c88f49efae561ff4fab746a42c6af9d54e56ecbfc6631"


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected Frosted capability anchor: " + old[:110])
    return s.replace(old, new, 1)


def transform(s):
    s = once(s, "    private boolean mGlass;\n", """    private boolean mGlass;
    private boolean mGlassEnabled;
    private int mGlassSupportGeneration;
    private java.util.function.@Nullable Consumer<Boolean> mGlassSupportListener;
""")
    s = once(s, "    private void releaseObservers() {\n",
             "    private void releaseObservers() {\n        stopGlassSupportObservation();\n")
    start = """    private void hostRoot(FrameLayout root, boolean glass, boolean gripPreview) {
        Panel panel = mPanel;
        if (panel != null) {
            panel.setBackgroundColor(
                    glass ? color(0xA61B1B1E, 0xB8F4F4F7) : color(0xFF1B1B1E, 0xFFF4F4F7));
        }"""
    s = once(s, start, """    private void updateGlassAppearance() {
        Panel panel = mPanel;
        if (panel != null) {
            panel.setBackgroundColor(mGlassEnabled
                    ? color(0xA61B1B1E, 0xB8F4F4F7) : color(0xFF1B1B1E, 0xFFF4F4F7));
        }
        updateScrimAlpha();
    }

    private void updateScrimAlpha() {
        View scrim = mScrim;
        if (scrim != null) scrim.setAlpha(mProgress * (mGlassEnabled ? GLASS_SCRIM : 1f));
    }

    private void startGlassSupportObservation() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S || mGlassSupportListener != null
                || !mGlass) return;
        WindowManager manager = mActivity.getSystemService(WindowManager.class);
        if (manager == null) return;
        int generation = ++mGlassSupportGeneration;
        java.util.function.Consumer<Boolean> listener = supportsBlur -> {
            if (generation != mGlassSupportGeneration || mGlassSupportListener == null
                    || !mGlass) return;
            TabModel model = currentModel();
            if (model == null || model.isIncognito() || isSecure()) {
                dismissNow();
                return;
            }
            if (mGlassEnabled == supportsBlur) return;
            mGlassEnabled = supportsBlur;
            updateGlassAppearance();
            setBlur(mProgress);
        };
        mGlassSupportListener = listener;
        manager.addCrossWindowBlurEnabledListener(mActivity.getMainExecutor(), listener);
    }

    private void stopGlassSupportObservation() {
        var listener = mGlassSupportListener;
        mGlassSupportListener = null;
        ++mGlassSupportGeneration;
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S || listener == null) return;
        WindowManager manager = mActivity.getSystemService(WindowManager.class);
        if (manager != null) manager.removeCrossWindowBlurEnabledListener(listener);
    }

    private void hostRoot(FrameLayout root, boolean glass, boolean gripPreview) {
        mGlassEnabled = glass;
        if (!glass) stopGlassSupportObservation();
        updateGlassAppearance();""")
    s = once(s, "                if (!mGlassWindow.isShowing()) mGlassWindow.show();",
             "                if (!mGlassWindow.isShowing()) mGlassWindow.show();\n"
             "                startGlassSupportObservation();")
    s = once(s, "        setBlur(mProgress);\n        window.show();",
             "        setBlur(mProgress);\n        window.show();\n        startGlassSupportObservation();")
    s = once(s, "int radius = Math.round(dp(GLASS_BLUR_DP) * (step / (float) GLASS_BLUR_STEPS));",
             "int radius = mGlassEnabled\n"
             "                ? Math.round(dp(GLASS_BLUR_DP) * (step / (float) GLASS_BLUR_STEPS)) : 0;")
    return once(s, """        View scrim = mScrim;
        Panel panel = mPanel;
        if (scrim != null) scrim.setAlpha(mProgress * (mGlass ? GLASS_SCRIM : 1f));""",
        """        Panel panel = mPanel;
        updateScrimAlpha();""")


def stage(root):
    path = Path(root) / TARGET
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid Frosted capability drawer")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != BEFORE:
        raise ValueError("Unexpected Frosted capability preimage")
    result = transform(raw.decode("utf-8")).encode("utf-8")
    if sha256(result).hexdigest() != AFTER:
        raise ValueError("Unexpected Frosted capability postimage")
    path.write_bytes(result)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
