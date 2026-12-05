"""Narrow #238-derived change to Sandium's existing Ask First dialog."""

import hashlib
from pathlib import Path

HANDLER = ("components/external_intents/android/java/src/org/chromium/components/"
           "external_intents/ExternalNavigationHandler.java")
INTERFACE = ("components/external_intents/android/java/src/org/chromium/components/"
             "external_intents/ExternalNavigationDelegate.java")
DELEGATE = ("chrome/android/java/src/org/chromium/chrome/browser/externalnav/"
            "ExternalNavigationDelegateImpl.java")


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Expected exactly one Sandium app link anchor")
    return source.replace(old, new, 1)


def dialog(source):
    return once(source, """        private void continueInBrowser() {
            var callback = mParams.getRequiredAsyncActionTakenCallback();
            if (callback == null) return;
            if (mParams.getRedirectHandler().isOnNavigation()) {
                mParams.getRedirectHandler().setShouldNotOverrideUrlLoadingOnCurrentRedirectChain();
            }
            callback.onResult(AsyncActionTakenParams.forNavigate(mWebUrl, mParams));
""", """        private void continueInBrowser() {
            var callback = mParams.getRequiredAsyncActionTakenCallback();
            if (callback == null) return;
            if (mParams.getRedirectHandler().isOnNavigation()) {
                mParams.getRedirectHandler().setShouldNotOverrideUrlLoadingOnCurrentRedirectChain();
            }
            // Declining a page-issued intent must not reload a fallback that is already visible.
            if (mChoseStay && !mParams.hasUserGesture()
                    && UrlUtilities.hasIntentScheme(mParams.getUrl())
                    && mDelegate.isSandiumAppLinkFallbackAlreadyLoaded(mWebUrl)) {
                callback.onResult(AsyncActionTakenParams.forNoAction());
                return;
            }
            callback.onResult(AsyncActionTakenParams.forNavigate(mWebUrl, mParams));
""")


def hook(source):
    anchor = "    /** Browser-local text (title, description, open and stay) or null for the stock handoff. */"
    return once(source, anchor, """    /** Whether the Sandium-only web fallback is already the exact committed page. */
    default boolean isSandiumAppLinkFallbackAlreadyLoaded(GURL url) {
        return false;
    }

""" + anchor)


def delegate(source):
    anchor = "    /** Follow Android unless this installation has explicitly selected another policy. */"
    return once(source, anchor, """    @Override
    public boolean isSandiumAppLinkFallbackAlreadyLoaded(GURL url) {
        if (!(ContextUtils.activityFromContext(getContext()) instanceof ChromeTabbedActivity)
                || !hasValidTab() || !url.isValid() || !UrlUtilities.isHttpOrHttps(url)) {
            return false;
        }
        @Nullable WebContents contents = mTab.getWebContents();
        return contents != null && url.equals(contents.getLastCommittedUrl());
    }

""" + anchor)


TRANSFORMS = {HANDLER: dialog, INTERFACE: hook, DELEGATE: delegate}
PINS = {
    HANDLER: ('fca6d67733dbe1c6137c02c05775ebdf0b7c06eb89e29a92689216bc5da175ca', 'e7054031b7e76c2e4eef3621f5ca27cb7390e9d92249107cfa756556d31b1821'),
    INTERFACE: ('8890e8d7ad7cd0eedba71db3fbfae15c91a2be805b89319de4d2b542c0a71927', '7796f20ac3fbd562bf2dfcab3d7d5f78f8260a771c44d2130ba15d12a6f0691a'),
    DELEGATE: ('4242e09322d016d0a25a5c24241d7ee4c0e39181e4e721713294466b5fbc4a56', 'ab7d777874c0e964174b45af2d13aaa3cdc36ab70161a7de79d6aff52ba4990f'),
}  # generated from pinned upstream and exact #1679 app-link stage


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stage(root: Path):
    staged = {}
    for name, transform in TRANSFORMS.items():
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid app link source: " + name)
        data = path.read_bytes()
        expected, outcome = PINS[name]
        if digest(data) != expected:
            raise ValueError("App link preimage mismatch: " + name)
        changed = transform(data.decode("utf-8")).encode("utf-8")
        if digest(changed) != outcome:
            raise ValueError("App link postimage mismatch: " + name)
        staged[path] = changed
    for path, data in staged.items():
        path.write_bytes(data)
