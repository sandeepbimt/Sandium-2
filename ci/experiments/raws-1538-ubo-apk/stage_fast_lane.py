"""Bounded, per-window yield for optional Sandium Home work while a page starts."""
import hashlib
from pathlib import Path

CHROME = "chrome/android/java/src/org/chromium/chrome/browser/"
TAB = CHROME + "tab/TabImpl.java"
NTP = CHROME + "ntp/NewTabPage.java"
FEED = "chrome/android/feed/core/java/src/org/chromium/chrome/browser/feed/FeedSurfaceCoordinator.java"
# Exact candidate preimages after the reviewed Home/Welcome overlays.
INPUTS = {
    TAB: {"fbeebf07a60afb3cb96804bb4ffbe099b9db7c5b713993900d1fb24b56088930"},
    NTP: {"6b5a199dae5d795adbff3cf082d9ea807c4eaf2cac0e41aa7857443963805625"},
    FEED: {"dfd2d77abc99221c88662d581c8b52e311a3381520278066cf9e9587ba92405b"},
}



def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Expected one Fast Lane source anchor: " + old)
    return text.replace(old, new, 1)


SCHEDULER = """    /**
     * Only optional Sandium artwork/readback work may use this UI-thread gate.
     * No URLs, renderer work, filter readiness, or page requests enter it.
     */
    public static final class RawSFastLane {
        private static final long MAX_MS = 350;
        private static final int MAX_WAITERS = 8;
        private static final IdentityHashMap<WindowAndroid, Lane> ACTIVE =
                new IdentityHashMap<>();

        private static final class Lane {
            final ArrayDeque<Runnable> waiters = new ArrayDeque<>();
            @Nullable Object owner;
        }

        public static Runnable begin(WindowAndroid window) {
            ThreadUtils.assertOnUiThread();
            Lane lane = ACTIVE.get(window);
            if (lane == null) {
                Lane started = new Lane();
                ACTIVE.put(window, started);
                ThreadUtils.postOnUiThreadDelayed(() -> release(window, started), MAX_MS);
                lane = started;
            }
            // Consecutive foreground loads transfer ownership but cannot extend
            // the original deadline or let a stale paint release the new owner.
            Object owner = new Object();
            lane.owner = owner;
            Lane owned = lane;
            return () -> {
                if (owned.owner == owner) release(window, owned);
            };
        }

        static boolean isActive(WindowAndroid window) {
            ThreadUtils.assertOnUiThread();
            return ACTIVE.containsKey(window);
        }

        static void postOptional(WindowAndroid window, Runnable work) {
            ThreadUtils.assertOnUiThread();
            Lane lane = ACTIVE.get(window);
            if (lane == null) {
                work.run();
            } else {
                // Do not starve optional work or hold an unbounded UI queue.
                if (lane.waiters.size() >= MAX_WAITERS) {
                    ThreadUtils.postOnUiThread(lane.waiters.removeFirst());
                }
                lane.waiters.addLast(work);
            }
        }

        private static void release(WindowAndroid window, Lane lane) {
            ThreadUtils.assertOnUiThread();
            if (ACTIVE.get(window) != lane) return;
            ACTIVE.remove(window);
            // No optional work runs inline inside a page or lifecycle callback.
            while (!lane.waiters.isEmpty()) ThreadUtils.postOnUiThread(lane.waiters.removeFirst());
        }

        private RawSFastLane() {}
    }
"""


