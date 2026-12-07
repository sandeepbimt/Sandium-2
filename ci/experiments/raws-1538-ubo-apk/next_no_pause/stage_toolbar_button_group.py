"""Group all phone toolbar slot controls in one Sandium Settings card."""

from pathlib import Path
import sys
import xml.etree.ElementTree as ET

JAVA = Path("chrome/android/java/src/org/chromium/chrome/browser/appearance/settings/AppearanceSettingsFragment.java")
RES = Path("chrome/browser/ui/android/toolbar/java/res/values/raws_address_controls.xml")


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected toolbar button group anchor: {old!r}")
    return text.replace(old, new, 1)


def transform(source):
    return once(source, """        var visible = new androidx.preference.PreferenceCategory(context);
        visible.setTitle(org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_always_visible);
        visible.setOrder(2);
        screen.addPreference(visible);
        var glide = new androidx.preference.PreferenceCategory(context);
        glide.setTitle(org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_glide_up);
        glide.setOrder(3);
        screen.addPreference(glide);""", """        var buttons = new androidx.preference.PreferenceCategory(context);
        buttons.setKey("sandium_toolbar_buttons");
        buttons.setTitle(org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_buttons);
        buttons.setOrder(2);
        screen.addPreference(buttons);""")


def stage(root):
    java, res = root / JAVA, root / RES
    if java.is_symlink() or res.is_symlink():
        raise ValueError("Unexpected toolbar settings source symlink")
    out = transform(java.read_text())
    # Keep the visible-slot and Glide Up affordances without another heading/card break.
    out = once(out, "            (slot == 0 ? visible : glide).addPreference(row);", """            row.setOrder(slot);
            row.setSummary(slot == 0
                    ? org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_always_visible
                    : org.chromium.chrome.browser.toolbar.R.string.raws_toolbar_glide_up);
            buttons.addPreference(row);""")
    out = once(out, "        reset.setOrder(4);\n        screen.addPreference(reset);",
               "        reset.setOrder(4);\n        buttons.addPreference(reset);")
    out = once(out, "        help.setOrder(5);\n        screen.addPreference(help);",
               "        help.setOrder(5);\n        buttons.addPreference(help);")
    resources = res.read_text()
    if ET.fromstring(resources).find("string[@name='raws_toolbar_buttons']") is not None:
        raise ValueError("Toolbar buttons title is already present")
    resources = once(resources, "</resources>",
                     '  <string name="raws_toolbar_buttons">Toolbar buttons</string>\n</resources>')
    ET.fromstring(resources)
    java.write_text(out)
    res.write_text(resources)
    print("SANDIUM_TOOLBAR_BUTTON_GROUP_STAGED", flush=True)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
