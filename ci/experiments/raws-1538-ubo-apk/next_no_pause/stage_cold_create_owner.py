#!/usr/bin/env python3
"""Opt-in static Android spans for cold Activity creation; no scheduling changes."""
from pathlib import Path
import sys

TARGET = Path("chrome/android/java/src/org/chromium/chrome/browser/ChromeTabbedActivity.java")
PREFIX = "SandiumColdCreate."
HELPER = "    private static final class SandiumStartupATraceSpan implements AutoCloseable {\n"
ADAPTIVE = """        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.VANILLA_ICE_CREAM) {
            // Request adaptive policy, not a specific display mode or refresh rate.
            getWindow().setFrameRatePowerSavingsBalanced(true);
            getWindow().setFrameRateBoostOnTouchEnabled(true);
        }
"""
METHODS = (
    ("protected", "onPreCreate", "PreCreate"),
    ("public", "performPreInflationStartup", "PreInflation"),
    ("public", "performPostInflationStartup", "PostInflation"),
    ("public", "onStart", "Start"),
    ("public", "onResume", "Resume"),
    ("public", "onResumeWithNative", "ResumeWithNative"),
)
CALLS = (
    ("        super.onPreCreate();\n", "BasePreCreate"),
    (ADAPTIVE, "AdaptiveWindowPolicy"),
    ("        super.performPreInflationStartup();\n", "BasePreInflation"),
    ("        super.performPostInflationStartup();\n", "BasePostInflation"),
    ("        maybeRegisterHomeModules();\n", "RegisterHomeModules"),
)

def require_once(source, token):
    if source.count(token) != 1:
        raise ValueError("Unexpected ChromeTabbedActivity input: " + repr(token))
    return source.index(token)

def scoped(block, label):
    indent = " " * 8
    assert block.startswith(indent) and block.endswith("\n")
    return (indent + "try (var coldCreateTrace =\n" + indent + "        "
            + 'SandiumStartupATraceSpan.start("' + PREFIX + label + '")) {\n'
            + "".join(("    " + line if line.strip() else line)
                      for line in block.splitlines(keepends=True))
            + indent + "}\n")

def transform(s):
    require_once(s, HELPER)
    if PREFIX in s:
        raise ValueError("Cold Activity attribution is already staged")
    for original, label in CALLS:
        require_once(s, original)
        s = s.replace(original, scoped(original, label), 1)
    for visibility, method, label in METHODS:
        sig = f"    {visibility} void {method}() {{\n"
        lo = require_once(s, sig) + len(sig)
        hi = s.index("\n    }\n", lo) + 1
        original = s[lo:hi]
        body = scoped(original, label)
        # Disjoint lexical name from the nested owner spans.
        body = body.replace("var coldCreateTrace =", "var coldCreatePhase =", 1)
        s = s[:lo] + body + s[hi:]
    return s

def stage(root):
    target = root / TARGET
    if target.is_symlink() or not target.is_file():
        raise ValueError("Not a local regular ChromeTabbedActivity source")
    old = target.read_text(encoding="utf-8")
    new = transform(old)
    if "--check" not in sys.argv[2:]:
        target.write_text(new, encoding="utf-8")
    print("SANDIUM_COLD_CREATE_SPANS_STAGE_OK", flush=True)

if __name__ == "__main__":
    stage(Path(sys.argv[1]))
