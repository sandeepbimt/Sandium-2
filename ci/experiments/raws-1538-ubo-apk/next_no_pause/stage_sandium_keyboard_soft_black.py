"""Use the Muted Silver paper color in the dark phone omnibox, without capture."""
from pathlib import Path
import sys

O = Path("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox")
SCRIM = O / "LocationBarFocusScrimHandler.java"
BIND = O / "suggestions/SuggestionListViewBinder.java"

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected omnibox source: " + old[:90])
    return source.replace(old, new, 1)

def transform(scrim, binder):
    if "SANDIUM_SOFT_BLACK" in scrim or "SANDIUM_SOFT_BLACK" in binder:
        raise ValueError("Soft-black omnibox already staged")
    scrim = once(scrim, "public class LocationBarFocusScrimHandler {",
        """public class LocationBarFocusScrimHandler {
    // Matches non-Google Muted Silver page paper in stage_muted_silver.py.
    public static final int SANDIUM_SOFT_BLACK = 0xff101010;""")
    scrim = once(scrim, "        mScrimModel.set(ScrimProperties.BACKGROUND_COLOR, scrimColor);",
        """        if (!DeviceFormFactor.isNonMultiDisplayContextOnTablet(mContext)
                && !mLocationBarDataProvider.isIncognitoBranded()
                && ColorUtils.inNightMode(mContext)) {
            scrimColor = SANDIUM_SOFT_BLACK;
        }
        mScrimModel.set(ScrimProperties.BACKGROUND_COLOR, scrimColor);""")

    binder = once(binder, "import org.chromium.chrome.browser.omnibox.R;",
        """import org.chromium.chrome.browser.omnibox.LocationBarFocusScrimHandler;
import org.chromium.chrome.browser.omnibox.R;""")
    binder = once(binder, "import org.chromium.ui.modelutil.ListObservable;",
        """import org.chromium.chrome.browser.ui.theme.BrandedColorScheme;
import org.chromium.ui.base.DeviceFormFactor;
import org.chromium.ui.modelutil.ListObservable;""")
    binder = once(binder, "import org.chromium.ui.modelutil.PropertyModelChangeProcessor;",
        """import org.chromium.ui.modelutil.PropertyModelChangeProcessor;
import org.chromium.ui.util.ColorUtils;""")
    binder = once(binder, "        holder.dropdown.setBackgroundColor(backgroundColor);",
        """        var context = holder.container.getContext();
        if (!model.get(SuggestionListProperties.IS_LARGE_SCREEN)
                && !DeviceFormFactor.isNonMultiDisplayContextOnTablet(context)
                && model.get(SuggestionListProperties.COLOR_SCHEME) != BrandedColorScheme.INCOGNITO
                && ColorUtils.inNightMode(context)) {
            backgroundColor = LocationBarFocusScrimHandler.SANDIUM_SOFT_BLACK;
        }
        holder.dropdown.setBackgroundColor(backgroundColor);""")
    return scrim, binder

def stage(root):
    root = Path(root)
    paths = [root / SCRIM, root / BIND]
    if not all(p.is_file() and not p.is_symlink() for p in paths):
        raise ValueError("Missing omnibox sources")
    sources = transform(*(p.read_text() for p in paths))
    for path, source in zip(paths, sources):
        path.write_text(source)
    print("SANDIUM_KEYBOARD_SOFT_BLACK_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
