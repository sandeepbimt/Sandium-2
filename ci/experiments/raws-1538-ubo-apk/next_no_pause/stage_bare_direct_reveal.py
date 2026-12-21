#!/usr/bin/env python3
"""Verify that the native four-preset navigation transition is not bypassed."""
import hashlib
from pathlib import Path
import sys

SOURCE = Path(
    "chrome/browser/ui/android/tab_contents/"
    "chrome_web_contents_view_delegate_android.cc"
)
SOURCE_SHA256 = "d7a4b466d3b0bd5d1df34a1bde4b90572ad57592941ae6ea523f4fab01c8696b"
ANCHOR = """  const GURL& last_committed_url = web_contents_->GetLastCommittedURL();
  if (base::FeatureList::IsEnabled(
          features::kAndroidNavigationBlurTransitionAnimation)) {"""


def stage(root):
    target = root / SOURCE
    if target.is_symlink():
        raise ValueError("Unexpected navigation delegate symlink")
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected navigation delegate source; rebase the transition preference check")
    source = raw.decode("utf-8")
    if source.count(ANCHOR) != 1:
        raise ValueError("Native navigation blur anchor must be unique")
    # Leave the existing feature gate in charge: Off disables it;
    # Low, Medium, and High keep their existing presets.
    print("SANDIUM_NATIVE_NAVIGATION_BLUR_PREF_PRESERVED", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: stage_bare_direct_reveal.py CHROMIUM_SOURCE")
    stage(Path(sys.argv[1]))
