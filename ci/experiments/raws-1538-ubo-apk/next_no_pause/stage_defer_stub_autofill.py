"""Defer AutofillProvider creation for hidden tabs with an inert ContentView stub."""
import argparse
import difflib
import hashlib
from pathlib import Path

TAB = "chrome/android/java/src/org/chromium/chrome/browser/tab/TabImpl.java"
EXPECTED_BEFORE = "6bfdf0c44ccc229617be74a3be3a02ae478e731955b4374c6584873fa682e554"
FIND = """            return false; // Autofill provider can't be prepared.
        }
        if (mAutofillProvider != null) {
            // Provider already existed. Swapping contents suffices.
"""
REPLACE = """            return false; // Autofill provider can't be prepared.
        }
        // A deferred stub cannot expose the platform Autofill structure. The real view
        // synchronizes the provider in inflateContentView() before the tab is shown.
        if (mAutofillProvider == null
                && mIsContentViewDeferred
                && isHidden()
                && mContentView instanceof DeferredContentViewStub) {
            return false;
        }
        if (mAutofillProvider != null) {
            // Provider already existed. Swapping contents suffices.
"""
PREREQUISITES = (
    """        mIsContentViewDeferred = false;
        setupContentView(mWebContents);
        updateAutofillProviderState();
""",
    """                new DeferredContentViewStub(getThemedApplicationContext(), webContents));""",
    """        public void onProvideAutofillVirtualStructure(ViewStructure structure, int flags) {}""",
)

def transform(src):
    if src.count(FIND) != 1 or REPLACE in src:
        raise ValueError("Autofill provider staging anchor missing, ambiguous, or already applied")
    for anchor in PREREQUISITES:
        if src.count(anchor) != 1:
            raise ValueError("Expected stub behavior or foreground reinitialization changed")
    return src.replace(FIND, REPLACE, 1)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = args.source_root / TAB
    contents = path.read_bytes()
    if hashlib.sha256(contents).hexdigest() != EXPECTED_BEFORE:
        raise ValueError("Unreviewed inherited TabImpl source")
    original = contents.decode("utf-8")
    result = transform(original)
    if args.check:
        print("".join(difflib.unified_diff(original.splitlines(True), result.splitlines(True),
                                          str(path), str(path))), end="")
    else:
        path.write_text(result, encoding="utf-8")
    print("SANDIUM_DEFER_STUB_AUTOFILL_READY=1")

if __name__ == "__main__":
    main()