def ntp(text):
    text = once(text, "import org.chromium.base.TraceEvent;",
                "import org.chromium.base.ThreadUtils;\nimport org.chromium.base.TraceEvent;")
    text = once(text, "import java.util.List;",
                "import java.util.ArrayDeque;\nimport java.util.IdentityHashMap;\nimport java.util.List;")
    text = once(text, "    private void refreshRawSHomeFilterProgress() {",
                SCHEDULER + "\n    private void refreshRawSHomeFilterProgress() {")
    text = once(text, "                    this::updateRawSHomeStatusBarColor);",
                """                    this::updateRawSHomeStatusBarColor,
                    work -> RawSFastLane.postOptional(windowAndroid, work));""")
    text = once(text, "new RawSHomeFilterProgress(host, profile, lifecycleDispatcher,",
                "new RawSHomeFilterProgress(host, profile, lifecycleDispatcher, windowAndroid,")
    text = once(text, """        private final BooleanSupplier mCurrentHome;
        private final Runnable mSample""",
                """        private final BooleanSupplier mCurrentHome;
        private final WindowAndroid mFastLaneWindow;
        private final Runnable mSample""")
    text = once(text, """                ActivityLifecycleDispatcher lifecycle,
                BooleanSupplier currentHome) {
            mRoot = root;""",
                """                ActivityLifecycleDispatcher lifecycle,
                WindowAndroid fastLaneWindow,
                BooleanSupplier currentHome) {
            mFastLaneWindow = fastLaneWindow;
            mRoot = root;""")
    return once(text, """            int global = RawsProtectionCopy.globalAdFilteringState(mProfile);""",
                """            if (RawSFastLane.isActive(mFastLaneWindow)) {
                // This is only the optional Home status readback. Never pause
                // filtering, readiness checks, refreshes, or rules activation.
                mRoot.postDelayed(mSample, POLL_MS);
                return;
            }
            int global = RawsProtectionCopy.globalAdFilteringState(mProfile);""")


def feed(text):
    text = once(text, "import java.util.function.BooleanSupplier;",
                "import java.util.function.BooleanSupplier;\nimport java.util.function.Consumer;")
    text = once(text, """            boolean wallpaperIncludesBrand,
            Runnable invalidateStatusBarColor) {""",
                """            boolean wallpaperIncludesBrand,
            Runnable invalidateStatusBarColor,
            Consumer<Runnable> scheduleOptionalArtwork) {""")
    return once(text, """        PostTask.postTask(
                TaskTraits.USER_VISIBLE_MAY_BLOCK,
                () -> {
                    Bitmap bitmap =
                            decodeRawSHomeWallpaper(resources, drawable, wallpaperIncludesBrand);
                    RawSHomeBrandAsset brand = decodeRawSHomeBrand(resources, brandDrawable);
                    if (bitmap == null && brand == null) return;
                    ui.post(() -> {
                        FeedSurfaceCoordinator owner = weakOwner.get();
                        if (owner == null || owner.mRawSHomeWallpaperSearch == null) return;
                        owner.mRawSHomeWallpaperBitmap = bitmap;
                        owner.mRawSHomeBrand = brand;
                        owner.mRootView.invalidate();
                    });
                });""",
                """        scheduleOptionalArtwork.accept(() -> {
            FeedSurfaceCoordinator owner = weakOwner.get();
            if (owner == null || owner.mRawSHomeWallpaperSearch == null) return;
            PostTask.postTask(
                    TaskTraits.USER_VISIBLE_MAY_BLOCK,
                    () -> {
                        Bitmap bitmap = decodeRawSHomeWallpaper(
                                resources, drawable, wallpaperIncludesBrand);
                        RawSHomeBrandAsset brand = decodeRawSHomeBrand(resources, brandDrawable);
                        if (bitmap == null && brand == null) return;
                        ui.post(() -> scheduleOptionalArtwork.accept(() -> {
                            FeedSurfaceCoordinator target = weakOwner.get();
                            if (target == null || target.mRawSHomeWallpaperSearch == null) return;
                            target.mRawSHomeWallpaperBitmap = bitmap;
                            target.mRawSHomeBrand = brand;
                            target.mRootView.invalidate();
                        }));
                    });
        });""")


