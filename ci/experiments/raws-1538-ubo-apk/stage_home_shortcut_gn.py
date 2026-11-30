"""Add dependencies to the Android Home shortcut factory's owning GN target."""
from pathlib import Path
import re

OWNER = "chrome/browser/ntp_tiles/BUILD.gn"
DEPS = (
    "//chrome/browser/content_settings:content_settings_factory",
    "//components/content_settings/core/browser",
    "//components/content_settings/core/common",
    "//url",
)

def stage(src):
    path = Path(src) / OWNER
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing Home shortcut GN source: {OWNER}")
    source = path.read_text()
    owners = list(re.finditer(
        r'(?ms)^source_set\("impl"\) \{\n(.*?)^\}', source))
    if len(owners) != 1:
        raise ValueError("Expected exactly one Home shortcut GN impl target")
    owner = owners[0]
    body = owner[1]
    if '"chrome_custom_links_manager_factory.cc"' not in body:
        raise ValueError("GN impl target does not own the Home shortcut factory")
    missing = [dep for dep in DEPS if f'"{dep}"' not in body]
    if not missing:
        return
    add = '  if (is_android) {\n    deps += [\n' + ''.join(
        f'      "{dep}",\n' for dep in missing) + '    ]\n  }\n'
    at = owner.end(1)
    path.write_text(source[:at] + add + source[at:])
