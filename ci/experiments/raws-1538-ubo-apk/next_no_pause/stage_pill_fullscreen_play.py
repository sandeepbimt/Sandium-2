"""Apply explicit play from the trusted fullscreen-pill click."""
import sys
from pathlib import Path

RENDERER = "chrome/renderer/chrome_render_frame_observer.cc"
BEFORE = """    try {
      // Start the single native request directly in the trusted activation.
      await wanted.requestFullscreen({navigationUI:'hide'});
"""
AFTER = """    // The pill is an explicit play + fullscreen action on the selected video.
    // Fullscreen can consume transient activation, so call play first, without
    // waiting for loading or for the play promise. Both use standard policy.
    const element = selected.element;
    if (element.paused && !element.ended && !element.error &&
        (selected.url || selected.stream)) {
      try {
        Promise.resolve(HTMLMediaElement.prototype.play.call(element)).catch(() => {});
      } catch (_) { /* Keep fullscreen usable if playback cannot start. */ }
    }
    try {
      // Start the single native request directly in the trusted activation.
      await wanted.requestFullscreen({navigationUI:'hide'});
"""


def stage(src: Path) -> None:
    target = src / RENDERER
    original = target.read_text()
    start = original.index('void ChromeRenderFrameObserver::InstallRawSFullscreenPill(')
    end = original.index(')RAWSVIDEO"', start)
    script = original[start:end]
    if script.count(BEFORE) != 1 or script.count(AFTER):
        raise ValueError("Unexpected fullscreen pill source")
    if (
        "if (!e.isTrusted || !running) return;" not in script
        or "void enterFullscreen(selected);" not in script
        or "if (!selected || !sameVideo(selected)" not in script
    ):
        raise ValueError("Fullscreen pill action guards changed")
    target.write_text(original[:start] + script.replace(BEFORE, AFTER, 1) + original[end:])


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
