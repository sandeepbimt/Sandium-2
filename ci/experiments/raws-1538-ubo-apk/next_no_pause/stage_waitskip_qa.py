#!/usr/bin/env python3
"""QA fixture only: try skipping one Android UI draw before its synchronous handoff."""
import argparse
import difflib
from pathlib import Path

TARGET = Path("chrome/android/java/src/org/chromium/chrome/browser/ChromeTabbedActivity.java")
FIELD = '    private static final String TAG = "ChromeTabbedActivity";\n'
COLD = "    public void performPostInflationStartup() {\n        super.performPostInflationStartup();\n"
WARM = "            super.onNewIntent(intent);\n"
PORT = 19049
TOKEN = "SandiumWaitSkipQA"

def put_once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"Stage expected one source anchor: {anchor!r}")
    return text.replace(anchor, replacement, 1)

def transform(text, helper):
    if TOKEN in text:
        raise ValueError("QA probe is already present")
    text = put_once(text, FIELD, FIELD + "\n" + helper.rstrip() + "\n")
    text = put_once(text, COLD, COLD +
                    "        runSandiumWaitSkipProbe(getIntent(), \"cold_entry\");\n")
    return put_once(text, WARM,
                    "            runSandiumWaitSkipProbe(intent, \"new_intent\");\n" + WARM)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("src", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    source = a.src / TARGET
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected an ordinary ChromeTabbedActivity source file")
    snippet = Path(__file__).with_name("waitskip.java.in")
    if snippet.is_symlink() or not snippet.is_file():
        raise ValueError("Missing reviewed Java snippet")
    old = source.read_text(encoding="utf-8")
    new = transform(old, snippet.read_text(encoding="utf-8"))
    if a.check:
        print("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                                          str(TARGET), str(TARGET))), end="")
    else:
        source.write_text(new, encoding="utf-8")
    print("SANDIUM_WAIT_SKIP_QA_FIXTURE_ONLY=1")

if __name__ == "__main__":
    main()
