"""One bounded in-memory real-content preview behind the phone omnibox."""
from pathlib import Path
import sys

O = Path("chrome/browser/ui/android/omnibox/java/src/org/chromium/chrome/browser/omnibox")
J = Path("content/public/android/java/src/org/chromium")
C = Path("content/browser/web_contents")
MED = O / "LocationBarMediator.java"
CON = O / "suggestions/OmniboxSuggestionsContainer.java"
AC = O / "suggestions/AutocompleteCoordinator.java"
BIND = O / "suggestions/SuggestionListViewBinder.java"
API = J / "content_public/browser/WebContents.java"
IMPL = J / "content/browser/webcontents/WebContentsImpl.java"
NATIVE = C / "web_contents_android.cc"
HEADER = C / "web_contents_android.h"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected Android backdrop preimage: " + old[:100])
    return s.replace(old, new, 1)

def before(s, anchor, insertion):
    return once(s, anchor, insertion + anchor)

CAPTURE = """    private int mSandiumBackdropGeneration;
    private @Nullable OmniboxSuggestionsContainer mSandiumBackdropContainer;
    private @Nullable GURL mSandiumBackdropUrl;

    private void clearSandiumKeyboardBackdrop() {
        ++mSandiumBackdropGeneration;
        mSandiumBackdropUrl = null;
        if (mAutocompleteCoordinator != null) {
            mAutocompleteCoordinator.cancelSandiumBackdropDelivery();
        }
        var container = mSandiumBackdropContainer;
        mSandiumBackdropContainer = null;
        if (container != null) container.setSandiumBackdrop(null);
    }

    private static boolean canPreviewSandiumBackdrop(Tab tab) {
        var windowAndroid = tab.getWindowAndroid();
        var activity = windowAndroid == null ? null : windowAndroid.getActivity().get();
        return activity != null && !activity.isFinishing() && !activity.isDestroyed()
                && activity.hasWindowFocus() && !activity.isInMultiWindowMode()
                && !activity.isInPictureInPictureMode()
                && (activity.getWindow().getAttributes().flags
                        & android.view.WindowManager.LayoutParams.FLAG_SECURE) == 0;
    }

    private void startSandiumKeyboardBackdrop(Tab tab) {
        if (mIsTablet || tab.isOffTheRecord()
                || !mLocationBarDataProvider.hasTab() || !canPreviewSandiumBackdrop(tab)) return;
        var url = tab.getUrl();
        boolean home = tab.isNativePage() && OmniboxUrlUtils.isNtpUrl(url);
        if (!home && (tab.isNativePage()
                || !("https".equals(url.getScheme()) || "http".equals(url.getScheme())))) return;
        var contentView = tab.getView();
        if (contentView == null || !contentView.isShown() || !contentView.isAttachedToWindow()
                || contentView.getWidth() <= 0 || contentView.getHeight() <= 0) return;
        mSandiumBackdropUrl = url;
        final int generation = mSandiumBackdropGeneration;
        final long deadline = android.os.SystemClock.uptimeMillis() + 420L;
        final int width = contentView.getWidth();
        final int height = contentView.getHeight();
        final int sampleHeight = Math.max(1, Math.min(160, Math.round(40f * height / width)));
        org.chromium.base.Callback<@Nullable Bitmap> apply = bitmap -> {
            if (bitmap == null || !mUrlHasFocus || generation != mSandiumBackdropGeneration
                    || android.os.SystemClock.uptimeMillis() > deadline
                    || mLocationBarDataProvider.getTab() != tab || tab.isOffTheRecord()
                    || !url.equals(tab.getUrl()) || !canPreviewSandiumBackdrop(tab)
                    || mAutocompleteCoordinator == null) return;
            mAutocompleteCoordinator.whenSuggestionsContainerReadyForSandiumBackdrop(container -> {
                if (!mUrlHasFocus || generation != mSandiumBackdropGeneration
                        || android.os.SystemClock.uptimeMillis() > deadline
                        || mLocationBarDataProvider.getTab() != tab || tab.isOffTheRecord()
                        || !url.equals(tab.getUrl()) || !canPreviewSandiumBackdrop(tab)) return;
                mSandiumBackdropContainer = container;
                container.setSandiumBackdrop(bitmap);
            });
        };
        if (home) {
            // The New Tab Page is a native view, not part of the renderer surface.
            try {
                var sample = android.graphics.Bitmap.createBitmap(40, sampleHeight,
                        android.graphics.Bitmap.Config.ARGB_8888);
                var canvas = new android.graphics.Canvas(sample);
                canvas.scale(40f / width, (float) sampleHeight / height);
                contentView.draw(canvas);
                // Avoid synchronously inflating/reparenting during the focus callback.
                mLocationBarLayout.post(() -> apply.onResult(sample));
            } catch (RuntimeException | OutOfMemoryError unavailable) {
                // Hardware-only Home artwork or pressure: keep the stock backdrop.
            }
        } else {
            var contents = tab.getWebContents();
            if (contents != null && !contents.isDestroyed()) {
                contents.captureSandiumSearchBackdrop(40, sampleHeight, apply);
            }
        }
    }

"""

