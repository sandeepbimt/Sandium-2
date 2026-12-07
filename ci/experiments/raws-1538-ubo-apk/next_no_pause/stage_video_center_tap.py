"""Restore a single fullscreen center tap without changing side or timeline behavior."""
from hashlib import sha256
import sys
from pathlib import Path

DIR = "chrome/android/java/src/org/chromium/chrome/browser/sandium/video"
STATE = "SandiumVideoGestureState.java"
VIEW = "SandiumVideoGestureView.java"
BEFORE = {
    STATE: "73db0c9d008ef9dda11ef3e9a37e42f9ca70923a672b11dcbbdf6a560c0f72a3",
    VIEW: "89e285ce71a3447e7448f257faa493cd2238bfc3c2efe5972d87fb9b15c9630a",
}


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Unexpected fullscreen tap anchor: {before}")
    return text.replace(before, after, 1)


def stage(root):
    writes = []
    for name, expected in BEFORE.items():
        path = Path(root) / DIR / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid fullscreen tap input: {name}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"Unexpected fullscreen tap preimage: {name}")
        source = raw.decode("utf-8")
        if name == STATE:
            source = once(source, "NONE, TAP, PENDING_TAP", "NONE, TAP, CENTER_TAP, PENDING_TAP")
            source = once(source, """        } else if (singleTap && (zone == 0 || !seekable)) {
            result = new Result(Kind.TAP, 0, true);""",
                """        } else if (singleTap && zone == 0) {
            result = new Result(Kind.CENTER_TAP, 0, true);
            forgetTap();
        } else if (singleTap && !seekable) {
            result = new Result(Kind.TAP, 0, true);""")
        else:
            source = once(source, "                    case TAP: performClick(); break;",
                """                    case TAP: performClick(); break;
                    case CENTER_TAP: mHost.togglePlayback(); break;""")
        writes.append((path, source.encode("utf-8")))
    for path, raw in writes:
        path.write_bytes(raw)


if __name__ == "__main__":
    stage(sys.argv[1])
