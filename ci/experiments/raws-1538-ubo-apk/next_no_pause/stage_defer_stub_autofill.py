"""Defer AutofillProvider creation for hidden tabs with an inert ContentView stub."""
import argparse
import difflib
import hashlib
from pathlib import Path

TAB = "chrome/android/java/src/org/chromium/chrome/browser/tab/TabImpl.java"
SCOPES = [["    private boolean prepareAutofillProvider(WebContents newWebContents) {\n","    private void updateContentViewAutofillImportance(boolean providesAutofill) {\n","5735b25f653252acd4d719dba8d885b486981e0d0ddfa743110ae9b7c1cd8cb0"],["    private void inflateContentView() {\n","    private void updateWebContentsDelegate() {\n","e8f7cc2dc97fb42532fe0d3089ee6737587ac89300dadbdf557723f41b4a4a53"],["    void updateAutofillProviderState() {\n","    private void maybeLogAutofillProviderDoesntUseVirtualStructureMetric() {\n","c6ae468fff73e2e8a79d0bdc874b27261073b601c5c276c366316c5bfbc6f6ae"]]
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

def verify_scopes(src):
    for start, end, expected in SCOPES:
        if src.count(start) != 1 or src.count(end) != 1:
            raise ValueError("Missing or ambiguous Autofill lifecycle scope: " + start.strip())
        begin = src.index(start)
        finish = src.find(end, begin + len(start))
        if finish < 0 or hashlib.sha256(src[begin:finish].encode("utf-8")).hexdigest() != expected:
            raise ValueError("Unreviewed Autofill lifecycle scope: " + start.strip())


def transform(src):
    verify_scopes(src)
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
    original = path.read_text(encoding="utf-8")
    result = transform(original)
    if args.check:
        print("".join(difflib.unified_diff(original.splitlines(True), result.splitlines(True),
                                          str(path), str(path))), end="")
    else:
        path.write_text(result, encoding="utf-8")
    print("SANDIUM_DEFER_STUB_AUTOFILL_READY=1")

if __name__ == "__main__":
    main()
