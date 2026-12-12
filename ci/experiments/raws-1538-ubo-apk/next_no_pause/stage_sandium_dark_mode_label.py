"""Rename only the Appearance setting for dark webpages."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

RES = Path("chrome/android/java/res")
TEXT = RES / "values/raws_main_settings_strings.xml"
VIEW = RES / "xml/appearance_preferences.xml"
ANDROID = "{http://schemas.android.com/apk/res/android}"
CHANGES = {
    'raws_settings_night_mode': (
        'Dark pages', 'Sandium dark mode'),
    'raws_dark_pages_next_load': (
        'Applies when a page loads. Sites can override this in Sandium Lens.',
        'Uses Muted Silver on webpages and a separate theme for Google. Change per site in Sandium Lens.'),
}

def stage(root):
    text = root / TEXT
    view = root / VIEW
    for file in (text, view):
        if not file.is_file() or file.is_symlink():
            raise ValueError("Unexpected dark-mode Appearance resource: " + str(file))
    rows = [n for n in ET.parse(view).iter()
            if n.get(ANDROID + "key") == "raws_parity_night_mode"]
    if len(rows) != 1 or any(
        rows[0].get(ANDROID + attr) != "@string/" + key
        for attr, key in zip(("title", "summary"), CHANGES)):
        raise ValueError("Dark-mode Appearance row bindings changed")
    source = text.read_text(encoding="utf-8")
    for key, (old, new) in CHANGES.items():
        before = f'<string name="{key}">{old}</string>'
        if source.count(before) != 1:
            raise ValueError("Dark-mode Appearance string changed: " + key)
        source = source.replace(before, f'<string name="{key}">{new}</string>', 1)
    ET.fromstring(source)
    text.write_text(source, encoding="utf-8")

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
