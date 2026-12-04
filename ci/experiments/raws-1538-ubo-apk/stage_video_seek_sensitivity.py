"""Scale fullscreen swipe seeking to the active video's duration."""
from hashlib import sha256
from pathlib import Path

DIR = "chrome/android/java/src/org/chromium/chrome/browser/sandium/video"
STATE = "SandiumVideoGestureState.java"
VIEW = "SandiumVideoGestureView.java"
CONTROLLER = "SandiumVideoController.java"
ADAPTER = "SandiumVideoSessionAdapter.java"
PINS = {
    STATE: ("6888054f7df9fef593aef99b1ad4ccd47c49287ad4f36f7811eb78267c4d2b0e", "73db0c9d008ef9dda11ef3e9a37e42f9ca70923a672b11dcbbdf6a560c0f72a3"),
    VIEW: ("bd081ad190c01fcd21d1bcf5943ff608000695cbb92b0658f5eda21e13c6366a", "89e285ce71a3447e7448f257faa493cd2238bfc3c2efe5972d87fb9b15c9630a"),
    CONTROLLER: ("4ffd07ad7caa9cf963cb2bc02c13269d6f7f7d64461772d882b48f44c30c95ee", "67cb6ec466c6f65df282df38fbf8fc5d00b8d5a01d23da6d3ebe1edfe343e2b6"),
    ADAPTER: ("aa84331a81f4f8e009de630aa3643ef03f9833f2db941d82dca0abb8c426b4f0", "f6641d052b8d6a7c22d57adf554e25700e5f289e4dd57b150b5eb2ea4fc681e4"),
}


def once(s, before, after):
    if s.count(before) != 1:
        raise ValueError(f"Unexpected fullscreen seek anchor: {before[:110]}")
    return s.replace(before, after, 1)


def transform(name, s):
    if name == STATE:
        s = once(s, "        // SEEK is relative milliseconds; brightness/volume are relative fractions of range.",
                 "        // SEEK and levels are relative fractions. DOUBLE_TAP_SEEK is milliseconds.")
        return once(s, "        if (mKind == Kind.SEEK) mDelta = clamp(dx / mWidth * 120_000.0, -120_000, 120_000);",
                    "        if (mKind == Kind.SEEK) mDelta = clamp((double) dx / mWidth, -1, 1);")
    if name == VIEW:
        s = once(s, "        void seekDraggedBy(long milliseconds);",
                 "        void seekDraggedBy(double fraction);")
        return once(s, """                        long delta = Math.round(result.delta);
                        if (delta != 0 && mHost.canSeek()) mHost.seekDraggedBy(delta);""",
                    """                        if (result.delta != 0 && mHost.canSeek()) {
                            mHost.seekDraggedBy(result.delta);
                        }""")
    if name == CONTROLLER:
        return once(s, "mAdapter.previewDragTarget(Math.round(delta))",
                    "mAdapter.previewDragTarget(delta)")
    if name == ADAPTER:
        s = once(s, "    private long mDragStartMillis = -1;",
                 "    private long mDragStartMillis = -1;\n    private long mDragSpanMillis;")
        s = once(s, """    private long dragTarget(MediaPosition position, long millis) {
        if (mDragStartMillis < 0) mDragStartMillis = currentPositionMillis(position);
        long boundedDelta = Math.max(-120_000L, Math.min(120_000L, millis));
        return (long) SandiumVideoGestureState.clamp(
                mDragStartMillis + boundedDelta, 0, position.getDuration());
    }

    public long previewDragTarget(long millis) {
        MediaPosition position = seekablePosition();
        return position == null ? -1 : dragTarget(position, millis);
    }""",
                    """    private long dragTarget(MediaPosition position, double fraction) {
        if (!Double.isFinite(fraction)) return -1;
        if (mDragStartMillis < 0) {
            mDragStartMillis = currentPositionMillis(position);
            mDragSpanMillis = position.getDuration();
        }
        return scaledDragTarget(
                mDragStartMillis, mDragSpanMillis, position.getDuration(), fraction);
    }

    static long scaledDragTarget(long start, long span, long duration, double fraction) {
        double offset = SandiumVideoGestureState.clamp(fraction, -1, 1) * span;
        return Math.round(SandiumVideoGestureState.clamp(start + offset, 0, duration));
    }

    public long previewDragTarget(double fraction) {
        MediaPosition position = seekablePosition();
        return position == null ? -1 : dragTarget(position, fraction);
    }""")
        return once(s, """    @Override public void seekDraggedBy(long millis) {
        MediaPosition position = seekablePosition();
        if (position != null && millis != 0) {
            dispatchAbsoluteSeek(position, dragTarget(position, millis));
        }
    }""",
                    """    @Override public void seekDraggedBy(double fraction) {
        MediaPosition position = seekablePosition();
        if (position != null && fraction != 0) {
            long target = dragTarget(position, fraction);
            if (target >= 0) dispatchAbsoluteSeek(position, target);
        }
    }""")
    raise ValueError(f"Unexpected fullscreen seek source: {name}")


def stage(src):
    writes = []
    for name, (before, after) in PINS.items():
        path = Path(src) / DIR / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid fullscreen seek source: {name}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != before:
            raise ValueError(f"Unexpected #1671 fullscreen seek preimage: {name}")
        result = transform(name, raw.decode("utf-8")).encode("utf-8")
        if sha256(result).hexdigest() != after:
            raise ValueError(f"Unexpected fullscreen seek postimage: {name}")
        writes.append((path, result))
    for path, result in writes:
        path.write_bytes(result)
