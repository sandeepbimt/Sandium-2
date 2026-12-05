"""Match Bare v2.0.10's default phone fling route on pinned Chromium M158.

BareBrowser/bare-browser v2.0.10 patch 0000362 removes the desktop feature
override but keeps Desktop Android extensions. Optional shorter-glide mode
and unrelated Bare preferences are deliberately not imported.
"""
from hashlib import sha256
from pathlib import Path

TARGET = 'chrome/browser/chrome_browser_field_trials.cc'
BEFORE = 'd8b70f99cd82a8748d2fc17d975f77567219c4c3eae486438cd72565be753723'
AFTER = 'e473ae6af8aa676b5164cf15d552cd6e27e318ebac75c18a1b3e8e34b748321e'
DESKTOP_OVERRIDE = b'  // Enable desktop fling curve.\n  feature_overrides.EnableFeature(features::kDesktopFlingCurveOnAndroid);\n\n'


def stage(src):
    target = Path(src) / TARGET
    if target.is_symlink() or not target.is_file():
        raise ValueError("Expected regular M158 field trials source")
    raw = target.read_bytes()
    if sha256(raw).hexdigest() != BEFORE or raw.count(DESKTOP_OVERRIDE) != 1:
        raise ValueError("Unexpected M158 phone fling field trials preimage")
    result = raw.replace(DESKTOP_OVERRIDE, b"", 1)
    if sha256(result).hexdigest() != AFTER:
        raise ValueError("Unexpected M158 phone fling field trials postimage")
    target.write_bytes(result)
