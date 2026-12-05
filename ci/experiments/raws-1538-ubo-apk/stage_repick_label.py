"""Apply alongside lens-fixed-actions.patch, after all existing Lens string stages."""
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

def transform(xml):
    anchor='    <string name="raws_lens_color_reset_short">Reset</string>'
    label='    <string name="raws_lens_color_repick_short">Repick</string>'
    if xml.count(anchor)!=1 or 'raws_lens_color_repick_short' in xml:
        raise ValueError('Unexpected Lens action string state')
    updated=xml.replace(anchor,label+'\n'+anchor,1)
    ET.fromstring(updated)
    return updated

if __name__=='__main__':
    p=Path(sys.argv[1])/'chrome/android/java/res/values/raws_lens_strings.xml'
    if not p.is_file() or p.is_symlink():
        raise ValueError('Invalid Lens strings file')
    p.write_text(transform(p.read_text()))
