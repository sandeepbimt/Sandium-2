from pathlib import Path
import sys

REL = Path("chrome/android/java/src/org/chromium/chrome/browser/settings/RawsGlobalShieldSheet.java")
IMPORTS = """import org.chromium.components.browser_ui.bottomsheet.BottomSheetController;
import org.chromium.components.browser_ui.bottomsheet.BottomSheetControllerFactory;
import org.chromium.components.browser_ui.bottomsheet.BottomSheetObserver;
import org.chromium.components.browser_ui.bottomsheet.ManagedBottomSheetController;
import org.chromium.components.browser_ui.widget.scrim.ScrimManager;
import org.chromium.ui.KeyboardVisibilityDelegate;
import org.chromium.ui.base.ImmutableWeakReference;
import org.chromium.ui.insets.InsetObserver;"""
ORIGINAL_SHOW = """        RawsGlobalShieldSheet sheet = new RawsGlobalShieldSheet(context, controller, activeTab);"""
HOST = '''
    // Lens-only native sheet host. Menu and other Android sheets are not reparented.
    // The window that draws the Lens surface owns its blur, so there is no moving blur crop.
    private static final class LensBlurWindow {
        private static final WeakHashMap<ComponentActivity, WeakReference<LensBlurWindow>>
                sWindows = new WeakHashMap<>();

        private final ComponentActivity mActivity;
        private final Dialog mDialog;
        private final FrameLayout mRoot;
        private final ManagedBottomSheetController mController;
        private final BottomSheetController mActivitySheet;
        private final ScrimManager mScrim;
        private final OnBackPressedCallback mBack;
        private boolean mClosed;
        private boolean mHasContent;
        private final androidx.lifecycle.DefaultLifecycleObserver mLifetime =
                new androidx.lifecycle.DefaultLifecycleObserver() {
                    @Override public void onDestroy(androidx.lifecycle.LifecycleOwner owner) {
                        finish();
                    }
                };

        private final BottomSheetObserver mSheetObserver = new BottomSheetObserver() {
            @Override public void onSheetContentChanged(@Nullable BottomSheetContent content) {
                if (content != null) {
                    mHasContent = true;
                } else if (mHasContent) {
                    // Do not destroy the native controller inside its observer dispatch.
                    mRoot.post(() -> {
                        if (mController.getCurrentSheetContent() == null) finish();
                    });
                }
            }
        };

        private final BottomSheetObserver mActivityObserver = new BottomSheetObserver() {
            @Override public void onSheetContentChanged(@Nullable BottomSheetContent content) {
                if (content != null) mRoot.post(() -> finish());
            }
        };

        private LensBlurWindow(ComponentActivity activity, Dialog dialog,
                android.view.Window window, BottomSheetController activitySheet) {
            mActivity = activity;
            mDialog = dialog;
            mActivitySheet = activitySheet;
            mRoot = new FrameLayout(activity);
            mScrim = new ScrimManager(activity, mRoot, ScrimManager.ScrimClient.NONE);

            dialog.setContentView(mRoot);
            dialog.setCancelable(false);
            window.setWindowAnimations(0);
            window.setBackgroundDrawable(
                    new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT));
            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND);
            // The sheet takes touch, but lets the activity own key focus and IME as before.
            window.addFlags(android.view.WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                    | android.view.WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM
                    | android.view.WindowManager.LayoutParams.FLAG_BLUR_BEHIND);
            var attrs = window.getAttributes();
            attrs.setBlurBehindRadius(Math.round(
                    22f * activity.getResources().getDisplayMetrics().density));
            attrs.width = ViewGroup.LayoutParams.MATCH_PARENT;
            attrs.height = ViewGroup.LayoutParams.MATCH_PARENT;
            window.setAttributes(attrs);
            var insets = new InsetObserver(
                    new ImmutableWeakReference<View>(window.getDecorView()),
                    new ImmutableWeakReference<Context>(activity),
                    /* enableKeyboardOverlayMode= */ false,
                    /* enableExtraEdgeToEdgeLogging= */ false);
            mController = BottomSheetControllerFactory.createFullWidthBottomSheetController(
                    () -> mScrim, window, KeyboardVisibilityDelegate.getInstance(),
                    () -> mRoot, insets);
            mController.addObserver(mSheetObserver);
            mDialog.setOnDismissListener(unused -> finish());
            mBack = new OnBackPressedCallback(true) {
                @Override public void handleOnBackPressed() {
                    if (!mController.handleBackPress()) {
                        var content = mController.getCurrentSheetContent();
                        if (content != null) {
                            mController.hideContent(content, /* animate= */ true);
                        } else {
                            finish();
                        }
                    }
                }
            };
        }

        static boolean maybeShow(
                Context context, BottomSheetController activitySheet, @Nullable Tab tab) {
            if (android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.S
                    || tab == null || tab.isIncognito()
                    || !(ContextUtils.activityFromContext(context) instanceof ComponentActivity owner)
                    || owner.isInMultiWindowMode() || owner.isInPictureInPictureMode()
                    || owner.isFinishing() || owner.isDestroyed()
                    || !owner.hasWindowFocus()
                    || (owner.getWindow().getAttributes().flags
                            & android.view.WindowManager.LayoutParams.FLAG_SECURE) != 0) {
                return false;
            }
            var capturedInsets = owner.getWindow().getDecorView().getRootWindowInsets();
            if (capturedInsets != null && capturedInsets.isVisible(
                    android.view.WindowInsets.Type.ime())) return false;
            var accessibility = owner.getSystemService(
                    android.view.accessibility.AccessibilityManager.class);
            if (accessibility != null && accessibility.isTouchExplorationEnabled()) return false;
            var running = sWindows.get(owner);
            if (running != null && running.get() != null) return true;
            var manager = owner.getSystemService(android.view.WindowManager.class);
            if (manager == null || !manager.isCrossWindowBlurEnabled()) return false;
            Dialog dialog = new Dialog(owner, android.R.style.Theme_Translucent_NoTitleBar);
            var window = dialog.getWindow();
            if (window == null) return false;
            var host = new LensBlurWindow(owner, dialog, window, activitySheet);
            return host.present(context, tab);
        }

        private boolean present(Context context, Tab tab) {
            sWindows.put(mActivity, new WeakReference<>(this));
            try {
                mDialog.show();
            } catch (IllegalArgumentException | android.view.WindowManager.BadTokenException e) {
                finish();
                return false;
            }
            mActivitySheet.addObserver(mActivityObserver);
            mActivity.getLifecycle().addObserver(mLifetime);
            mActivity.getOnBackPressedDispatcher().addCallback(mActivity, mBack);
            var sheet = new RawsGlobalShieldSheet(context, mController, tab);
            sOpen.put(mController, new WeakReference<>(sheet));
            if (!mController.requestShowContent(sheet, /* animate= */ true)) {
                sheet.close();
                finish();
                return false;
            }
            return true;
        }

        private void finish() {
            if (mClosed) return;
            mClosed = true;
            mActivity.getLifecycle().removeObserver(mLifetime);
            mBack.remove();
            mActivitySheet.removeObserver(mActivityObserver);
            mController.removeObserver(mSheetObserver);
            mController.destroy();
            mScrim.destroy();
            sWindows.remove(mActivity);
            if (mDialog.isShowing()) mDialog.dismiss();
        }
    }

'''

def once(src, before, after):
    if src.count(before) != 1:
        raise ValueError("Missing or duplicate anchor: " + before[:85])
    return src.replace(before, after, 1)

def transform(src):
    if "class LensBlurWindow" in src or "startSandiumBackdrop(" in src:
        raise ValueError("Replace the old Lens stager, do not stack two backdrop implementations")
    if "import android.app.Dialog;" not in src:
        src = once(src, "import android.app.Activity;", "import android.app.Activity;\nimport android.app.Dialog;")
    src = once(src, "import org.chromium.components.browser_ui.bottomsheet.BottomSheetController;", IMPORTS)
    src = once(src, "    public static void show(Context context, BottomSheetController controller) {",
               HOST + "    public static void show(Context context, BottomSheetController controller) {")
    return once(src, ORIGINAL_SHOW,
                "        if (LensBlurWindow.maybeShow(context, controller, activeTab)) return;\n" + ORIGINAL_SHOW)

if __name__ == "__main__":
    target = Path(sys.argv[1]) / REL
    if target.is_symlink() or not target.is_file():
        raise ValueError("Lens target must be a regular file")
    target.write_text(transform(target.read_text()))
    print("SANDIUM_LENS_WINDOW_BLUR_BEHIND_STAGED", flush=True)

