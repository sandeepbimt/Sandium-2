"""Apply the same paint as Lens section cards to the existing Menu group boxes."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

MENU = ("chrome/browser/ui/android/appmenu/internal/java/src/org/chromium/chrome/"
        "browser/ui/appmenu/SandiumPagedMenu.java")
RES = "chrome/android/java/res/"
NS = "{http://schemas.android.com/apk/res/android}"

def change(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f"Menu cards: expected one source anchor: {a[:150]!r}")
    return s.replace(a, b, 1)

def read_lens_card(src):
    section = ET.parse(src/(RES+"drawable/raws_lens_section.xml")).getroot()
    if section.tag != "shape" or section.get(NS+"shape") != "rectangle":
        raise ValueError("Expected a rounded rectangular Lens card")
    def attr(tag, prop):
        node = section.find(tag)
        if node is None or node.get(NS+prop) is None:
            raise ValueError(f"Missing Lens section style: {tag}.{prop}")
        return node.get(NS+prop)
    def metric(value):
        if re.fullmatch(r"[1-9][0-9]*dp", value) is None:
            raise ValueError("Unexpected Lens dimension")
        return int(value[:-2])
    def tone(night, value):
        if not value.startswith("@color/"):
            raise ValueError("Expected Lens palette color")
        tree = ET.parse(src/(RES+("values-night/" if night else "values/")+"raws_lens_palette.xml"))
        color = tree.findtext(f"./color[@name='{value[7:]}']")
        if color is None or re.fullmatch(r"#[0-9A-Fa-f]{6}", color) is None:
            raise ValueError("Expected opaque Lens color")
        return "0xFF"+color[1:].upper()
    dims = metric(attr("corners","radius")), metric(attr("stroke","width"))
    fill = attr("solid","color")
    stroke = attr("stroke","color")
    return (*dims, tone(False, fill), tone(True, fill), tone(False, stroke), tone(True, stroke))

def adjust(s, paint):
    radius, width, light_fill, dark_fill, light_edge, dark_edge = paint
    s = change(s, "    private final int mGroupColor,", "    private final int mGroupStrokeColor;\n    private final int mGroupColor,")
    s = change(s, "        mGroupColor = palette.getColor(R.color.sandium_menu_group_surface);",
        f"""        // These values come from the Lens section drawable and palettes at source staging.
        boolean nightMode = (palette.getResources().getConfiguration().uiMode
                & android.content.res.Configuration.UI_MODE_NIGHT_MASK)
                == android.content.res.Configuration.UI_MODE_NIGHT_YES;
        mGroupColor = nightMode ? {dark_fill} : {light_fill};
        mGroupStrokeColor = nightMode ? {dark_edge} : {light_edge};""")
    return change(s, "        group.setBackground(shape(mGroupColor, CARD_RADIUS_DP));",
        f"""        GradientDrawable card = shape(mGroupColor, {radius});
        card.setStroke(dp({width}), mGroupStrokeColor);
        group.setBackground(card);""")

def stage(src):
    path = src/MENU
    if not path.is_file() or path.is_symlink():
        raise ValueError("Missing regular Menu controller")
    style = read_lens_card(src)
    path.write_text(adjust(path.read_text(), style))

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
