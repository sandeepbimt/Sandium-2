"""Stage the Lens heading and display-only site subtitle."""
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

XML = "chrome/android/java/res/layout/raws_global_shield_sheet.xml"
JAVA = ("chrome/android/java/src/org/chromium/chrome/browser/settings/"
        "RawsGlobalShieldSheet.java")
STRINGS = "chrome/android/java/res/values/raws_global_shield_strings.xml"
MARK = "raws_frozen_shields_header_mark"

def once(s, old):
    if s.count(old) != 1:
        raise ValueError(f"Lens header: expected one anchor {old[:120]!r}")
    return s.replace(old, "", 1)

def layout(s):
    rows = re.findall(
        rf'(?m)^ +<ImageView android:id="@\+id/{MARK}"[^>]*?/>\n', s)
    if len(rows) != 1:
        raise ValueError("Lens header: expected one decorative logo view")
    new = once(s, rows[0])
    ET.fromstring(new)
    if MARK in new:
        raise ValueError("Lens header: unexpected layout dependency")
    return new

def strings(s):
    old = "</resources>"
    if s.count(old) != 1 or "raws_lens_controls_for_host" in s:
        raise ValueError("Lens subtitle: unexpected resource declaration")
    s = s.replace(old, '    <string name="raws_lens_controls_for_host">Controls for %1$s</string>\n' + old)
    ET.fromstring(s)
    return s

def controller(s):
    s = once(s, "    private final SandiumBalancedTracer mHeaderTracer;\n")
    s = once(s, """        android.widget.ImageView mark =
                mContent.findViewById(R.id.raws_frozen_shields_header_mark);
        mHeaderTracer = new SandiumBalancedTracer(mark,
                java.util.Objects.requireNonNull(mark.getDrawable()));
        mark.setImageDrawable(mHeaderTracer);
        // Decorative branding, not a protection/readiness indicator.
        mHeaderTracer.setEnabled(true);
""")
    s = once(s, "        mHeaderTracer.close();\n")
    if MARK in s or "mHeaderTracer" in s:
        raise ValueError("Lens header: unexpected controller dependency")
    old = "            site.setText(committed.getHost());"
    new = """            String displayHost = committed.getHost();
            if (displayHost.startsWith("www.") && displayHost.indexOf('.', 4) > 4) {
                String registrable =
                        org.chromium.components.embedder_support.util.UrlUtilities
                                .getDomainAndRegistry(committed.getSpec(), true);
                // Only a decorative www; a hostname that is itself registrable is left intact.
                if (!registrable.isEmpty() && !displayHost.equals(registrable)) {
                    displayHost = displayHost.substring(4);
                }
            }
            site.setText(context.getString(R.string.raws_lens_controls_for_host, displayHost));"""
    if s.count(old) != 1:
        raise ValueError("Lens subtitle: expected one parsed hostname binding")
    s = s.replace(old, new, 1)
    # mHeaderLifetime is also responsible for destroying the sheet on detach. Keep it.
    if (s.count("mContent.addOnAttachStateChangeListener(mHeaderLifetime);") != 1
            or s.count("mContent.removeOnAttachStateChangeListener(mHeaderLifetime);") != 1):
        raise ValueError("Lens header: expected unswizzled sheet cleanup")
    return s

def stage(src):
    output = {}
    for name, transform in ((XML, layout), (STRINGS, strings), (JAVA, controller)):
        path = src/name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Lens header: expected regular file {name}")
        output[path] = transform(path.read_text())
    for path, content in output.items():
        path.write_text(content)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