VIEW = """    private @Nullable Bitmap mSandiumBackdrop;
    private int mSandiumStockColor;
    private boolean mSandiumStockTransparent;

    public void setSandiumBackdrop(@Nullable Bitmap bitmap) {
        mSandiumBackdrop = bitmap;
        updateSandiumBackdropPaint();
    }

    void updateSandiumBackdropColors(int backgroundColor, boolean transparentContainer) {
        mSandiumStockColor = backgroundColor;
        mSandiumStockTransparent = transparentContainer;
        updateSandiumBackdropPaint();
    }

    private void updateSandiumBackdropPaint() {
        var bitmap = mSandiumBackdrop;
        if (bitmap == null) {
            mDropdown.setBackgroundColor(mSandiumStockColor);
            setBackgroundColor(mSandiumStockTransparent
                    ? android.graphics.Color.TRANSPARENT : mSandiumStockColor);
            return;
        }
        // Only the small frame is blurred; the suggestions and the IME still draw normally.
        // Oversample the downsampled frame with filtered drawing and retain its aspect ratio.
        mDropdown.setBackgroundColor(android.graphics.Color.TRANSPARENT);
        setBackground(new android.graphics.drawable.Drawable() {
            private final android.graphics.Paint mPaint =
                    new android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG);
            private final android.graphics.RectF mDestination = new android.graphics.RectF();

            @Override public void draw(android.graphics.Canvas canvas) {
                var bounds = getBounds();
                if (bounds.isEmpty()) return;
                // Preserve the original vertical composition; cover the lower edge on short frames.
                float scale = Math.max((float) bounds.width() / bitmap.getWidth(),
                        (float) bounds.height() / bitmap.getHeight());
                float w = bitmap.getWidth() * scale;
                float x = bounds.exactCenterX() - w / 2f;
                mDestination.set(x, bounds.top, x + w, bounds.top + bitmap.getHeight() * scale);
                int save = canvas.save();
                canvas.clipRect(bounds);
                canvas.drawBitmap(bitmap, null, mDestination, mPaint);
                int color = mSandiumStockColor;
                canvas.drawColor((color & 0x00ffffff) | 0x26000000);
                canvas.restoreToCount(save);
            }

            @Override public void setAlpha(int alpha) {
                mPaint.setAlpha(alpha);
                invalidateSelf();
            }
            @Override public void setColorFilter(
                    @Nullable ColorFilter filter) {
                mPaint.setColorFilter(filter);
                invalidateSelf();
            }
            @Override public int getOpacity() {
                return android.graphics.PixelFormat.TRANSLUCENT;
            }
        });
    }

"""

