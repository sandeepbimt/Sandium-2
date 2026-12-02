"""Keep the native dark Home search compositor backing through the initial handoff."""
import hashlib
from pathlib import Path

TAB = "chrome/android/java/src/org/chromium/chrome/browser/tab/TabImpl.java"
TAB_SHA = "525cd669fa3901b2a6e664bc22ca08b1ff871d8b5c9970e1310fc6220af1a986"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Expected exactly one native Home search backing anchor: " + old)
    return text.replace(old, new, 1)


def transform(text):
    text = once(
        text,
        "    private long mRawSHomeBackingNavigation;",
        """    // Only this short native Home search handoff owns the dark fallback.
    // The live renderer surface always remains above the fallback.
    private static final long RAWS_HOME_SEARCH_BACKING_MILLIS = 450;
    private long mRawSHomeSearchBackingGeneration;
    private boolean mRawSHomeSearchBackingActive;
    private long mRawSHomeBackingNavigation;""",
    )
    text = once(
        text,
        """        if (pendingHomeDestination != null && contents != null
                && pendingHomeDestination.equals(contents.getLastCommittedUrl())) {
            return mRawSHomeBackingColor;
        }""",
        """        if (pendingHomeDestination != null && contents != null) {
            GURL committed = contents.getLastCommittedUrl();
            if (pendingHomeDestination.equals(committed)
                    || (mRawSHomeSearchBackingActive
                            && rawsSameWebOrigin(pendingHomeDestination, committed))) {
                return mRawSHomeBackingColor;
            }
        }""",
    )
    text = once(
        text,
        """        if (!navigation.isInPrimaryMainFrame() || navigation.isSameDocument()) return;
        rawsClearHomeBacking(false);
        Context context = getActivityContext().get();""",
        """        if (!navigation.isInPrimaryMainFrame() || navigation.isSameDocument()) return;
        GURL pendingHomeDestination = mRawSHomeBackingUrl;
        if (mRawSHomeSearchBackingActive && pendingHomeDestination != null
                && navigation.isRendererInitiated() && !navigation.hasUserGesture()
                && !navigation.isHistory()
                && rawsSameWebOrigin(pendingHomeDestination, navigation.getUrl())) {
            // A search results document can perform an automatic same-origin
            // follow-up before it ever draws. Do not restart the backing timer.
            mRawSHomeBackingNavigation = navigation.getNavigationId();
            return;
        }
        rawsClearHomeBacking(false);
        Context context = getActivityContext().get();""",
    )
    start = text.index("        NativePage home = mNativePage;", text.index("    void rawsOnTopLevelNavigationFinishing("))
    end = text.index("    void rawsOnPrimaryPagePresented(", start)
    text = text[:start] + """        NativePage home = mNativePage;
        GURL previous = mRawSHomeBackingUrl;
        boolean continuing = mRawSHomeSearchBackingActive && previous != null;
        if (isHidden() || navigation.isSameDocument() || navigation.isHistory()
                || !navigation.hasCommitted() || navigation.isErrorPage()
                || navigation.errorCode() != NetError.OK || navigation.isDownload()
                || navigation.isPdf() || !rawsWebDestination(navigation.getUrl())) {
            rawsClearHomeBacking(false);
            return;
        }
        if (continuing) {
            if (rawsSameWebOrigin(previous, navigation.getUrl())) {
                mRawSHomeBackingUrl = navigation.getUrl();
            } else {
                rawsClearHomeBacking(false);
            }
            return;
        }
        if (!(home instanceof NewTabPage) || home.isFrozen()) {
            rawsClearHomeBacking(false);
            return;
        }
        mRawSHomeBackingUrl = navigation.getUrl();
        int color = home.getBackgroundColor();
        mRawSHomeBackingColor = Color.alpha(color) == 255 && Color.luminance(color) < 0.35f
                ? color : 0xff121212;
        if ((navigation.pageTransition() & PageTransition.CORE_MASK) == PageTransition.GENERATED) {
            mRawSHomeSearchBackingActive = true;
            long generation = ++mRawSHomeSearchBackingGeneration;
            ThreadUtils.postOnUiThreadDelayed(
                    () -> {
                        if (mRawSHomeSearchBackingGeneration == generation) {
                            rawsClearHomeBacking(true);
                        }
                    },
                    RAWS_HOME_SEARCH_BACKING_MILLIS);
        }
    }

    private static boolean rawsWebDestination(GURL url) {
        return url.isValid() && ("https".equals(url.getScheme()) || "http".equals(url.getScheme()));
    }

    private static boolean rawsSameWebOrigin(GURL first, GURL second) {
        return rawsWebDestination(first) && rawsWebDestination(second)
                && first.getOrigin().equals(second.getOrigin());
    }

""" + text[end:]
    text = once(
        text,
        """    void rawsOnPrimaryPagePresented(@Nullable GURL completedUrl) {
        GURL expected""",
        """    void rawsOnPrimaryPagePresented(@Nullable GURL completedUrl) {
        // First paint is not a presentation fence. A subsequent resize can
        // expose the browser fallback even after the first paint signal.
        if (mRawSHomeSearchBackingActive) return;
        GURL expected""",
    )
    return once(
        text,
        """        boolean wasHolding = mRawSHomeBackingUrl != null;
        mRawSHomeBackingNavigation = 0;""",
        """        boolean wasHolding = mRawSHomeBackingUrl != null;
        mRawSHomeSearchBackingActive = false;
        ++mRawSHomeSearchBackingGeneration;
        mRawSHomeBackingNavigation = 0;""",
    )


def stage(root):
    path = Path(root) / TAB
    if path.is_symlink() or not path.is_file():
        raise ValueError("Unexpected native Home search backing source")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != TAB_SHA:
        raise ValueError("Wrong exact native Home search backing preimage")
    path.write_bytes(transform(data.decode("utf-8")).encode("utf-8"))
