"""Suppress only Sandium's disabled timeline and labels on unseekable media."""
from hashlib import sha256
from pathlib import Path
import sys

PATH = Path("chrome/android/java/src/org/chromium/chrome/browser/sandium/video/SandiumVideoController.java")
PREIMAGE = "67cb6ec466c6f65df282df38fbf8fc5d00b8d5a01d23da6d3ebe1edfe343e2b6"
POSTIMAGE = "1da76194a3a12e5176ede6160b753add40745ad21399a15c52a2bee2be83d793"
ANCHOR = "        mTimeline.setEnabled(seekable && !mLocked);\n"
NEW = """        mTimeline.setEnabled(seekable && !mLocked);
        // No timeline or meaningless timestamps when the session cannot seek.
        // Leave play/pause, site controls, and the existing seek policy alone.
        int timelineVisibility = seekable ? View.VISIBLE : View.GONE;
        if (mTimeline.getVisibility() != timelineVisibility) {
            mTimeline.setVisibility(timelineVisibility);
            mPositionLabel.setVisibility(timelineVisibility);
            mDurationLabel.setVisibility(timelineVisibility);
        }
"""


def transform(raw: bytes) -> bytes:
    if sha256(raw).hexdigest() != PREIMAGE:
        raise ValueError("Unexpected reviewed fullscreen controller")
    source = raw.decode("utf-8")
    start = source.index("    @Override public void playbackChanged() {")
    end = source.index("    @Override public ", start + 7)
    body = source[start:end]
    if body.count(ANCHOR) != 1 or "boolean seekable = mAdapter != null && mAdapter.canSeek();" not in body:
        raise ValueError("Unexpected timeline eligibility path")
    result = source[:start] + body.replace(ANCHOR, NEW, 1) + source[end:]
    return result.encode("utf-8")


def stage(root: Path) -> None:
    out = root / PATH
    if out.is_symlink() or not out.is_file():
        raise ValueError("Unexpected reviewed controller file")
    post = transform(out.read_bytes())
    if sha256(post).hexdigest() != POSTIMAGE:
        raise ValueError("Unexpected reviewed timeline result")
    out.write_bytes(post)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
