#!/usr/bin/env python3
"""Opt-in Android atrace ownership inside onResume; no call moves or new tasks.

Pin the exact original methods from Chromium M158.0.8127.42
(52bdd21723d5db0c9ab11716d38feac74828cf84). If a Sandium overlay changes
either method, this probe refuses the build rather than moving an anchor.
"""

import argparse
import difflib
from hashlib import sha256
from pathlib import Path

JAVA = Path("chrome/android/java/src/org/chromium/chrome/browser")
CHROME = JAVA / "app/ChromeActivity.java"
ASYNC = JAVA / "init/AsyncInitializationActivity.java"
SIGNATURE = "    public void onResume() {\n"
METHOD_END = "\n    }\n"
TRACE_LOCAL = "        final boolean sandiumResumeTrace = android.os.Trace.isEnabled();\n"
PREFIX = "SandiumResumeOwner."
HOOKS = {
    CHROME: (
        "43382be67a30ec9a34869f464f80e4000d616676bfce8705e2a32152a48e809e",
        (
            ("        incrementCounter(ChromePreferenceKeys.UMA_ON_RESUME_COUNTER);\n",
             "UmaPreference"),
        ),
    ),
    ASYNC: (
        "863ba24da17d42a1009e11a6ab98241ee5f1af855806e5d399c63931add75b52",
        (
            ("        super.onResume();\n", "AppCompatSuper"),
            ("            SimpleStartupForegroundSessionDetector.onTransitionToForeground();\n",
             "ForegroundSession"),
            ("        mNativeInitializationController.onResume();\n",
             "NativeDispatch"),
        ),
    ),
}


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Resume trace anchor absent or ambiguous: {old!r}")
    return source.replace(old, new, 1)


def wrap(original, phase):
    indent = original[: len(original) - len(original.lstrip())]
    return (
        f"{indent}if (sandiumResumeTrace) {{\n"
        f'{indent}    android.os.Trace.beginSection("{PREFIX}{phase}");\n'
        f"{indent}}}\n"
        f"{indent}try {{\n"
        f"    {original}"
        f"{indent}}} finally {{\n"
        f"{indent}    if (sandiumResumeTrace) android.os.Trace.endSection();\n"
        f"{indent}}}\n"
    )


def transform(path, source):
    expected, hooks = HOOKS[path]
    if PREFIX in source or TRACE_LOCAL in source or source.count(SIGNATURE) != 1:
        raise ValueError(f"Already staged or ambiguous resume signature: {path}")
    start = source.index(SIGNATURE)
    end = source.index(METHOD_END, start) + len(METHOD_END)
    original = source[start:end]
    if digest(original) != expected:
        raise ValueError(f"Exact onResume owner method changed: {path}")
    revised = once(original, SIGNATURE, SIGNATURE + TRACE_LOCAL)
    for call, phase in hooks:
        revised = once(revised, call, wrap(call, phase))

    # Prove exact byte recovery and original call order in both methods.
    round_trip = revised
    for call, phase in reversed(hooks):
        round_trip = once(round_trip, wrap(call, phase), call)
    round_trip = once(round_trip, SIGNATURE + TRACE_LOCAL, SIGNATURE)
    if round_trip != original:
        raise ValueError(f"Resume owner edits could not be exactly reversed: {path}")
    return source[:start] + revised + source[end:]


def collect(root):
    resolved = root.resolve(strict=True)
    pending = []
    for rel in HOOKS:
        path = resolved / rel
        if not path.is_file() or path.resolve(strict=True) != path:
            raise ValueError(f"Refusing non-regular or symlink source: {rel}")
        original = path.read_bytes().decode("utf-8")
        pending.append((path, original, transform(rel, original)))
    return pending


def run(root, check):
    for path, original, revised in collect(root):
        if check:
            print("".join(difflib.unified_diff(
                original.splitlines(keepends=True), revised.splitlines(keepends=True),
                fromfile=str(path), tofile=str(path),
            )), end="")
        else:
            path.write_bytes(revised.encode("utf-8"))
        print("SANDIUM_RESUME_OWNER_TRACE_CHECKED", path.name, digest(revised), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    run(args.source_root, args.check)


if __name__ == "__main__":
    main()
