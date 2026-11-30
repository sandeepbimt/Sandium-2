from pathlib import Path
import difflib
import sys

FEED = "chrome/android/feed/core/java/src/org/chromium/chrome/browser/feed/FeedSurfaceCoordinator.java"
PREVIEW = ("chrome/browser/ntp_customization/java/src/org/chromium/chrome/browser/"
           "ntp_customization/theme/upload_image/UploadImagePreviewCoordinator.java")

def replace(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a, b, 1)

def feed(s):
    s = replace(s, "(applied, differentTheme) -> {});",
                "(applied, differentTheme) -> {},\n"
                "                                this::drawRawSHomeWallpaperPreview);")
    anchor = "    private void cancelRawSHomeImageUpload() {"
    return replace(s, anchor, '''    // The crop preview is a second canvas, not a second Home instance. Draw
    // only the existing foreground layers; the selected bitmap remains under them.
    private void drawRawSHomeWallpaperPreview(Canvas canvas, View viewport) {
        int[] previewAt = new int[2];
        int[] homeAt = new int[2];
        viewport.getLocationOnScreen(previewAt);
        mRootView.getLocationOnScreen(homeAt);
        int save = canvas.save();
        canvas.translate(homeAt[0] - previewAt[0], homeAt[1] - previewAt[1]);
        var brand = mRawSHomeBrand;
        if (brand != null && mRawSHomeBrandPainting && !mRawSHomeBrandDest.isEmpty()) {
            Bitmap shadow = brand.shadow();
            if (shadow != null) {
                canvas.drawBitmap(shadow, null, mRawSHomeBrandShadowDest, mRawSHomeBrandShadowPaint);
            }
            canvas.drawBitmap(brand.image(), mRawSHomeBrandSource, mRawSHomeBrandDest,
                    mRawSHomeWallpaperPaint);
        }
        canvas.restoreToCount(save);

        // Keep the real toolbar above the editor's pinch hint and Save/Cancel row.
        int footer = Math.round(112 * viewport.getResources().getDisplayMetrics().density);
        int contentBottom = Math.max(0, viewport.getHeight() - footer);
        drawRawSHomePreviewView(canvas, mRawSHomeWallpaperTiles, previewAt, contentBottom, false);
        drawRawSHomePreviewView(canvas, mActivity.findViewById(R.id.toolbar), previewAt,
                contentBottom, true);
    }

    private static void drawRawSHomePreviewView(Canvas canvas, @Nullable View view,
            int[] previewAt, int contentBottom, boolean isToolbar) {
        if (view == null || !view.isShown() || !view.isLaidOut()
                || view.getWidth() <= 0 || view.getHeight() <= 0) return;
        int[] viewAt = new int[2];
        view.getLocationOnScreen(viewAt);
        int top = viewAt[1] - previewAt[1];
        if (isToolbar && top > contentBottom / 2) {
            top = Math.min(top, contentBottom - view.getHeight());
        }
        int save = canvas.save();
        if (canvas.clipRect(0, 0, canvas.getWidth(), contentBottom)) {
            canvas.translate(viewAt[0] - previewAt[0], top);
            canvas.clipRect(0, 0, view.getWidth(), view.getHeight());
            view.draw(canvas);
        }
        canvas.restoreToCount(save);
    }

''' + anchor)