def transform(files):
    out = dict(files)
    x = once(out[MED], "import android.graphics.Rect;",
             "import android.graphics.Bitmap;\nimport android.graphics.Rect;")
    x = before(x, "    /*package */ void onUrlFocusChange(UrlBarFocusChangeInfo info) {", CAPTURE)
    x = once(x, "        setUrlFocusChangeInProgress(true);\n        mUrlHasFocus = hasFocus;",
        """        clearSandiumKeyboardBackdrop();
        setUrlFocusChangeInProgress(true);
        mUrlHasFocus = hasFocus;
        if (hasFocus) {
            var sandiumTab = mLocationBarDataProvider.getTab();
            if (sandiumTab != null) startSandiumKeyboardBackdrop(sandiumTab);
        }""")
    for method in ("    /* package */ void destroy() {", "    public void onTabChanged(@Nullable Tab previousTab) {",
            "    public void onPauseWithNative() {",
            "    public void onIncognitoStateChanged() {"):
        x = once(x, method, method+"\n        clearSandiumKeyboardBackdrop();")
    x = once(x, "    public void onUrlChanged(boolean isTabChanging) {",
        """    public void onUrlChanged(boolean isTabChanging) {
        if (mSandiumBackdropUrl != null
                && !mSandiumBackdropUrl.equals(mLocationBarDataProvider.getCurrentGurl())) {
            clearSandiumKeyboardBackdrop();
        }""")
    x = once(x, "    private void onWindowFocusChanged(boolean windowHasFocus) {",
        """    private void onWindowFocusChanged(boolean windowHasFocus) {
        if (!windowHasFocus) clearSandiumKeyboardBackdrop();""")
    out[MED] = x
    out[CON] = once(out[CON], "import android.content.res.Configuration;",
                   "import android.content.res.Configuration;\n"
                   "import android.graphics.Bitmap;\nimport android.graphics.ColorFilter;")
    out[CON] = before(out[CON], "    public OmniboxSuggestionsContainer(Context context, @Nullable AttributeSet attrs) {", VIEW)
    marker = "    public @Nullable OmniboxSuggestionsContainer getSuggestionsContainer() {"
    out[AC] = before(out[AC], marker, """    private @Nullable Callback<OmniboxSuggestionsContainer> mSandiumBackdropDelivery;

    public void whenSuggestionsContainerReadyForSandiumBackdrop(
            Callback<OmniboxSuggestionsContainer> callback) {
        // Do not force inflation for a cosmetic preview.
        if (mContainer != null) {
            callback.onResult(mContainer);
        } else {
            mSandiumBackdropDelivery = callback;
        }
    }

    public void cancelSandiumBackdropDelivery() {
        mSandiumBackdropDelivery = null;
    }

""")
    out[AC] = once(out[AC], "            mCallbacks.clear();",
        """            mCallbacks.clear();
            var backdropDelivery = mSandiumBackdropDelivery;
            mSandiumBackdropDelivery = null;
            if (backdropDelivery != null && mContainer == suggestionsContainer) {
                backdropDelivery.onResult(suggestionsContainer);
            }""")
    out[BIND] = once(out[BIND], """        holder.dropdown.setBackgroundColor(backgroundColor);

        if (model.get(SuggestionListProperties.IS_LARGE_SCREEN)
                && layoutMode != FuseboxLayoutMode.SUGGESTIONS_POPOVER) {
            holder.container.setBackgroundColor(Color.TRANSPARENT);
        } else {
            holder.container.setBackgroundColor(backgroundColor);
        }""", """        holder.container.updateSandiumBackdropColors(backgroundColor,
                model.get(SuggestionListProperties.IS_LARGE_SCREEN)
                        && layoutMode != FuseboxLayoutMode.SUGGESTIONS_POPOVER);""")
    if out[BIND].count("Color.") == 0:
        out[BIND] = once(out[BIND], "import android.graphics.Color;\n", "")
    marker = "    void captureContentAsBitmapForTesting(Callback<Bitmap> callback);"
    out[API] = before(out[API], marker, """    /** Returns one bounded in-memory frame for a focused regular-phone search backdrop. */
    default void captureSandiumSearchBackdrop(int width, int height,
            Callback<@Nullable Bitmap> callback) {
        callback.onResult(null);
    }

""")
    out[IMPL] = before(out[IMPL], "    @Override\n    public void captureContentAsBitmapForTesting(",
"""    @Override
    public void captureSandiumSearchBackdrop(int width, int height,
            Callback<@Nullable Bitmap> callback) {
        if (isDestroyed()) {
            callback.onResult(null);
            return;
        }
        WebContentsImplJni.get().captureSandiumSearchBackdrop(
                mNativeWebContentsAndroid, width, height, callback);
    }

""")
    out[IMPL] = before(out[IMPL], "        void captureContentAsBitmapForTesting(",
"""        void captureSandiumSearchBackdrop(long nativeWebContentsAndroid, int width, int height,
                Callback<@Nullable Bitmap> callback);

""")
    out[HEADER] = before(out[HEADER], "  void CaptureContentAsBitmapForTesting(",
"""  void CaptureSandiumSearchBackdrop(
      JNIEnv* env,
      int32_t width,
      int32_t height,
      const base::android::JavaRef<jobject>& callback);
""")
    # Stock Android compositor frame readback, reduced before crossing JNI.
    src = before(out[NATIVE], '#include "base/threading/scoped_blocking_call.h"',
            '#include "base/task/bind_post_task.h"\n'
            '#include "base/time/time.h"\n')
    src = once(src, '#include "cc/input/android/offset_tag_android.h"',
            '#include "cc/input/android/offset_tag_android.h"\n'
            '#include "components/viz/common/frame_sinks/copy_output_result.h"')
    out[NATIVE] = before(src, "void WebContentsAndroid::CaptureContentAsBitmapForTesting(",
"""void WebContentsAndroid::CaptureSandiumSearchBackdrop(
    JNIEnv* env,
    int32_t width,
    int32_t height,
    const base::android::JavaRef<jobject>& callback) {
  auto* view = web_contents_->GetRenderWidgetHostView();
  if (!view || width <= 0 || width > 48 || height <= 0 || height > 160 ||
      web_contents_->GetBrowserContext()->IsOffTheRecord() ||
      !view->IsSurfaceAvailableForCopy()) {
    base::android::RunObjectCallbackAndroid(callback, ScopedJavaLocalRef<jobject>());
    return;
  }
  auto deliver = base::BindPostTaskToCurrentDefault(base::BindOnce(
          [](base::WeakPtr<WebContentsAndroid> owner,
             const base::android::ScopedJavaGlobalRef<jobject>& callback,
             CopyFromSurfaceResult result) {
            if (!owner) return;
            if (!result.has_value() || result->bitmap.drawsNothing()) {
              base::android::RunObjectCallbackAndroid(
                  callback, ScopedJavaLocalRef<jobject>());
              return;
            }
            base::android::RunObjectCallbackAndroid(
                callback, gfx::ConvertToJavaBitmap(
                    result->bitmap, gfx::OomBehavior::kReturnNullOnOom));
          },
          weak_factory_.GetWeakPtr(),
          base::android::ScopedJavaGlobalRef<jobject>(env, callback)));
  view->CopyFromSurface(
      gfx::Rect(), gfx::Size(width, height), base::Milliseconds(300),
      base::BindOnce(
          [](base::OnceCallback<void(CopyFromSurfaceResult)> deliver,
             const CopyFromSurfaceResult& result) {
            std::move(deliver).Run(result);
          },
          std::move(deliver)));
}

""")
    return out

def stage(root):
    root = Path(root)
    paths = (MED,CON,AC,BIND,API,IMPL,NATIVE,HEADER)
    sources = {}
    for p in paths:
        file = root / p
        if file.is_symlink() or not file.is_file():
            raise ValueError(f"Missing source {p}")
        sources[p] = file.read_text()
    for p, s in transform(sources).items():
        (root/p).write_text(s)
    print("SANDIUM_KEYBOARD_BACKDROP_STAGED", flush=True)

if __name__ == "__main__":
    stage(sys.argv[1])
