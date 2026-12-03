"""Render native RawS Home shortcuts as one tile without writing presentation art to the cache."""
import base64
import hashlib
from pathlib import Path

PATH = "chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/SuggestionsTileView.java"
BEFORE = "ea55de322d26e31ef4d7e5b760736b52aceea4284db4bb1e76da52f9dc94e1d0"
KIT = Path(__file__).resolve().parent
ART = {
    "facebook": "509a9ce300063fab6950a771a7dfb803c09c82ad4ee51fb032ba7a0c59cb57a5",
    "instagram": "978b7289e94085889023c56059bb31bf8b43b763127fc6629ca441042a4f76c4",
    "x": "a630a34d065eaf2b6b464fe20e77c44e767538922312e45c9df09b393ee15f4c",
    "webstore": "e2e7ee799ece1e145054eae454f5deeac881065fed6e2d21812187f04c4dccfd",
}


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected Home shortcut anchor: " + old)
    return text.replace(old, new, 1)


def starter_data():
    encoded = []
    for name, digest in ART.items():
        path = KIT / "home-shortcut-art" / (name + ".png")
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing reviewed starter artwork: " + name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Wrong reviewed starter artwork: " + name)
        encoded.append(base64.b64encode(data).decode("ascii"))
    return encoded


def transform(text, starter_pngs):
    text = once(text, "import android.graphics.drawable.GradientDrawable;",
                """import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.util.Base64;""")
    text = once(text, "import org.chromium.build.annotations.Initializer;",
                """import androidx.core.graphics.drawable.RoundedBitmapDrawable;
import androidx.core.graphics.drawable.RoundedBitmapDrawableFactory;

import org.chromium.build.annotations.Initializer;
import org.chromium.build.annotations.Nullable;""")
    text = once(text, "    private boolean mHasRawSHomeTilePaint;",
                """    private boolean mHasRawSHomeTilePaint;
    private boolean mUseRawSHomeShortcutColor;
    private @Nullable GradientDrawable mRawSShortcutBacking;
    private @Nullable Bitmap mRawSLastShortcutArtwork;
    private int mRawSLastShortcutType = -1;""")
    text = once(text, """        mIconBackgroundView.setBackground(backing);
        if (stardust) {""", """        mIconBackgroundView.setBackground(backing);
        mUseRawSHomeShortcutColor =
                stardust && "io.github.sandeepbimt.raws".equals(getContext().getPackageName())
                        && mData.isCustomLink() && !mData.isAiMode();
        if (mUseRawSHomeShortcutColor) {
            mRawSShortcutBacking = backing;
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
        mRawSIconType = tile.getType();
        if (mUseRawSHomeShortcutColor) updateRawSShortcutColor();
    }

    private void updateRawSShortcutColor() {
        var backingView = mIconBackgroundView;
        var backing = mRawSShortcutBacking;
        if (backingView == null || backing == null) return;

        // Match the exact starter destinations, not an arbitrary URL on the host.
        int starter = rawSStarterIndex(mData.url.getSpec());
        Bitmap bitmap = starter >= 0 ? RawSStarterArtwork.ICONS[starter]
                : mRawSIconType == TileVisualType.ICON_REAL
                        ? rawSShortcutBitmap() : null;
        // The original icon is not touched. Its bitmap remains eligible for normal persistence.
        if (mRawSLastShortcutType == mRawSIconType && mRawSLastShortcutArtwork == bitmap) return;
        mRawSLastShortcutType = mRawSIconType;
        mRawSLastShortcutArtwork = bitmap;

        if (bitmap != null && (starter >= 0 || rawSCanUseFullTile(bitmap))) {
            RoundedBitmapDrawable art =
                    RoundedBitmapDrawableFactory.create(getResources(), bitmap);
            art.setCornerRadius(12 * getResources().getDisplayMetrics().density);
            art.setAntiAlias(true);
            art.setFilterBitmap(true);
            backingView.setBackground(art);
            mIconView.setAlpha(0f);
        } else {
            // Tiny or transparent images keep their original icon size. Use a site-colored
            // background only if the perimeter gives a reliable color; no hostname hue.
            int color = bitmap == null ? 0xFF30343B : rawSShortcutBitmapColor(bitmap);
            backing.setColors(new int[] {color, color});
            backing.setStroke(0, Color.TRANSPARENT);
            backingView.setBackground(backing);
            mIconView.setAlpha(1f);
        }
    }

    private @Nullable Bitmap rawSShortcutBitmap() {
        var icon = mIconView.getDrawable();
        Bitmap bitmap = icon instanceof RoundedBitmapDrawable rounded ? rounded.getBitmap()
                : icon instanceof BitmapDrawable plain ? plain.getBitmap() : null;
        if (bitmap == null || bitmap.isRecycled()
                || bitmap.getConfig() == Bitmap.Config.HARDWARE
                || bitmap.getWidth() <= 0 || bitmap.getHeight() <= 0) return null;
        return bitmap;
    }

    static int rawSStarterIndex(String url) {
        return switch (url) {
            case "https://www.facebook.com/" -> 0;
            case "https://www.instagram.com/" -> 1;
            case "https://x.com/" -> 2;
            case "https://chromewebstore.google.com/category/extensions" -> 3;
            default -> -1;
        };
    }

    private static boolean rawSCanUseFullTile(Bitmap bitmap) {
        int w = bitmap.getWidth();
        int h = bitmap.getHeight();
        if (Math.min(w, h) < 48 || 10 * Math.max(w, h) > 11 * Math.min(w, h)) return false;
        // Leave room for transparent logos instead of stretching a small mark. Artwork with
        // only rounded transparent corners can fill the tile, which is independently clipped.
        return rawSOpaquePerimeterCount(bitmap) >= 26;
    }

    private static int rawSPerimeterPixel(Bitmap bitmap, int side, int k) {
        int w = bitmap.getWidth() - 1;
        int h = bitmap.getHeight() - 1;
        int x = side < 2 ? (side == 0 ? w / 12 : w - w / 12) : w * (k + 2) / 11;
        int y = side < 2 ? h * (k + 2) / 11 : (side == 2 ? h / 12 : h - h / 12);
        return bitmap.getPixel(x, y);
    }

    private static int rawSOpaquePerimeterCount(Bitmap bitmap) {
        int count = 0;
        for (int side = 0; side < 4; side++) {
            for (int k = 0; k < 8; k++) {
                if (Color.alpha(rawSPerimeterPixel(bitmap, side, k)) >= 245) count++;
            }
        }
        return count;
    }

    private static int rawSShortcutBitmapColor(Bitmap bitmap) {
        // Take an actual perimeter color from a majority color bin. Black and white qualify.
        // Ignore transparent pixels and isolated saturated detail.
        int[] bins = new int[64];
        int selected = 0xFF30343B;
        int bestCount = 0;
        for (int side = 0; side < 4; side++) {
            for (int k = 0; k < 8; k++) {
                int color = rawSPerimeterPixel(bitmap, side, k);
                if (Color.alpha(color) < 245) continue;
                int bucket = ((Color.red(color) >> 6) << 4)
                        | ((Color.green(color) >> 6) << 2) | (Color.blue(color) >> 6);
                if (++bins[bucket] > bestCount) {
                    bestCount = bins[bucket];
                    selected = color | 0xFF000000;
                }
            }
        }
        if (bestCount >= 18) return selected;

        // For transparent art, choose a neutral that contrasts with the visible mark.
        int luma = 0;
        int pixels = 0;
        for (int y = 0; y < 7; y++) {
            for (int x = 0; x < 7; x++) {
                int color = bitmap.getPixel((bitmap.getWidth() - 1) * x / 6,
                        (bitmap.getHeight() - 1) * y / 6);
                if (Color.alpha(color) < 160) continue;
                luma += 54 * Color.red(color) + 183 * Color.green(color) + 19 * Color.blue(color);
                pixels++;
            }
        }
        return pixels > 0 && luma < pixels * 256 * 128 ? 0xFFE9EDF3 : 0xFF30343B;
    }

    private static class RawSStarterArtwork {
        // Lazily decoded once, only for the built-in shortcuts. Not a real site favicon.
        static final Bitmap[] ICONS = {
STARTER_PNGS
        };

        private static Bitmap decode(String base64) {
            byte[] png = Base64.decode(base64, Base64.DEFAULT);
            return java.util.Objects.requireNonNull(BitmapFactory.decodeByteArray(png, 0, png.length));
        }
    }""")
    text = once(text, "    private boolean mUseRawSHomeShortcutColor;",
                """    private boolean mUseRawSHomeShortcutColor;
    private int mRawSIconType;""")
    text = once(text, "        mData = tile.getData();",
                "        mData = tile.getData();\n        mRawSIconType = tile.getType();")
    # Chunks remain comfortably within Java's constant-pool UTF-8 limit.
    entries = []
    for png in starter_pngs:
        chunks = [png[i:i + 100] for i in range(0, len(png), 100)]
        entries.append("            decode(" + '\n                    + '.join(f'"{c}"' for c in chunks) + "),")
    return once(text, "STARTER_PNGS", "\n".join(entries))


def stage(root):
    path = Path(root) / PATH
    source = path.read_bytes()
    if path.is_symlink() or hashlib.sha256(source).hexdigest() != BEFORE:
        raise ValueError("Wrong source for Sandium Home tile styling")
    path.write_bytes(transform(source.decode("utf-8"), starter_data()).encode("utf-8"))
