"""Bind a Settings-family text size icon to the dynamically-created row."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

APPEARANCE = Path('chrome/android/java/src/org/chromium/chrome/browser/appearance/settings/AppearanceSettingsFragment.java')
GNI = Path('chrome/android/chrome_java_resources.gni')
DRAWABLE = 'java/res/drawable/sandium_setting_webpage_text.xml'
VECTOR = '''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp"
    android:viewportWidth="24" android:viewportHeight="24"
    android:tint="@color/sandium_icon_blue">
    <path android:fillColor="@android:color/transparent"
        android:strokeColor="@android:color/white" android:strokeWidth="1.7"
        android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="M3,6 H15 M9,6 V19 M14,11 H21 M17.5,11 V19"/>
</vector>
'''

def once(s, original, replacement):
    if s.count(original) != 1:
        raise ValueError(f'Unexpected Webpage text anchor: {original!r}')
    return s.replace(original,replacement,1)

def stage(root):
    j, g, i = root/APPEARANCE, root/GNI, root/'chrome/android'/DRAWABLE
    if j.is_symlink() or g.is_symlink() or i.is_symlink() or i.exists():
        raise ValueError('Unsafe or already staged Webpage text resource')
    anchor = '        pageText.setTitle(R.string.raws_page_text_title);'
    current = j.read_text()
    assert 'pageText.setIcon(' not in current
    out = once(current,anchor,anchor+'\n        pageText.setIcon(R.drawable.sandium_setting_webpage_text);')
    g_anchor = '  "java/res/drawable/sandium_setting_layers.xml",'
    gn = once(g.read_text(),g_anchor,g_anchor+f'\n  "{DRAWABLE}",')
    ET.fromstring(VECTOR)
    j.write_text(out)
    g.write_text(gn)
    i.write_text(VECTOR)
    print('SANDIUM_WEBPAGE_TEXT_ICON_STAGED',flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