TAB_METHODS = """    private void rawsStartFastLane(NavigationHandle navigation) {
        if (!navigation.isInPrimaryMainFrame() || navigation.isSameDocument()) return;
        WindowAndroid window = getWindowAndroid();
        Context context = getActivityContext().get();
        if (window == null || context == null || isHidden() || !isUserInteractable()
                || isIncognito() || navigation.isHistory()
                || (navigation.isRendererInitiated() && !navigation.hasUserGesture())
                || !"io.github.sandeepbimt.raws".equals(context.getPackageName())
                || !rawsWebDestination(navigation.getUrl())) {
            return;
        }
        Runnable next = NewTabPage.RawSFastLane.begin(window);
        // Begin first, so ending a replaced lease cannot prematurely drain it.
        rawsEndFastLane();
        mRawSFastLaneRelease = next;
        mRawSFastLaneNavigation = navigation.getNavigationId();
    }

    private void rawsCommitFastLane(NavigationHandle navigation) {
        if (mRawSFastLaneRelease == null
                || mRawSFastLaneNavigation != navigation.getNavigationId()) return;
        if (!navigation.hasCommitted() || navigation.isErrorPage() || navigation.isDownload()
                || navigation.isPdf() || navigation.errorCode() != NetError.OK) {
            rawsEndFastLane();
            return;
        }
        mRawSFastLaneCommitted = true;
    }

    private void rawsEndFastLane() {
        Runnable release = mRawSFastLaneRelease;
        mRawSFastLaneRelease = null;
        mRawSFastLaneNavigation = 0;
        mRawSFastLaneCommitted = false;
        if (release != null) release.run();
    }
"""


def tab(text):
    text = once(text, "    private long mRawSHomeBackingNavigation;",
                """    private @Nullable Runnable mRawSFastLaneRelease;
    private long mRawSFastLaneNavigation;
    private boolean mRawSFastLaneCommitted;
    private long mRawSHomeBackingNavigation;""")
    text = once(text, "    void rawsOnTopLevelNavigationStarted(NavigationHandle navigation) {",
                TAB_METHODS + """
    void rawsOnTopLevelNavigationStarted(NavigationHandle navigation) {
        rawsStartFastLane(navigation);""")
    text = once(text, "    void rawsOnTopLevelNavigationFinishing(NavigationHandle navigation) {",
                """    void rawsOnTopLevelNavigationFinishing(NavigationHandle navigation) {
        rawsCommitFastLane(navigation);""")
    text = once(text, "    void rawsOnPrimaryPagePresented(@Nullable GURL completedUrl) {",
                """    void rawsOnPrimaryPagePresented(@Nullable GURL completedUrl) {
        if (mRawSFastLaneCommitted && (completedUrl == null
                || (mWebContents != null && !mWebContents.isLoading()
                        && completedUrl.equals(mWebContents.getLastCommittedUrl())))) {
            rawsEndFastLane();
        }""")
    text = once(text, "            mIsHidden = true;\n            rawsClearHomeBacking(false);",
                "            mIsHidden = true;\n            rawsEndFastLane();\n"
                "            rawsClearHomeBacking(false);")
    text = once(text, "    public void stopLoading() {",
                "    public void stopLoading() {\n        rawsEndFastLane();")
    text = once(text, "    void handleTabCrash() {",
                "    void handleTabCrash() {\n        rawsEndFastLane();")
    text = once(text, """        if (mWindowAndroid != windowAndroid) rawsClearHomeBacking(false);""",
                """        if (mWindowAndroid != windowAndroid) {
            rawsEndFastLane();
            rawsClearHomeBacking(false);
        }""")
    return once(text,
                """    private @TabDestroyStatus int destroyInternal(boolean deleteNativeWebContents) {
        ThreadUtils.assertOnUiThread();""",
                """    private @TabDestroyStatus int destroyInternal(boolean deleteNativeWebContents) {
        ThreadUtils.assertOnUiThread();
        rawsEndFastLane();""")


def stage(root):
    pending = []
    for path, transform in ((TAB, tab), (NTP, ntp), (FEED, feed)):
        file = Path(root) / path
        if file.is_symlink() or not file.is_file():
            raise ValueError("Unexpected Fast Lane source: " + path)
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() not in INPUTS[path]:
            raise ValueError("Wrong exact Fast Lane source: " + path)
        pending.append((file, transform(data.decode()).encode()))
    for file, data in pending:
        file.write_bytes(data)
