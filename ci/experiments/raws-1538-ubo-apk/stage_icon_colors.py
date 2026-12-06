"""ColorOS-inspired ink on Sandium navigation icons, without changing controls."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

APP = Path('chrome/android/java/res')
MENU_ROOT = Path('chrome/browser/ui/android/appmenu/internal/java')
MENU = MENU_ROOT / 'src/org/chromium/chrome/browser/ui/appmenu/SandiumPagedMenu.java'
WELCOME = Path('chrome/android/java/src/org/chromium/chrome/browser/firstrun/RawSSetupFirstRunFragment.java')
# Ink on light and dark surfaces, respectively. Keep the existing blue on controls.
PALETTE = {
    'blue': ('#275DA7', '#82B9FF'),
    'amber': ('#8E5505', '#FFBE62'),
    'mint': ('#16714F', '#66D7A5'),
    'violet': ('#6945A2', '#C6A2FF'),
    'coral': ('#A64038', '#FF9387'),
}
SETTINGS = {
    'blue': 'lens lock shield_globe safe_browsing browser network wifi dns fingerprint tabs site search globe',
    'amber': 'appearance moon home brightness star bookmark lower_bar',
    'mint': 'download folder archive autofill language external cookie cookie_rules',
    'violet': 'layers contrast contrast_adjust palette sliders filters list_edit accessibility group widget',
    'coral': 'play bell history_off delete payment card',
}
LENS = {
    'shield': 'blue', 'lock': 'blue', 'dns': 'blue', 'finger': 'blue', 'wifi': 'blue',
    'moon': 'amber', 'cookie': 'mint', 'brush': 'violet', 'palette': 'violet',
    'history': 'coral', 'trash': 'coral',
}
WEL = {'shield': 'blue', 'ubo': 'blue', 'lock': 'blue', 'wifi': 'blue', 'night': 'amber',
       'cookie': 'mint', 'brush': 'violet', 'blur': 'violet', 'bell': 'coral'}
MENU_ANCHOR = '            if (library(key)) icon.setImageTintList(android.content.res.ColorStateList.valueOf(mAccentColor));'
WELCOME_ANCHOR = '''        bindWelcomePalette(() -> icon.setImageTintList(
                android.content.res.ColorStateList.valueOf(welcomeColor(TEXT))));'''

def exact(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'Unexpected Sandium icon anchor: {old}')
    return s.replace(old, new, 1)

def palette(s, prefix, night):
    return exact(s, '</resources>', ''.join(
        f'    <color name="{prefix}_{key}">{ink[night]}</color>\n'
        for key, ink in PALETTE.items()) + '</resources>')

def menu(s):
    return exact(s, MENU_ANCHOR, '''            int categoryTint = switch (key) {
                case "all_bookmarks_menu_id" -> R.color.sandium_menu_icon_amber;
                case "open_history_menu_id" -> R.color.sandium_menu_icon_coral;
                case "downloads_menu_id" -> R.color.sandium_menu_icon_mint;
                case EXTENSIONS -> R.color.sandium_menu_icon_violet;
                case "preferences_id" -> R.color.sandium_menu_icon_blue;
                default -> 0;
            };
            if (categoryTint != 0 && icon.isEnabled()
                    && !iconModel.get(AppMenuItemProperties.ICON_NO_TINT)
                    && !iconModel.get(AppMenuItemProperties.ICON_SHOW_BADGE)) {
                icon.setImageTintList(android.content.res.ColorStateList.valueOf(
                        getContext().getColor(categoryTint)));
            }''')

def welcome(s):
    # Android's resource symbols are non-final in this target; use comparisons.
    chain = []
    for key, color in WEL.items():
        head = "if" if not chain else "else if"
        chain.append(f'            {head} (drawable == R.drawable.raws_setup_icon_{key}) {{\n'
                     f'                ink = mStagedDarkPages ? 0xFF{PALETTE[color][1][1:]}'
                     f' : 0xFF{PALETTE[color][0][1:]};\n'
                     '            }')
    return exact(s, WELCOME_ANCHOR, """        bindWelcomePalette(() -> {
            int ink = welcomeColor(TEXT);
""" + '\n'.join(chain) + """
            icon.setImageTintList(android.content.res.ColorStateList.valueOf(ink));
        });""")

def stage(root):
    changes = {}
    for night, directory in enumerate(('values', 'values-night')):
        for rel,prefix in ((APP / directory / 'sandium_settings_icon_palette.xml', 'sandium_icon'),
                           (MENU_ROOT / 'res' / directory / 'sandium_menu_colors.xml', 'sandium_menu_icon')):
            p = root / rel
            changes[p] = palette(p.read_text(), prefix, night)
    names = {icon: color for color,glyphs in SETTINGS.items() for icon in glyphs.split()}
    settings = root / APP / 'drawable'
    seen = 0
    for p in sorted(settings.glob('sandium_setting_*.xml')):
        glyph = p.stem.removeprefix('sandium_setting_')
        if glyph in names:
            changes[p] = exact(p.read_text(), '@color/sandium_settings_icon_tint',
                               '@color/sandium_icon_' + names[glyph])
            seen += 1
    if seen < 25:
        raise ValueError('Missing staged Settings icon family')
    for name, color in LENS.items():
        p = settings / f'raws_lens_{name}.xml'
        before = p.read_text()
        if ET.fromstring(before).tag != 'vector' or 'android:tint=' in before:
            raise ValueError(f'Unexpected Lens icon style for {name}')
        changes[p] = exact(before, '<vector ', f'<vector android:tint="@color/sandium_icon_{color}" ')
    p = root / MENU
    changes[p] = menu(p.read_text())
    p = root / WELCOME
    changes[p] = welcome(p.read_text())
    for p,new in changes.items():
        if p.suffix == '.xml':
            ET.fromstring(new)
        if p.is_symlink():
            raise ValueError(f'Unexpected symlink: {p}')
    for p,new in changes.items():
        p.write_text(new)
    print(f'SANDIUM_COLOR_ICONS_STAGED={seen} Settings, {len(LENS)} Lens, '
          f'{len(WEL)} Welcome and 5 Menu icons', flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
