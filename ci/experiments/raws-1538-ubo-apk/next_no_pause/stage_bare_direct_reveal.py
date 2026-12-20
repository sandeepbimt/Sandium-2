#!/usr/bin/env python3
"""Stage the Bare-inspired direct reveal for ordinary cross-site web loads."""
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
STAGED = """  const GURL& last_committed_url = web_contents_->GetLastCommittedURL();
  // Reveal ordinary cross-site page loads without the outgoing blur layer.
  // Keep the existing behavior for Reader Mode, internal pages, history,
  // reloads, errors, and non-primary navigations.
  if (navigation_handle->IsInPrimaryMainFrame() &&
      !navigation_handle->IsSameDocument() && !navigation_handle->IsHistory() &&
      !navigation_handle->IsPageActivation() && !navigation_handle->IsErrorPage() &&
      !navigation_handle->IsPost() &&
      navigation_handle->GetReloadType() == content::ReloadType::NONE &&
      url.SchemeIsHTTPOrHTTPS() && last_committed_url.SchemeIsHTTPOrHTTPS() &&
      url.host() != last_committed_url.host()) {
    return false;
  }
  if (base::FeatureList::IsEnabled(
          features::kAndroidNavigationBlurTransitionAnimation)) {"""


def stage(root):
    target = root / SOURCE
    if target.is_symlink():
        raise ValueError("Unexpected navigation delegate symlink")
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected navigation delegate source; rebase the direct-reveal stage")
    source = raw.decode("utf-8")
    if source.count(ANCHOR) != 1:
        raise ValueError("Navigation reveal anchor must be unique")
    target.write_bytes(source.replace(ANCHOR, STAGED, 1).encode("utf-8"))
    print("SANDIUM_BARE_DIRECT_REVEAL_STAGED", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: stage_bare_direct_reveal.py CHROMIUM_SOURCE")
    stage(Path(sys.argv[1]))
