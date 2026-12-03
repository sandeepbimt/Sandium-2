"""Retain real Home favicons as native shortcut models are refreshed/replaced."""
import hashlib
from pathlib import Path

_TILES = (
    "chrome/android/java/src/org/chromium/chrome/browser/suggestions/tile/"
)
RENDERER = _TILES + "TileRenderer.java"
GROUP = _TILES + "TileGroup.java"

# Start from the locked production-restore TileRenderer postimage (176bb605)
# and replay both pinned icon patches and stage_home_icon_durability.renderer.
# TileGroup is the original locked Chromium M158 source.
INPUTS = {
    RENDERER: "3c0e1b8eafd038eda20e6e8eefb898b150bacbfd5c00faf13ad26ba7caae45a8",
    GROUP: "5e0a6b6723fdfb7a19737d6dc70b6afe2cda92291d87e52f4898d965045a4b99",
}

def _once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Expected exactly one favicon render handoff anchor: " + before)
    return text.replace(before, after, 1)


def renderer(text):
    text = _once(text, """            Profile profile = mProfile;
            mRawSManualShortcutProfile = profile != null && profile.isNativeInitialized()
                            && !profile.isOffTheRecord()
                            && "io.github.sandeepbimt.raws".equals(mContext.getPackageName())
                            && (tile.isCustomLink() || tile.getSource() == TileSource.CUSTOM_LINKS)
                    ? profile : null;
""", """            // The native regular-profile pinned list, not a transient TileSource,
            // decides whether this exact URL belongs in the durable icon store.
            mRawSManualShortcutProfile = getRawSManualShortcutProfile();
""")
    text = _once(text, """    public void updateIcon(final Tile tile, TileGroup.TileSetupDelegate setupDelegate) {
        if (isSearchTile(tile)) {
""", """    public void updateIcon(final Tile tile, TileGroup.TileSetupDelegate setupDelegate) {
        // Retain the last real bitmap before an asynchronous cache miss can
        // replace it during history deletion and a live model refresh.
        cacheRenderedRawSManualShortcutIcon(tile);
        if (isSearchTile(tile)) {
""")
    text = _once(text, "private void loadIcon(Tile tile, int minIconSize) {",
                 "private void loadIcon(Tile tile, int minIconSize, "
                 "TileGroup.TileSetupDelegate setupDelegate) {")
    text = _once(text, """                    setTileIconFromBitmap(current, saved);
                    if (mLoadCompleteCallback != null) mLoadCompleteCallback.run();
""", """                    setTileIconFromBitmap(current, saved);
                    if (mLoadCompleteCallback != null) mLoadCompleteCallback.run();
                    requestShortcutIconUpgrade(current, saved, setupDelegate);
""")
    text = _once(text, ".loadIcon(tile, mMinIconSize);",
                 ".loadIcon(tile, mMinIconSize, setupDelegate);")
    text = _once(text, "        private void requestHistoryIcon(Tile tile, int minIconSize) {",
                 """        private void requestShortcutIconUpgrade(
                Tile tile, Bitmap saved, TileGroup.TileSetupDelegate setupDelegate) {
            ImageFetcher fetcher = mImageFetcher;
            if (fetcher == null || rawSIconEdge(saved) >= 48
                    || SuggestionsTileView.rawSStarterIndex(tile.getUrl().getSpec()) >= 0) {
                return;
            }

            WeakReference<Tile> target = new WeakReference<>(tile);
            Drawable presented = tile.getIcon();
            // Reuse Chromium's local favicon lookup; do not make a network request or
            // wait on this best-effort upgrade before showing the saved icon.
            fetcher.makeLargeIconRequest(tile.getUrl(), 48, (icon, color, fallback, iconType) -> {
                Tile current = target.get();
                if (current == null || icon == null || rawSIconEdge(icon) < 48
                        || current.getIcon() != presented) return;
                setupDelegate.maybePublishRawSShortcutIcon(current, () -> {
                    Profile profile = mRawSManualShortcutProfile;
                    // The native read rechecks the same exact URL and generation ticket.
                    Bitmap latest = readSavedManualShortcutIcon(current);
                    if (profile == null || latest == null
                            || rawSIconEdge(icon) <= rawSIconEdge(latest)) return false;
                    String png = encodeRawSManualFavicon(icon);
                    Bitmap bounded = decodeRawSManualFavicon(png);
                    if (bounded != null && rawSIconEdge(bounded) > rawSIconEdge(latest)) {
                        MostVisitedSitesBridge.saveRawSManualFavicon(
                                profile, current.getUrl(), mRawSFaviconTicket, png);
                    }
                    current.setIconType(iconType);
                    setTileIconFromBitmap(current, icon);
                    return true;
                });
            });
        }

        private void requestHistoryIcon(Tile tile, int minIconSize) {""")
    return _once(
        text, "    public void setTileIconFromBitmap(Tile tile, Bitmap icon) {",
        """    private static int rawSIconEdge(Bitmap bitmap) {
        return bitmap.isRecycled() ? 0 : Math.min(bitmap.getWidth(), bitmap.getHeight());
    }

    private @Nullable Profile getRawSManualShortcutProfile() {
        Profile profile = mProfile;
        return profile != null && profile.isNativeInitialized() && !profile.isOffTheRecord()
                        && "io.github.sandeepbimt.raws".equals(mContext.getPackageName())
                ? profile : null;
    }

    void cacheRenderedRawSManualShortcutIcon(Tile tile) {
        Profile profile = getRawSManualShortcutProfile();
        if (profile == null || tile.getType() != TileVisualType.ICON_REAL
                || !(tile.getIcon() instanceof RoundedBitmapDrawable drawable)) {
            return;
        }
        Bitmap bitmap = drawable.getBitmap();
        if (bitmap == null || bitmap.isRecycled()) return;
        GURL url = tile.getUrl();
        String ticket = MostVisitedSitesBridge.getRawSManualFaviconTicket(profile, url);
        if (ticket.isEmpty() || !MostVisitedSitesBridge.getRawSManualFavicon(
                profile, url, ticket).isEmpty()) {
            return;
        }
        // This bitmap comes from the current tile, never a generated letter
        // fallback, and native rechecks its exact manual URL and generation.
        String png = encodeRawSManualFavicon(bitmap);
        if (!png.isEmpty()) {
            MostVisitedSitesBridge.saveRawSManualFavicon(profile, url, ticket, png);
        }
    }

    public void setTileIconFromBitmap(Tile tile, Bitmap icon) {""")


