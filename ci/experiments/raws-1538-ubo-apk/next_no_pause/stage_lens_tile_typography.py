"""Use one primary-label type size in the Lens grid without moving its controls."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

LAYOUT = Path('chrome/android/java/res/layout/raws_global_shield_sheet.xml')
TRASH = Path('chrome/android/java/res/drawable/raws_lens_trash.xml')
PRIMARY_IDS = (
    'raws_shields_ads_label', 'raws_shields_ublock_site_controls',
    'raws_shields_block_element', 'raws_shields_clear_elements',
    'raws_shields_dark_pages_label', 'raws_shields_correct_colors',
    'raws_shields_fingerprint', 'raws_shields_cookie_control',
    'raws_shields_no_history_label', 'raws_shields_shred',
    'raws_global_shield_dns_picker',
)
SIZE = '12sp'
NS = '{http://schemas.android.com/apk/res/android}'

def tag_for(source, ident):
    matches = list(re.finditer(r'<[\w.]+\b[^<>]*?android:id="@\+id/'
                               + re.escape(ident) + r'"[^<>]*?/?>', source))
    if len(matches) != 1:
        raise ValueError('Expected one Lens control: ' + ident)
    return matches[0].group()

def edit(source, ident, **attrs):
    original = tag_for(source, ident)
    tag = original
    for key,value in attrs.items():
        pattern = r' android:' + key + r'="[^"]*"'
        if re.search(pattern, tag):
            tag = re.sub(pattern, f' android:{key}="{value}"' if value is not None else '', tag)
        elif value is not None:
            at = tag.rfind('/>') if tag.endswith('/>') else len(tag)-1
            tag = tag[:at].rstrip() + f' android:{key}="{value}" ' + tag[at:]
    return source.replace(original, tag, 1)

def transform(source):
    # Keep section headings, secondary descriptions, and control state labels distinct.
    for ident in PRIMARY_IDS:
        source = edit(source, ident, textSize=SIZE, fontFamily='sans-serif',
                      textStyle='normal', letterSpacing='0', textAlignment='viewStart')
    # The new glyph was inserted ahead of the button, but the old button still had
    # its own start inset. Use the same 7 + 19 + 4 dp as the No history row below.
    source = edit(source, 'raws_shields_fingerprint_row', paddingStart='7dp',
                  paddingEnd='7dp', gravity='center_vertical')
    source = edit(source, 'raws_lens_fingerprint_glyph', layout_marginStart='0dp',
                  layout_marginEnd='4dp', layout_gravity='center_vertical')
    source = edit(source, 'raws_shields_fingerprint', paddingHorizontal=None,
                  paddingStart='0dp', paddingEnd='4dp', gravity='start|center_vertical',
                  layout_gravity='center_vertical', maxLines='2', singleLine='false')
    source = edit(source, 'raws_lens_fingerprint_status', paddingEnd='5dp',
                  layout_gravity='center_vertical', gravity='end|center_vertical')
    # The fingerprint parent already supplies 7dp; DNS has no parent end padding.
    source = edit(source, 'raws_lens_dns_status', paddingEnd='12dp')
    # DNS also uses a separate glyph: remove the duplicated leading inset there.
    source = edit(source, 'raws_lens_dns_glyph', layout_marginStart='7dp',
                  layout_marginEnd='4dp', layout_gravity='center_vertical')
    source = edit(source, 'raws_global_shield_dns_picker', paddingHorizontal=None,
                  paddingStart='0dp', paddingEnd='4dp', gravity='start|center_vertical')
    # The 12sp labels and shorter horizontal insets fit at default font size.
    # Keep a second line available at narrow widths / large system text.
    for ident in ('raws_shields_block_element', 'raws_shields_clear_elements',
                  'raws_shields_correct_colors', 'raws_shields_cookie_control',
                  'raws_shields_shred'):
        source = edit(source, ident, paddingHorizontal='7dp', drawablePadding='4dp',
                      singleLine='false', maxLines='2')
    source = edit(source, 'raws_shields_shred', textColor='@color/raws_shields_text',
                  background='@drawable/raws_lens_tile')
    ET.fromstring(source)
    return source

def neutral_trash(source):
    before = 'android:tint="@color/sandium_icon_coral"'
    if source.count(before) != 1:
        raise ValueError('Unexpected Clear site data icon tint')
    output = source.replace(before, 'android:tint="@color/raws_shields_text"', 1)
    ET.fromstring(output)
    return output

def stage(root):
    file, icon = root / LAYOUT, root / TRASH
    if file.is_symlink() or icon.is_symlink():
        raise ValueError('Unexpected symlink for Lens styling')
    layout = transform(file.read_text())
    glyph = neutral_trash(icon.read_text())
    file.write_text(layout)
    icon.write_text(glyph)
    print('SANDIUM_LENS_TILE_TYPOGRAPHY_STAGED',flush=True)

if __name__ == '__main__':
    stage(Path(sys.argv[1]))
