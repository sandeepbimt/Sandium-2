"""Route the existing Lens surface through the native Menu window exit."""
from pathlib import Path
from hashlib import sha256
from xml.etree import ElementTree
import sys

LENS = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
A = Path("chrome/browser/ui/android/appmenu/internal/java/res")
MENU_EXIT = A / "anim/raws_panel_exit.xml"
B = Path("components/browser_ui/bottomsheet/android")
P = Path("src/org/chromium/components/browser_ui/bottomsheet")
CONTENT=B/"java"/P/"BottomSheetContent.java"
COORD=B/"internal/java"/P/"BottomSheetCoordinator.java"
XML_KEY="{http://schemas.android.com/apk/res/android}"

def once(s,a,b):
    if s.count(a)!=1 or b in s:
        raise ValueError("Unexpected Lens native exit source: "+a[:90])
    return s.replace(a,b,1)

def transform(lens, content, coord, menu_xml, style_xml):
    xml=ElementTree.fromstring(menu_xml)
    if xml.tag!="translate" or xml.get(XML_KEY+"duration")!="250":
        raise ValueError("Expected the existing Android Menu exit")
    style=ElementTree.fromstring(style_xml).find("./style[@name='RawSPanelWindowMotion']")
    if style is None or style.findtext("item[@name='android:windowExitAnimation']")!="@anim/raws_panel_exit":
        raise ValueError("Expected exact Menu window style")
    lens=once(lens,"    private boolean mUsesMenuBackdrop;",
"""    private boolean mUsesMenuBackdrop;
    private @Nullable LensBlurWindow mNativeExitHost;

    @Override
    public void onSandiumWindowExitRequested() {
        if (mNativeExitHost != null && !mDestroyed) mNativeExitHost.requestNativeExit();
    }""")
    lens=once(lens,"        private int mLastBlurRadiusPx;",
"""        private int mLastBlurRadiusPx;
        private final int mMenuWindowMotion;
        private boolean mNativeExiting;
        private final Handler mUi = new Handler(Looper.getMainLooper());""")
    lens=once(lens,"            mWindow = window;",
"""            mWindow = window;
            mMenuWindowMotion = menuWindowMotion(activity);""")
    lens=once(lens,"            mDialog.setOnDismissListener(unused -> finish());",
"""            mDialog.setOnDismissListener(unused -> {
                // The native window may already be exiting while the logical sheet
                // settles. Keep the controller alive until it reaches HIDDEN.
                if (!mNativeExiting) finish();
            });""")
    lens=once(lens,"            sheet.mUsesMenuBackdrop = true;",
"""            sheet.mUsesMenuBackdrop = true;
            sheet.mNativeExitHost = this;""")
    lens=once(lens,"                    updateBackdropBlur(0f);\n                    // Do not destroy the native controller inside its observer dispatch.\n                    mRoot.post(() -> {",
"""                    updateBackdropBlur(0f);
                    // The decor can already be detached by Menu-style window dismissal.
                    mUi.post(() -> {""")
    lens=once(lens,"            if (mClosed || !mDialog.isShowing()) return;",
"""            if (mClosed || mNativeExiting || !mDialog.isShowing()) return;""")
    lens=once(lens,"        static int visibleBlurRadius(int fullRadiusPx, float visibleFraction) {",
"""        @android.annotation.SuppressLint("DiscouragedApi")
        private static int menuWindowMotion(Context context) {
            // AppMenu still owns this packaged resource; Lens does not redefine it.
            return context.getResources().getIdentifier(
                    "RawSPanelWindowMotion", "style", context.getPackageName());
        }

        private void requestNativeExit() {
            if (mClosed || mNativeExiting || !mDialog.isShowing() || mMenuWindowMotion == 0
                    || org.chromium.base.SysUtils.isLowEndDevice()
                    || !ValueAnimator.areAnimatorsEnabled()) return;
            mNativeExiting = true;
            mUi.post(() -> {
                if (mClosed) return;
                if (mController.getTargetSheetState() != BottomSheetController.SheetState.HIDDEN
                        || !mDialog.isShowing()) {
                    mNativeExiting = false;
                    return;
                }
                // Do not ramp the radius in Java or clear it before removal.
                // WindowManager plays the same exit resource as the live Menu popup.
                mWindow.setWindowAnimations(mMenuWindowMotion);
                mDialog.dismiss();
            });
        }

        static int visibleBlurRadius(int fullRadiusPx, float visibleFraction) {""")
    content=once(content,"    boolean swipeToDismissEnabled();",
"""    boolean swipeToDismissEnabled();

    /** Optional native window animation; logical state and normal sheets are unchanged. */
    default void onSandiumWindowExitRequested() {}""")
    coord=once(coord,"        mMediator.setTargetSheetState(targetState);\n        float start = getCurrentOffsetPx();",
"""        mMediator.setTargetSheetState(targetState);
        if (targetState == SheetState.HIDDEN) {
            var closingContent = getCurrentSheetContent();
            if (closingContent != null) closingContent.onSandiumWindowExitRequested();
        }
        float start = getCurrentOffsetPx();""")
    return {LENS:lens, CONTENT:content, COORD:coord}

def stage(root):
    candidates=[p for p in (root/A/"values").glob("*.xml")
                if p.is_file() and not p.is_symlink() and 'name="RawSPanelWindowMotion"' in p.read_text()]
    if len(candidates)!=1:
        raise ValueError("Expected a single packaged Menu exit style")
    out=transform(
        (root/LENS).read_text(), (root/CONTENT).read_text(), (root/COORD).read_text(),
        (root/MENU_EXIT).read_text(),candidates[0].read_text())
    for p,s in out.items():
        if (root/p).is_symlink(): raise ValueError("Not a regular source")
    for p,s in out.items(): (root/p).write_text(s)
    print("SANDIUM_LENS_NATIVE_MENU_EXIT_STAGED")

if __name__=="__main__": stage(Path(sys.argv[1]))