def group(text):
    text = _once(text, "        Runnable createIconLoadCallback(Tile tile);",
                 """        Runnable createIconLoadCallback(Tile tile);

        // Deliberately separate from load completion: the small icon is already ready.
        default void maybePublishRawSShortcutIcon(
                Tile tile, java.util.function.BooleanSupplier apply) {}""")
    text = _once(text, "    private final TileSetupDelegate mTileSetupDelegate =",
                 "    private boolean mRawSShortcutIconsDestroyed;\n"
                 "    private final TileSetupDelegate mTileSetupDelegate =")
    text = _once(text, """                @Override
                public Runnable createIconLoadCallback(Tile tile) {""", """                @Override
                public void maybePublishRawSShortcutIcon(
                        Tile tile, java.util.function.BooleanSupplier apply) {
                    if (mRawSShortcutIconsDestroyed) return;
                    for (Tile current : findTilesForUrl(tile.getUrl())) {
                        if (current != tile) continue;
                        if (apply.getAsBoolean()) mObserver.onTileIconChanged(tile);
                        return;
                    }
                }

                @Override
                public Runnable createIconLoadCallback(Tile tile) {""")
    text = _once(text, "    public void destroy() {",
                 "    public void destroy() {\n        mRawSShortcutIconsDestroyed = true;")
    return _once(text, """        List<Tile> oldPersonalizedTiles = mTileSections.get(TileSectionType.PERSONALIZED);

        mTileSections = createTileData(mPendingChanges.siteSuggestions);
""", """        List<Tile> oldPersonalizedTiles = mTileSections.get(TileSectionType.PERSONALIZED);
        if (oldPersonalizedTiles != null) {
            // The observer rebuilds even when the user's saved URL survives the
            // deletion. Preserve an already rendered icon before swapping models.
            for (Tile oldTile : oldPersonalizedTiles) {
                mTileRenderer.cacheRenderedRawSManualShortcutIcon(oldTile);
            }
        }

        mTileSections = createTileData(mPendingChanges.siteSuggestions);
""")


def stage(root):
    pending = []
    for name, transform in ((RENDERER, renderer), (GROUP, group)):
        path = Path(root) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected favicon render handoff source: " + name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != INPUTS[name]:
            raise ValueError("Wrong exact favicon render handoff preimage: " + name)
        pending.append((path, transform(data.decode("utf-8")).encode("utf-8")))
    for path, data in pending:
        path.write_bytes(data)
