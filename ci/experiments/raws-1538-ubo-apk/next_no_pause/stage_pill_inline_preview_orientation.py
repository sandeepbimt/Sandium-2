"""Keep the site's orientation for gesture-launched YouTube feed previews."""
from pathlib import Path
import sys

RENDERER = "chrome/renderer/chrome_render_frame_observer.cc"

ORIENTATION = "  function videoOrientation(element) {\n"
PREVIEW = """  function keepYouTubePreviewOrientation(element) {
    const h = document.location.hostname;
    if (h !== 'm.youtube.com' && h !== 'www.youtube.com' && h !== 'youtube.com') {
      return false;
    }
    // YouTube's feed preview is not the watch player. Its responsive player
    // can tear down fullscreen on rotation. Check across open shadow hosts
    // without guessing from mute/autoplay or affecting other sites.
    for (let node = element, hops = 0; node && hops < 8; hops++) {
      if (node.closest('ytm-video-preview, ytd-video-preview')) return true;
      node = node.getRootNode().host;
    }
    return false;
  }
"""

TARGET = """    const wanted = playerContainer(selected.element) || selected.element;
"""
TARGET_AFTER = """    // Snapshot before requestFullscreen can reparent the preview element.
    const keepPreviewOrientation = keepYouTubePreviewOrientation(selected.element);
""" + TARGET

LOCK = """    if (!ownsFullscreen(attempt) || (!selected.url && !selected.stream) ||
        !orientation || typeof screen.orientation?.lock !== 'function') {
"""
LOCK_AFTER = """    if (keepPreviewOrientation || !ownsFullscreen(attempt) ||
        (!selected.url && !selected.stream) || !orientation ||
        typeof screen.orientation?.lock !== 'function') {
"""


def stage(src: Path) -> None:
    target = src / RENDERER
    original = target.read_text()
    start = original.index("void ChromeRenderFrameObserver::InstallRawSFullscreenPill(")
    end = original.index(')RAWSVIDEO"', start)
    script = original[start:end]
    if "keepYouTubePreviewOrientation" in script:
        raise ValueError("Fullscreen preview policy already staged")
    for before, after in (
        (ORIENTATION, PREVIEW + ORIENTATION), (TARGET, TARGET_AFTER), (LOCK, LOCK_AFTER)
    ):
        if script.count(before) != 1:
            raise ValueError("Unexpected fullscreen orientation preimage")
        script = script.replace(before, after, 1)
    if script.index("const keepPreviewOrientation") > script.index("await wanted.requestFullscreen"):
        raise ValueError("Preview orientation must be captured before fullscreen")
    target.write_text(original[:start] + script + original[end:])


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