def preview(s):
    for a, b in [
        ("import android.graphics.Bitmap;", "import android.graphics.Bitmap;\n"
         "import android.graphics.Canvas;\nimport android.graphics.ColorFilter;"),
        ("import android.graphics.Rect;", "import android.graphics.Rect;\n"
         "import android.graphics.PixelFormat;\nimport android.graphics.drawable.Drawable;"),
        ("import java.util.function.BooleanSupplier;", "import java.util.function.BiConsumer;\n"
         "import java.util.function.BooleanSupplier;"),
        ("    private @Nullable BooleanSupplier mRawSHomeCanApply;",
         "    private @Nullable BooleanSupplier mRawSHomeCanApply;\n"
         "    private @Nullable Drawable mRawSHomePreviewOverlay;\n"
         "    private View.@Nullable OnLayoutChangeListener mRawSHomeOverlayLayoutListener;")
    ]:
        s = replace(s, a, b)
    s = replace(s, '''            UploadImagePreviewClickedCallback uploadImagePreviewClickedCallback) {
        mPreviewPropertyModel =''', '''            UploadImagePreviewClickedCallback uploadImagePreviewClickedCallback) {
        this(activity, profile, bitmap, fileIdHash, uploadImagePreviewClickedCallback, null);
    }

    /** A foreground renderer for the standalone Sandium Home wallpaper picker. */
    public UploadImagePreviewCoordinator(
            Activity activity,
            Profile profile,
            Bitmap bitmap,
            @Nullable String fileIdHash,
            UploadImagePreviewClickedCallback uploadImagePreviewClickedCallback,
            @Nullable BiConsumer<Canvas, View> homeForeground) {
        mPreviewPropertyModel =''')
    s = replace(s,
        '''                ChromeFeatureList.sNewTabPageCustomizationV2ShowLogoAndSearchBox.getValue();''',
        '''                homeForeground == null
                        && ChromeFeatureList.sNewTabPageCustomizationV2ShowLogoAndSearchBox.getValue();''')
    s = replace(s, '''        mDialog.show();''', '''        if (homeForeground != null) {
            mPreviewPropertyModel.set(LOGO_VISIBILITY, View.GONE);
            mPreviewPropertyModel.set(SEARCH_BOX_HEIGHT, 0);
            var crop = mCropImageView;
            if (crop != null) installRawSHomePreviewOverlay(crop, homeForeground);
        }

        mDialog.show();''')
    s = replace(s, "    private void updateSearchBoxWidthPreview() {", '''    private void installRawSHomePreviewOverlay(
            CropImageView crop, BiConsumer<Canvas, View> foreground) {
        // An overlay doesn't participate in hit testing or change the saved crop.
        Drawable overlay = new Drawable() {
            @Override
            public void draw(Canvas canvas) {
                foreground.accept(canvas, crop);
            }

            @Override
            public void setAlpha(int alpha) {}

            @Override
            public void setColorFilter(@Nullable ColorFilter colorFilter) {}

            @Override
            public int getOpacity() {
                return PixelFormat.TRANSLUCENT;
            }
        };
        mRawSHomePreviewOverlay = overlay;
        crop.getOverlay().add(overlay);
        if (crop.isLaidOut()) overlay.setBounds(0, 0, crop.getWidth(), crop.getHeight());
        View.OnLayoutChangeListener listener = (v, left, top, right, bottom, ol, ot, or, ob) ->
                overlay.setBounds(0, 0, right - left, bottom - top);
        mRawSHomeOverlayLayoutListener = listener;
        crop.addOnLayoutChangeListener(listener);
    }

    private void updateSearchBoxWidthPreview() {''')
    s = replace(s, '''            mCropImageView.destroy();''', '''            if (mRawSHomeOverlayLayoutListener != null) {
                mCropImageView.removeOnLayoutChangeListener(mRawSHomeOverlayLayoutListener);
                mRawSHomeOverlayLayoutListener = null;
            }
            if (mRawSHomePreviewOverlay != null) {
                mCropImageView.getOverlay().remove(mRawSHomePreviewOverlay);
                mRawSHomePreviewOverlay = null;
            }
            mCropImageView.destroy();''')
    return s

if __name__ == "__main__":
    root = Path(sys.argv[1])
    for target, transform in [(FEED, feed), (PREVIEW, preview)]:
        text = (root / target).read_text()
        changed = transform(text)
        print(f"diff --git a/{target} b/{target}")
        print(''.join(difflib.unified_diff(text.splitlines(True), changed.splitlines(True),
              fromfile=f'a/{target}', tofile=f'b/{target}')), end='')
