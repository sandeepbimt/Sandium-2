"""Remove only the profile-wide uBlock toggle row from Sandium's site Lens."""
from pathlib import Path
import re
import sys

LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")

FIELD = "    private @Nullable UblockToggle mBundledUblockToggle;\n"
CALL = "        configureBundledUblockToggle();\n"
LIFETIME = (
    "        var ublockToggle = mBundledUblockToggle;\n"
    "        mBundledUblockToggle = null;\n"
    "        if (ublockToggle != null) ublockToggle.close();\n"
)
ROW = re.compile(
    r"(?ms)^    private void configureBundledUblockToggle\(\) \{\n"
    r".*?^    \}\n\n(?=    private void configureUblockSiteControls\(\) \{\n)"
)
SHARED_HELPER = "    public static final class UblockToggle {\n"
SITE_CONTROLS = "    private void configureUblockSiteControls() {\n"

def transform(source):
    if any(source.count(a) != 1 for a in (FIELD, CALL, LIFETIME, SHARED_HELPER, SITE_CONTROLS)):
        raise ValueError("Unexpected Lens global-switch or shared-control anchors")
    matches = list(ROW.finditer(source))
    if len(matches) != 1:
        raise ValueError("Unexpected Lens global-switch method boundary")
    row = matches[0].group()
    if not all(guard in row for guard in (
            "new UblockToggle(tab.getProfile()", "mBundledUblockToggle = toggle;",
            "section.addView(row, 1, layout);", "this::configureUblockSiteControls")):
        raise ValueError("Lens row is not the reviewed whole-profile control")
    result = ROW.sub("", source, count=1)
    for anchor in (FIELD, CALL, LIFETIME):
        result = result.replace(anchor, "", 1)
    if ("mBundledUblockToggle" in result or "configureBundledUblockToggle" in result
            or result.count(SHARED_HELPER) != 1 or result.count(SITE_CONTROLS) != 1):
        raise ValueError("Lens cleanup left a dangling reference")
    return result

def stage(root):
    path = root / LENS
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular Lens controller file")
    path.write_text(transform(path.read_text()))
    print("SANDIUM_GLOBAL_UBLOCK_ROW_REMOVED_FROM_LENS", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
