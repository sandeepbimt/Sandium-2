"""Show the existing blue DNS shield beside the Secure DNS control."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

WELCOME = Path("chrome/android/java/src/org/chromium/chrome/browser/firstrun/RawSSetupFirstRunFragment.java")
LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
LAYOUT = Path("chrome/android/java/res/layout/raws_global_shield_sheet.xml")

def one(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Unexpected DNS icon source anchor: {before}")
    return source.replace(before, after, 1)

def welcome(source):
    anchor = "        TextView label = text(R.string.raws_setup_dns, 15, TEXT);"
    source = one(source, anchor, "        addWelcomeIcon(row, R.drawable.raws_lens_dns, 18);\n" + anchor)
    return one(source, "            if (drawable == R.drawable.raws_setup_icon_shield) {",
        """            if (drawable == R.drawable.raws_lens_dns) {
                ink = mStagedDarkPages ? 0xFF82B9FF : 0xFF275DA7;
            } else if (drawable == R.drawable.raws_setup_icon_shield) {""")

def lens_layout(source):
    picker = re.search(r'<Button\b[^<>]*android:id="@\+id/raws_global_shield_dns_picker"[^<>]*/>', source)
    if picker is None:
        raise ValueError("Expected DNS picker in Lens")
    button = one(picker.group(), 'android:drawableStart="@drawable/raws_lens_dns" ', '')
    result = one(source, picker.group(), '''<ImageView
                    android:id="@+id/raws_lens_dns_glyph"
                    android:layout_width="19dp"
                    android:layout_height="19dp"
                    android:layout_marginStart="8dp"
                    android:src="@drawable/raws_lens_dns"
                    android:importantForAccessibility="no"
                    android:focusable="false" />
                ''' + button)
    ET.fromstring(result)
    return result

def lens(source):
    anchor = "        dns.setOnClickListener(view -> showDnsProviderDialog(dns));"
    return one(source, anchor, anchor + """
        mContent.findViewById(R.id.raws_lens_dns_glyph)
                .setOnClickListener(view -> dns.performClick());""")

def stage(root):
    updates = {path: fn((root / path).read_text()) for path, fn in [
        (WELCOME, welcome), (LAYOUT, lens_layout), (LENS, lens),
    ]}
    for path, content in updates.items():
        (root / path).write_text(content)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
