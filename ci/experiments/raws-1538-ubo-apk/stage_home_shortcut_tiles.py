"""Style custom Home shortcut tiles, without changing the favicon store."""
import hashlib
from pathlib import Path

PATH = "chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/SuggestionsTileView.java"
BEFORE = "ea55de322d26e31ef4d7e5b760736b52aceea4284db4bb1e76da52f9dc94e1d0"

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected Home shortcut anchor: " + old)
    return text.replace(old, new, 1)

def transform(text):
    text = once(text, "import android.graphics.drawable.GradientDrawable;", """import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;""")
    text = once(text, "    private boolean mHasRawSHomeTilePaint;",
                "    private boolean mHasRawSHomeTilePaint;\n    private boolean mUseRawSHomeShortcutColor;")
    text = once(text, """        mIconBackgroundView.setBackground(backing);
        if (stardust) {""", """        mIconBackgroundView.setBackground(backing);
        mUseRawSHomeShortcutColor =
                stardust && "io.github.sandeepbimt.raws".equals(getContext().getPackageName())
                        && mData.isCustomLink() && !mData.isAiMode();
        if (mUseRawSHomeShortcutColor) {
            var title = getTitleView();
            title.setSingleLine(false);
            title.setMinLines(1);
            title.setMaxLines(2);
            title.setEllipsize(TextUtils.TruncateAt.END);
            mIconBackgroundView.setVisibility(VISIBLE);
            updateRawSShortcutColor();
        }
        if (stardust) {""")
    text = once(text, """        setIconTint(tile.getIconTint());
    }""", """        setIconTint(tile.getIconTint());
        if (mUseRawSHomeShortcutColor) updateRawSShortcutColor();
    }

    private void updateRawSShortcutColor() {
        var backingView = mIconBackgroundView;
        if (backingView == null || !(backingView.getBackground() instanceof GradientDrawable backing)) {
            return;
        }
        int hue = Math.floorMod(mData.url.getHost().hashCode(), 360);
        int color = Color.HSVToColor(new float[] {hue, 0.38f, 0.35f});
        if (mIconView.getDrawable() instanceof BitmapDrawable drawable) {
            Bitmap bitmap = drawable.getBitmap();
            if (bitmap != null && !bitmap.isRecycled()
                    && bitmap.getConfig() != Bitmap.Config.HARDWARE
                    && bitmap.getWidth() > 0 && bitmap.getHeight() > 0) {
                color = rawSShortcutBitmapColor(bitmap, color);
            }
        }
        backing.setColors(new int[] {color, color});
        backing.setStroke(0, Color.TRANSPARENT);
    }

    private static int rawSShortcutBitmapColor(Bitmap bitmap, int fallback) {
        int w = bitmap.getWidth();
        int h = bitmap.getHeight();
        float score = 0f;
        int selected = fallback;
        var hsv = new float[3];
        for (int i = 0; i < 8; i++) {
            for (int side = 0; side < 4; side++) {
                int x = side < 2 ? side * (w - 1) : (w - 1) * i / 7;
                int y = side < 2 ? (h - 1) * i / 7 : (side - 2) * (h - 1);
                int color = bitmap.getPixel(x, y);
                if (Color.alpha(color) < 200) continue;
                Color.colorToHSV(color, hsv);
                float candidate = hsv[1] * hsv[2];
                if (candidate > score) {
                    score = candidate;
                    // Prefer the site's palette, but retain an edge around the unmodified icon.
                    hsv[2] = Math.max(0.29f, Math.min(0.70f, hsv[2] * 0.75f));
                    selected = Color.HSVToColor(hsv);
                }
            }
        }
        return score >= 0.18f ? selected : fallback;
    }""")
    return text

def stage(root):
    path = Path(root) / PATH
    source = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(source).hexdigest() != BEFORE:
        raise ValueError("Wrong source for Sandium Home tile styling")
    path.write_bytes(transform(source.decode("utf-8")).encode("utf-8"))
