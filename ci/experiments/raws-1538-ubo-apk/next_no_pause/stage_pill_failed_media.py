"""Hide the fullscreen pill for an HTML video with a confirmed media error."""
from pathlib import Path
import sys

RENDERER = Path("chrome/renderer/chrome_render_frame_observer.cc")
START = "void ChromeRenderFrameObserver::InstallRawSFullscreenPill("
END = ')RAWSVIDEO"'
EDITS = (
    (
        "  const visible = v => {\n"
        "    if (!v.isConnected || v.closest('[hidden]')) return null;\n",
        "  const visible = v => {\n"
        "    // Error is definitive; a video without a source can still be lazy-loaded.\n"
        "    if (!v.isConnected || v.error || v.closest('[hidden]')) return null;\n",
    ),
    (
        "  const mediaEvents = ['play', 'playing', 'loadedmetadata', 'loadeddata', 'timeupdate'];\n",
        "  const mediaEvents = ['play', 'playing', 'loadedmetadata', 'loadeddata', 'timeupdate', 'error'];\n",
    ),
    (
        "    if (root !== document && !mediaRoots.has(root)) return;\n"
        "    // Keep a bounded hint separately:",
        "    if (root !== document && !mediaRoots.has(root)) return;\n"
        "    if (e.type === 'error' && v.error) {\n"
        "      mediaHints.delete(v);\n"
        "      scheduleLayout();\n"
        "      return;\n"
        "    }\n"
        "    // Keep a bounded hint separately:",
    ),
)


def stage(root: Path) -> None:
    path = root / RENDERER
    if path.is_symlink():
        raise ValueError("Unexpected renderer symlink")
    original = path.read_text()
    start = original.index(START)
    end = original.index(END, start)
    pill = original[start:end]
    guards = (
        "if (!r || !hasMedia(v)) continue;",
        "if (!element || !visible(element) || !hasMedia(element)) return null;",
        "!!visible(element) && !!hasMedia(element)",
        "if (!e.isTrusted || !running) return;",
        "await wanted.requestFullscreen({navigationUI:'hide'});",
    )
    if any(guard not in pill for guard in guards):
        raise ValueError("Expected fullscreen-pick and activation guards changed")
    for before, after in EDITS:
        if pill.count(before) != 1 or after in pill:
            raise ValueError("Unexpected fullscreen pill media lifecycle source: " + before)
        pill = pill.replace(before, after, 1)
    path.write_text(original[:start] + pill + original[end:])


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
